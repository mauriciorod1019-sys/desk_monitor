"""What's scheduled: US data, the Fed, Treasury auctions, market holidays and early closes.

Dates come from official schedules kept in config (they work offline and in the cloud) plus rules for releases that
follow one. `parse_auctions` and `parse_fed` add what Treasury and the Fed have announced since. Pure logic, no network.

tier 1 = moves every desk (jobs, CPI, PCE, FOMC, first GDP); 2 = watch it; 3 = minor. tentative = not confirmed yet.
"""
from __future__ import annotations

import html
import re

import pandas as pd

import config
from analytics import sessions as ses

NY = ses.NY
RELEASES = ("data", "fed")                   # kinds that can explain a move; closures, auctions and speeches can't


def now_et() -> pd.Timestamp:
    return pd.Timestamp.now(tz=NY).tz_localize(None)


def _naive(t: pd.Timestamp | None) -> pd.Timestamp:
    t = pd.Timestamp(t) if t is not None else now_et()
    return t.tz_convert(NY).tz_localize(None) if t.tzinfo else t


def _ev(day, hhmm: str, name: str, tier: int, kind: str = "data", tentative: bool = False) -> dict:
    return {"at": pd.Timestamp(f"{pd.Timestamp(day):%Y-%m-%d} {hhmm}"), "event": name, "tier": tier, "kind": kind,
            "tentative": tentative}


def _monthly() -> list[dict]:
    out = []
    for name, hhmm, tier, lag, days in config.ECON_2027:
        for month, day in enumerate(days, 1):
            if not day:
                continue
            d = pd.Timestamp(2027, month, day)
            ref = d - pd.DateOffset(months=lag)
            if name == "GDP":                                   # advance, 2nd and 3rd estimate of the last full quarter
                step = (month - 1) % 3
                q = (d - pd.DateOffset(months=step + 1)).quarter
                out.append(_ev(d, hhmm, f"GDP Q{q} ({('advance', '2nd est.', '3rd est.')[step]})", 1 if step == 0 else 2))
            elif name == "Employment cost index":
                out.append(_ev(d, hhmm, f"{name} (Q{ref.quarter})", tier))
            else:
                out.append(_ev(d, hhmm, f"{name} ({ref:%b})", tier))
    return out


def _claims(start: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    return [_ev(config.CLAIMS_MOVED.get(f"{d:%Y-%m-%d}", d), "08:30", "Jobless claims", 2)
            for d in pd.date_range(start - pd.Timedelta(days=7), end + pd.Timedelta(days=7), freq="W-THU")]


def _ism(start: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    """ISM's standing rule: manufacturing on the 1st business day, services on the 3rd (2027 dates not published)."""
    out = []
    for m in pd.date_range(start.replace(day=1), end, freq="MS"):
        off = pd.DatetimeIndex(ses.us_holidays(m.date(), (m + pd.Timedelta(days=14)).date()))
        days = [d for d in pd.bdate_range(m, periods=10) if d not in off]
        ref = m - pd.DateOffset(months=1)
        out += [_ev(days[0], "10:00", f"ISM manufacturing ({ref:%b})", 2, tentative=True),
                _ev(days[2], "10:00", f"ISM services ({ref:%b})", 2, tentative=True)]
    return out


def _closures(start: pd.Timestamp, end: pd.Timestamp) -> list[dict]:
    out = [_ev(d, "09:30", "US markets closed", 3, "closure") for d in ses.us_holidays(start.date(), end.date())]
    return out + [_ev(d, t, name, tier, "closure") for d, t, name, tier in config.EARLY_CLOSES]


def _auction(day, hhmm: str, term: str, tentative: bool, size: str = "") -> dict:
    tier = 2 if term in ("10-Year", "30-Year") else 3
    return {**_ev(day, hhmm, f"{term} Treasury auction{size}", tier, "auction", tentative), "term": term}


def build(start, end, extras: list[dict] | None = None) -> list[dict]:
    """Every event from `start` to `end` (New York time), soonest first, biggest first at the same time."""
    start, end = _naive(start), _naive(end)
    live = extras or []
    ev = [_ev(*row) for row in config.ECON_2026] + _monthly() + _claims(start, end) + _ism(start, end)
    ev += _closures(start, end)
    for d in config.FOMC_DATES:
        ev += [_ev(d, "14:00", "FOMC decision", 1, "fed"),       # minutes always follow three weeks later
               _ev(pd.Timestamp(d) + pd.Timedelta(days=21), "14:00", f"FOMC minutes ({pd.Timestamp(d):%b} meeting)", 2, "fed")]
    announced = [(e["term"], e["at"]) for e in live if e["kind"] == "auction"]
    for d, term in config.AUCTION_DATES:                         # an announced auction replaces its tentative date
        e = _auction(d, "13:00", term, True)
        if not any(t == term and abs((at - e["at"]).days) <= 7 for t, at in announced):
            ev.append(e)
    out = {(e["at"], e["event"]): e for e in ev + live if start <= e["at"] <= end}
    return sorted(out.values(), key=lambda e: (e["at"], e["tier"], e["event"]))


def slots(events: list[dict], now: pd.Timestamp) -> list[dict]:
    """Merge events released at the same minute into one entry: 'PCE inflation (Nov) · GDP Q3 (3rd est.) · ...'."""
    by: dict[pd.Timestamp, list[dict]] = {}
    for e in events:
        by.setdefault(e["at"], []).append(e)
    return [{"date": t.normalize(), "time": f"{t:%H:%M}", "event": " · ".join(e["event"] for e in g),
             "days": (t.normalize() - now.normalize()).days, "tier": min(e["tier"] for e in g),
             "tentative": all(e["tentative"] for e in g)} for t, g in by.items()]


def next_events(now: pd.Timestamp | None = None, n: int = 3, extras: list[dict] | None = None) -> list[dict]:
    """The next `n` times worth watching: tier 2 within a week, tier 1 any time. Always includes a tier 1 event."""
    now = _naive(now)
    all_ = slots([e for e in build(now, now + pd.Timedelta(days=120), extras)
                  if e["tier"] == 1 or (e["tier"] == 2 and e["at"] <= now + pd.Timedelta(days=7))], now)
    out = all_[:n]
    if out and not any(e["tier"] == 1 for e in out):
        big = next((e for e in all_ if e["tier"] == 1), None)
        out = out[:-1] + [big] if big and len(out) == n else out + ([big] if big else [])
    return out


def agenda(now: pd.Timestamp | None = None, days: int = 7, extras: list[dict] | None = None) -> list[dict]:
    """Everything left in the next `days` days, minor events included, one entry per day."""
    now = _naive(now)
    out: list[dict] = []
    for s in slots(build(now, now.normalize() + pd.Timedelta(days=days, hours=23), extras), now):
        if not out or out[-1]["date"] != s["date"]:
            out.append({"date": s["date"], "days": s["days"], "items": []})
        out[-1]["items"].append({k: s[k] for k in ("time", "event", "tier", "tentative")})
    return out


def releases(start, end, tier: int = 2) -> list[tuple[str, str, str]]:
    """Data and Fed releases as (date, HH:MM, name), biggest first within each day, for matching to moves and headlines."""
    ev = [e for e in build(start, end) if e["kind"] in RELEASES and e["tier"] <= tier]
    return [(f"{e['at']:%Y-%m-%d}", f"{e['at']:%H:%M}", e["event"])
            for e in sorted(ev, key=lambda e: (e["at"].normalize(), e["tier"], e["at"]))]


def recent_releases(now: pd.Timestamp | None = None) -> list[tuple[str, str, str]]:
    """Releases around today, enough to cover the session a mover's price belongs to."""
    d = _naive(now).normalize()
    return releases(d - pd.Timedelta(days=7), d + pd.Timedelta(days=2))


def coverage_warnings(now: pd.Timestamp | None = None, ahead: int = 30) -> list[str]:
    """Say so before a hand-kept schedule runs out, instead of quietly showing an empty calendar."""
    now = _naive(now)
    ends = {"US data releases": "2027-12-31", "FOMC meetings": max(config.FOMC_DATES),
            "Treasury auctions": max(d for d, _ in config.AUCTION_DATES)}
    return [f"Event calendar: {what} are only loaded through {pd.Timestamp(d):%b %d, %Y}. Add the next official schedule "
            "in config.py." for what, d in ends.items() if now + pd.Timedelta(days=ahead) > pd.Timestamp(d)]


# ---------------------------------------------------------------------------- announced by Treasury and the Fed
def parse_auctions(rows: list[dict]) -> list[dict]:
    """TreasuryDirect 'announced' -> confirmed coupon and TIPS auctions, with the real time and size."""
    out = []
    for r in rows or []:
        kind, term = r.get("type"), str(r.get("originalSecurityTerm") or "")
        if kind not in ("Note", "Bond", "TIPS") or not re.fullmatch(r"\d+-Year", term):
            continue
        at = pd.to_datetime(f"{str(r.get('competitiveAuctionCloseDate'))[:10]} {r.get('competitiveAuctionCloseTime')}",
                            errors="coerce")
        if pd.isna(at):
            continue
        amt = pd.to_numeric(r.get("offeringAmount"), errors="coerce")
        out.append(_auction(at, f"{at:%H:%M}", term + (" TIPS" if kind == "TIPS" else ""), False,
                            f" (${amt / 1e9:,.0f}bn)" if pd.notna(amt) and amt > 0 else ""))
    return out


def parse_fed(events: list[dict]) -> list[dict]:
    """The Fed Board's calendar -> speeches and testimony. Regional Fed presidents aren't in it."""
    out = []
    for r in events or []:
        if r.get("type") not in ("Speeches", "Testimony"):
            continue
        who = html.unescape(str(r.get("title") or "")).split(" - ", 1)[-1].strip()
        hhmm = str(r.get("time") or "").replace(".", "")
        for day in re.findall(r"\d+", str(r.get("days") or "")):
            at = pd.to_datetime(f"{r.get('month')}-{int(day):02d} {hhmm}", errors="coerce")
            if who and hhmm and pd.notna(at):
                chair = "Chair" in who and "Vice Chair" not in who
                verb = "testimony" if r["type"] == "Testimony" else "speech"
                out.append(_ev(at, f"{at:%H:%M}", f"Fed {verb}: {who}", 2 if chair else 3, "speech"))
    return out
