"""Pure parsers for every external format (no network, no Streamlit) - each is unit-tested against
sample payloads in the documented format. data_loader.py does the HTTP and calls these."""
from __future__ import annotations

import io
import re

import numpy as np
import pandas as pd


# --------------------------------------------------------------------------------------
# Generic number parsing ("220K", "2.6%", "-0.3%", "1.2M", "$3.4B", "—")
# --------------------------------------------------------------------------------------
_MULT = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def to_number(x) -> float:
    if x is None:
        return np.nan
    if isinstance(x, (int, float, np.number)):
        return float(x)
    s = str(x).strip().replace(",", "").replace("$", "").replace("%", "").replace("−", "-")
    if s in ("", "-", "—", "–", "NA", "N/A", "nan", "None"):
        return np.nan
    m = re.fullmatch(r"([+-]?\d*\.?\d+)\s*([KMBT])?", s, re.I)
    if not m:
        return np.nan
    v = float(m.group(1))
    return v * _MULT[m.group(2).upper()] if m.group(2) else v


# --------------------------------------------------------------------------------------
# Kalshi /markets response
# --------------------------------------------------------------------------------------
def _dollars(m: dict, key: str) -> float:
    """Kalshi now reports prices as *_dollars (0-1). Older payloads used integer cents."""
    v = m.get(f"{key}_dollars")
    if v is not None:
        return to_number(v)
    v = m.get(key)
    return to_number(v) / 100 if v is not None else np.nan


def parse_kalshi_markets(payload: dict, series: str) -> pd.DataFrame:
    rows = []
    for m in payload.get("markets", []) or []:
        bid, ask, last = _dollars(m, "yes_bid"), _dollars(m, "yes_ask"), _dollars(m, "last_price")
        mid = (bid + ask) / 2 if np.isfinite(bid) and np.isfinite(ask) and ask > 0 else np.nan
        prob = mid if np.isfinite(mid) else last
        rows.append({
            "series": series, "event": m.get("event_ticker", ""), "ticker": m.get("ticker", ""),
            "title": m.get("title", ""), "outcome": m.get("yes_sub_title") or m.get("subtitle") or m.get("title", ""),
            "yes_bid": bid, "yes_ask": ask, "last": last, "prob": prob,
            "volume": to_number(m.get("volume_fp", m.get("volume"))),
            "open_interest": to_number(m.get("open_interest_fp", m.get("open_interest"))),
            "close_time": pd.to_datetime(m.get("close_time") or m.get("expiration_time"), errors="coerce", utc=True),
            "status": m.get("status", ""),
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------
# DBnomics /v22/series/{id}?observations=1
# --------------------------------------------------------------------------------------
def parse_dbnomics(payload: dict) -> pd.Series | None:
    docs = ((payload or {}).get("series") or {}).get("docs") or []
    if not docs:
        return None
    d = docs[0]
    periods, values = d.get("period") or [], d.get("value") or []
    if not periods:
        return None
    if all(re.fullmatch(r"\d{4}-Q\d", str(p)) for p in periods[:3]):
        idx = pd.PeriodIndex(periods, freq="Q").to_timestamp()
    else:
        idx = pd.to_datetime([str(p) for p in periods], errors="coerce")
    s = pd.Series([to_number(v) for v in values], index=idx).dropna()
    return s[s.index.notna()] if not s.empty else None


# --------------------------------------------------------------------------------------
# CFTC: map report columns by prefix (Socrata names drift: *_all vs no suffix, single vs double underscore)
# --------------------------------------------------------------------------------------
COT_GROUPS = {
    "legacy": {"Speculators": "noncomm_positions", "Hedgers": "comm_positions", "Small traders": "nonrept_positions"},
    "tff": {"Leveraged funds": "lev_money_positions", "Asset managers": "asset_mgr_positions",
            "Dealers": "dealer_positions", "Small traders": "nonrept_positions"},
    "disagg": {"Managed money": "m_money_positions", "Producers": "prod_merc_positions",
               "Swap dealers": "swap_positions", "Small traders": "nonrept_positions"},
}


def cot_columns(columns, prefix: str) -> tuple[str | None, str | None]:
    """Find the long/short 'all' columns for a group prefix, tolerating naming variants."""
    norm = {re.sub(r"_+", "_", c.lower()): c for c in columns}
    out = []
    for side in ("long", "short"):
        cand = [f"{prefix}_{side}_all", f"{prefix}_{side}"]
        hit = next((norm[c] for c in cand if c in norm), None)
        out.append(hit)
    return out[0], out[1]


def normalize_cot(df: pd.DataFrame, report: str) -> pd.DataFrame:
    """Return date, code, open_interest and <group>_long / <group>_short numeric columns."""
    out = pd.DataFrame({"date": pd.to_datetime(df["report_date_as_yyyy_mm_dd"]),
                        "cftc_contract_market_code": df["cftc_contract_market_code"],
                        "open_interest_all": pd.to_numeric(df.get("open_interest_all"), errors="coerce")})
    for g, prefix in COT_GROUPS[report].items():
        lc, sc = cot_columns(df.columns, prefix)
        if lc and sc:
            out[f"{g}_long"] = pd.to_numeric(df[lc], errors="coerce")
            out[f"{g}_short"] = pd.to_numeric(df[sc], errors="coerce")
    return out


# --------------------------------------------------------------------------------------
# US Treasury par yield curve CSV
# --------------------------------------------------------------------------------------
TSY_TENORS = {"1 Mo": "1M", "2 Mo": "2M", "3 Mo": "3M", "6 Mo": "6M", "1 Yr": "1Y", "2 Yr": "2Y", "3 Yr": "3Y",
              "5 Yr": "5Y", "7 Yr": "7Y", "10 Yr": "10Y", "20 Yr": "20Y", "30 Yr": "30Y"}


def parse_treasury_csv(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text))
    date_col = next(c for c in df.columns if c.lower().startswith("date"))
    out = pd.DataFrame(index=pd.to_datetime(df[date_col], errors="coerce"))
    for src, lbl in TSY_TENORS.items():
        col = next((c for c in df.columns if c.strip().lower() == src.lower()), None)
        if col is not None:
            out[lbl] = pd.to_numeric(df[col], errors="coerce").values
    return out[out.index.notna()].sort_index()


# --------------------------------------------------------------------------------------
# ECB data portal csvdata (KEY, ..., TIME_PERIOD, OBS_VALUE)
# --------------------------------------------------------------------------------------
def parse_ecb_csv(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text))
    key = "KEY" if "KEY" in df.columns else df.columns[0]
    df["tenor"] = df[key].astype(str).str.extract(r"SR_(\d+Y)")[0]
    df["date"] = pd.to_datetime(df["TIME_PERIOD"], errors="coerce")
    df["v"] = pd.to_numeric(df["OBS_VALUE"], errors="coerce")
    return df.pivot_table(index="date", columns="tenor", values="v").sort_index()


# --------------------------------------------------------------------------------------
# Bank of Canada Valet JSON
# --------------------------------------------------------------------------------------
def parse_valet(payload: dict, names: dict[str, str]) -> pd.DataFrame:
    rows = {}
    for o in payload.get("observations", []):
        d = pd.to_datetime(o.get("d"), errors="coerce")
        rows[d] = {lbl: to_number((o.get(code) or {}).get("v")) for lbl, code in names.items()}
    return pd.DataFrame.from_dict(rows, orient="index").sort_index()


# --------------------------------------------------------------------------------------
# Japan MOF JGB CSV (title line, then Date,1Y,2Y,...; dates may be Japanese-era like R8.11.26)
# --------------------------------------------------------------------------------------
_ERA = {"M": 1867, "T": 1911, "S": 1925, "H": 1988, "R": 2018}


def _jp_date(s: str):
    s = str(s).strip()
    m = re.fullmatch(r"([MTSHR])(\d+)\.(\d+)\.(\d+)", s)
    if m:
        return pd.Timestamp(_ERA[m.group(1)] + int(m.group(2)), int(m.group(3)), int(m.group(4)))
    return pd.to_datetime(s, errors="coerce")


def parse_mof_csv(text: str) -> pd.DataFrame:
    lines = text.splitlines()
    start = next(i for i, l in enumerate(lines) if l.lower().startswith(("date", "基準日")))
    df = pd.read_csv(io.StringIO("\n".join(lines[start:])))
    df.index = [_jp_date(x) for x in df.iloc[:, 0]]
    df = df.iloc[:, 1:]
    df.columns = [str(c).strip().upper() for c in df.columns]
    df = df.apply(pd.to_numeric, errors="coerce")
    return df[pd.notna(df.index)].sort_index()


# --------------------------------------------------------------------------------------
# Cboe settlement page -> VIX futures curve (monthly contracts only, e.g. "VX/Z6 - 2026-12-16 22.7285")
# --------------------------------------------------------------------------------------
_VX = re.compile(r"VX/([FGHJKMNQUVXZ]\d{1,2})\s*-\s*(\d{4}-\d{2}-\d{2})\s*[|:]?\s*([\d,]+(?:\.\d+)?)")


def parse_cboe_vx(html: str) -> pd.DataFrame:
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text)
    rows = {}
    for code, exp, px in _VX.findall(text):
        rows.setdefault(exp, (code, float(px.replace(",", ""))))   # first table = latest settlement
    df = pd.DataFrame([{"contract": c, "expiry": pd.Timestamp(e), "price": p} for e, (c, p) in rows.items()])
    return df.sort_values("expiry").reset_index(drop=True) if not df.empty else df


# --------------------------------------------------------------------------------------
# Cleveland Fed nowcast tables (month-over-month and year-over-year)
# --------------------------------------------------------------------------------------
def parse_cleveland_tables(tables: list[pd.DataFrame]) -> dict[str, pd.DataFrame]:
    out = {}
    for t in tables:
        cols = [str(c).strip() for c in t.columns]
        if not {"CPI", "Core CPI"} <= set(cols):
            continue
        t = t.copy()
        t.columns = cols
        first = cols[0]
        kind = "quarter" if t[first].astype(str).str.contains("Q").any() else None
        if kind is None:
            kind = "mom" if "mom" not in out else "yoy"      # page order: month-over-month, then year-over-year
        for c in ("CPI", "Core CPI", "PCE", "Core PCE"):
            if c in t:
                t[c] = pd.to_numeric(t[c], errors="coerce")
        out[kind] = t
    return out


# --------------------------------------------------------------------------------------
# GDELT DOC 2.0 ArtList JSON
# --------------------------------------------------------------------------------------
def parse_gdelt(payload: dict) -> list[dict]:
    out = []
    for a in (payload or {}).get("articles", []) or []:
        t = pd.to_datetime(a.get("seendate"), format="%Y%m%dT%H%M%SZ", errors="coerce", utc=True)
        out.append({"title": (a.get("title") or "").strip(), "link": a.get("url"), "time": t,
                    "publisher": a.get("domain", ""), "country": a.get("sourcecountry", ""),
                    "language": a.get("language", "")})
    return [x for x in out if x["title"]]


# --------------------------------------------------------------------------------------
# SEC EDGAR companyfacts -> key annual/quarterly metrics
# --------------------------------------------------------------------------------------
SEC_CONCEPTS = {
    "Revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet"],
    "Net income": ["NetIncomeLoss"],
    "Operating income": ["OperatingIncomeLoss"],
    "Diluted EPS": ["EarningsPerShareDiluted"],
    "R&D expense": ["ResearchAndDevelopmentExpense"],
    "Cash": ["CashAndCashEquivalentsAtCarryingValue"],
}


def parse_sec_facts(payload: dict, form: str = "10-K", years: int = 6) -> pd.DataFrame:
    """Annual values keyed by fiscal-year-end year. A 10-K repeats prior years as comparatives, so we key by
    the period's END date (not the filing's fy), require ~1-year durations for flow items, and keep the
    most recently filed number (picks up restatements)."""
    gaap = ((payload or {}).get("facts") or {}).get("us-gaap") or {}
    rows = {}
    for label, concepts in SEC_CONCEPTS.items():
        per: list[dict[int, tuple[str, float]]] = []
        for c in concepts:
            best: dict[int, tuple[str, float]] = {}
            units = (gaap.get(c) or {}).get("units") or {}
            for v in units.get("USD") or units.get("USD/shares") or []:
                if v.get("form") != form or "end" not in v:
                    continue
                end = pd.Timestamp(v["end"])
                if "start" in v and not 340 <= (end - pd.Timestamp(v["start"])).days <= 380:
                    continue                                   # skip quarterly figures inside 10-Ks
                y, filed = end.year, v.get("filed", "")
                if y not in best or filed > best[y][0]:
                    best[y] = (filed, float(v["val"]))
            if best:
                per.append(best)
        # Companies switch XBRL tags over time (Apple: Revenues -> RevenueFromContractWithCustomer... in 2018), so
        # merge: the tag with the most recent data wins each year; older tags only fill years it doesn't cover.
        merged: dict[int, float] = {}
        for best in sorted(per, key=lambda b: max(b), reverse=True):
            for y, (_, val) in best.items():
                merged.setdefault(y, val)
        if merged:
            rows[label] = merged
    df = pd.DataFrame(rows).sort_index()
    return df.iloc[-years:]


# --------------------------------------------------------------------------------------
# Content discovery: iTunes podcast search/lookup, YouTube channel RSS, YouTube Data API search
# Normalized item: id, title, source, url, format, published (ISO), minutes, description, arena, query, thumb
# --------------------------------------------------------------------------------------
def _clean_html(s: str, n: int = 400) -> str:
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n]


def parse_itunes_episodes(payload: dict, arena: str, query: str = "") -> list[dict]:
    out = []
    for r in (payload or {}).get("results", []) or []:
        if r.get("wrapperType") != "podcastEpisode" and r.get("kind") != "podcast-episode":
            continue
        tid = r.get("trackId")
        url = r.get("trackViewUrl") or r.get("collectionViewUrl")
        if not tid or not url or not r.get("trackName"):
            continue
        ms = r.get("trackTimeMillis")
        out.append({"id": f"pod:{tid}", "title": r["trackName"].strip(), "source": r.get("collectionName", ""),
                    "source_id": f"pod:{r.get('collectionId', '')}", "url": url, "format": "Podcast",
                    "published": str(pd.to_datetime(r.get("releaseDate"), errors="coerce", utc=True)),
                    "minutes": round(ms / 60000, 1) if isinstance(ms, (int, float)) and ms > 0 else None,
                    "description": _clean_html(r.get("description") or r.get("shortDescription")),
                    "arena": arena, "query": query, "thumb": r.get("artworkUrl160") or r.get("artworkUrl100")})
    return out


def parse_itunes_shows(payload: dict) -> list[tuple[int, str]]:
    return [(r["collectionId"], r.get("collectionName", "")) for r in (payload or {}).get("results", []) or []
            if r.get("collectionId") and (r.get("kind") == "podcast" or r.get("wrapperType") == "track")]


_YT_ID = re.compile(r'"(?:channelId|externalId)":"(UC[\w-]{22})"|/channel/(UC[\w-]{22})')


def youtube_channel_id(html: str) -> str | None:
    m = _YT_ID.search(html or "")
    return (m.group(1) or m.group(2)) if m else None


def parse_youtube_rss(xml_text: str, arena: str, query: str = "") -> list[dict]:
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
          "media": "http://search.yahoo.com/mrss/"}
    root = ET.fromstring(xml_text)
    chan = (root.findtext("a:title", default="", namespaces=ns) or "").strip()
    cid = root.findtext("yt:channelId", default="", namespaces=ns)
    out = []
    for e in root.findall("a:entry", ns):
        vid = e.findtext("yt:videoId", default="", namespaces=ns)
        title = (e.findtext("a:title", default="", namespaces=ns) or "").strip()
        if not vid or not title:
            continue
        g = e.find("media:group", ns)
        desc = g.findtext("media:description", default="", namespaces=ns) if g is not None else ""
        th = g.find("media:thumbnail", ns) if g is not None else None
        link = e.find("a:link", ns)
        url = link.get("href") if link is not None else f"https://www.youtube.com/watch?v={vid}"
        out.append({"id": f"yt:{vid}", "title": title, "source": chan or e.findtext("a:author/a:name", "", ns),
                    "source_id": f"yt:{cid or e.findtext('yt:channelId', '', ns)}", "url": url,
                    "format": "Short" if "/shorts/" in url else "Video",
                    "published": str(pd.to_datetime(e.findtext("a:published", "", ns), errors="coerce", utc=True)),
                    "minutes": None, "description": _clean_html(desc), "arena": arena, "query": query,
                    "thumb": th.get("url") if th is not None else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"})
    return out


def parse_youtube_search(payload: dict, arena: str, query: str = "") -> list[dict]:
    out = []
    for it in (payload or {}).get("items", []) or []:
        vid = (it.get("id") or {}).get("videoId")
        sn = it.get("snippet") or {}
        if not vid or not sn.get("title"):
            continue
        import html as _h
        out.append({"id": f"yt:{vid}", "title": _h.unescape(sn["title"]), "source": sn.get("channelTitle", ""),
                    "source_id": f"yt:{sn.get('channelId', '')}", "url": f"https://www.youtube.com/watch?v={vid}",
                    "format": "Video", "published": str(pd.to_datetime(sn.get("publishedAt"), errors="coerce", utc=True)),
                    "minutes": None, "description": _clean_html(_h.unescape(sn.get("description", ""))),
                    "arena": arena, "query": query,
                    "thumb": ((sn.get("thumbnails") or {}).get("medium") or {}).get("url")})
    return out


# --------------------------------------------------------------------------------------
# Google News RSS (fallback for GDELT): <item><title>Headline - Publisher</title><link/><pubDate/><source/></item>
# --------------------------------------------------------------------------------------
def parse_google_news_rss(xml_text: str, country: str = "") -> list[dict]:
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml_text)
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        src_el = it.find("source")
        pub = src_el.text.strip() if src_el is not None and src_el.text else ""
        if pub and title.endswith(" - " + pub):
            title = title[: -len(pub) - 3].strip()
        link = (it.findtext("link") or "").strip()
        if not title or not link:
            continue
        t = pd.to_datetime(it.findtext("pubDate"), errors="coerce", utc=True)
        out.append({"title": title, "link": link, "time": t,
                    "publisher": pub, "country": country, "language": "English"})
    return out


def parse_rss_items(text: str, country: str = "") -> list[dict]:
    """Forgiving RSS parser (Google News, Bing News, any feed): regex per <item>, so stray HTML/entities can't
    break it the way a strict XML parser would."""
    import html as _h
    out = []
    for block in re.findall(r"<item\b[^>]*>(.*?)</item>", text or "", flags=re.S | re.I):
        def tag(name):
            m = re.search(rf"<(?:\w+:)?{name}\b[^>]*>(.*?)</(?:\w+:)?{name}>", block, flags=re.S | re.I)
            if not m:
                return ""
            v = m.group(1).strip()
            v = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", v, flags=re.S)
            return _h.unescape(re.sub(r"<[^>]+>", "", v)).strip()
        title, link, pub = tag("title"), tag("link"), tag("source")
        if not link:
            m = re.search(r"<link\b[^>]*href=\"([^\"]+)\"", block)
            link = m.group(1) if m else ""
        if "bing.com" in link and "url=" in link:                       # Bing wraps the real article URL
            from urllib.parse import parse_qs, urlparse
            link = parse_qs(urlparse(link).query).get("url", [link])[0]
        if pub and title.endswith(" - " + pub):
            title = title[: -len(pub) - 3].strip()
        if not title or not link:
            continue
        out.append({"title": title, "link": link, "time": pd.to_datetime(tag("pubDate"), errors="coerce", utc=True),
                    "publisher": pub, "country": country, "language": "English"})
    return out


# ---------------------------------------------------------------- schema guards (used with lkg.guard)
def _need(cond: bool, msg: str) -> None:
    if not cond:
        from lkg import SchemaError
        raise SchemaError(msg)


def validate_vx(df) -> None:
    """Cboe VX settlements: >=2 contracts, expiry dates, prices numeric and in a sane VIX range."""
    _need(isinstance(df, pd.DataFrame) and len(df) >= 2, f"expected >=2 VX contracts, got {0 if df is None else len(df)}")
    _need({"contract", "expiry", "price"} <= set(df.columns), f"missing columns (have {list(df.columns)})")
    _need(pd.api.types.is_datetime64_any_dtype(df["expiry"]), "expiry is not a date column")
    px = pd.to_numeric(df["price"], errors="coerce")
    _need(px.notna().all(), "non-numeric VX prices")
    _need(px.between(5, 150).all(), f"VX prices outside 5-150 ({px.min():.1f}-{px.max():.1f}) - likely a parse error")


def validate_cleveland(d) -> None:
    """Cleveland Fed nowcast: month-over-month and/or year-over-year tables with numeric CPI & Core CPI."""
    _need(isinstance(d, dict) and bool({"mom", "yoy"} & set(d)), f"no mom/yoy tables (got {list(d or {})})")
    for k in {"mom", "yoy"} & set(d):
        t = d[k]
        _need({"CPI", "Core CPI"} <= set(t.columns), f"{k} table lacks CPI / Core CPI columns")
        v = pd.to_numeric(t[["CPI", "Core CPI"]].stack(), errors="coerce").dropna()
        _need(len(v) > 0, f"{k} table has no numeric values")
        _need(v.abs().lt(25).all(), f"{k} values out of range (max {v.abs().max():.1f}%)")


def validate_curves(d) -> None:
    """Official curves: at least one curve; each has a 2Y or 10Y column with plausible yields."""
    _need(isinstance(d, dict) and len(d) > 0, "no curves returned")
    for name, df in d.items():
        _need(isinstance(df, pd.DataFrame) and len(df) > 0, f"{name}: empty")
        cols = [c for c in ("2Y", "10Y") if c in df.columns]
        _need(bool(cols), f"{name}: no 2Y/10Y column")
        v = pd.to_numeric(df[cols].stack(), errors="coerce").dropna()
        _need(len(v) > 0 and v.between(-3, 30).all(), f"{name}: yields missing or out of range")


def validate_series(s) -> None:
    """A FRED-style series: non-empty, numeric, datetime index."""
    _need(isinstance(s, pd.Series) and s.dropna().size > 0, "empty series")
    _need(isinstance(s.index, pd.DatetimeIndex), "index is not dates")
    _need(pd.api.types.is_numeric_dtype(s), "values are not numeric")


# ================================================================ real-time quote providers
def _ny(ts) -> pd.Timestamp | None:
    t = pd.to_datetime(ts, errors="coerce", utc=True, unit="s" if isinstance(ts, (int, float)) else None)
    return None if pd.isna(t) else t.tz_convert("America/New_York").tz_localize(None)


def alpaca_symbol(t: str) -> str:
    return t.replace("-", ".")                       # Yahoo BRK-B -> Alpaca BRK.B


def is_us_equity(t: str) -> bool:
    """Plain US stock/ETF ticker (no Yahoo suffixes like =X, =F, ^INDEX, .L)."""
    return bool(re.fullmatch(r"[A-Z]{1,5}(-[A-Z])?", t or ""))


def parse_alpaca_snapshots(payload: dict) -> dict:
    """/v2/stocks/snapshots -> {symbol: (price, timestamp_NY, prev_close)}. Price = latest trade (fallback: minute
    bar close); prev_close from prevDailyBar."""
    snaps = payload.get("snapshots", payload) if isinstance(payload, dict) else {}
    out = {}
    for sym, s in (snaps or {}).items():
        if not isinstance(s, dict):
            continue
        tr, mb = s.get("latestTrade") or {}, s.get("minuteBar") or {}
        px, ts = (tr.get("p"), tr.get("t")) if tr.get("p") else (mb.get("c"), mb.get("t"))
        prev = (s.get("prevDailyBar") or {}).get("c")
        if px and _ny(ts) is not None:
            out[sym.replace(".", "-")] = (float(px), _ny(ts), float(prev) if prev else None)
    return out


def parse_alpaca_bars(payload: dict) -> dict[str, pd.DataFrame]:
    """/v2/stocks/bars -> {symbol: DataFrame[Open, High, Low, Close, Volume]} indexed by NY time."""
    out = {}
    for sym, bars in ((payload or {}).get("bars") or {}).items():
        if not bars:
            continue
        df = pd.DataFrame(bars)
        df.index = pd.to_datetime(df["t"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
        out[sym.replace(".", "-")] = df.rename(columns={"o": "Open", "h": "High", "l": "Low", "c": "Close",
                                                        "v": "Volume"})[["Open", "High", "Low", "Close", "Volume"]]
    return out


def parse_finnhub_quote(payload: dict) -> tuple | None:
    """/quote -> (price, timestamp_NY, prev_close). Finnhub returns all zeros for unknown symbols."""
    c, t = (payload or {}).get("c"), (payload or {}).get("t")
    if not c or not t:
        return None
    pc = payload.get("pc")
    return float(c), _ny(int(t)), float(pc) if pc else None


def parse_frankfurter(payload: dict) -> tuple[dict, pd.Timestamp | None]:
    """{base, date, rates} -> ({ccy: units per 1 base}, fixing date). Base included at 1.0."""
    rates = {k.upper(): float(v) for k, v in ((payload or {}).get("rates") or {}).items() if v}
    base = str((payload or {}).get("base", "")).upper()
    if base:
        rates[base] = 1.0
    d = pd.to_datetime((payload or {}).get("date"), errors="coerce")
    return rates, (None if pd.isna(d) else d)


def fx_from_rates(pair: str, rates: dict) -> float | None:
    """Yahoo pair 'EURUSD=X' / 'JPY=X' from USD-based (or any-base) rates: price of 1 A in B = rate_B / rate_A."""
    p = pair.upper().replace("=X", "")
    a, b = (p[:3], p[3:]) if len(p) == 6 else ("USD", p)
    if a in rates and b in rates and rates[a]:
        return rates[b] / rates[a]
    return None


# ================================================================ NY Fed Markets Data API
def parse_nyfed_rates(payload: dict) -> pd.DataFrame:
    """{"refRates": [{effectiveDate, type, percentRate, volumeInBillions, percentPercentile1/99, ...}]}
    -> DataFrame[date, type, rate, volume_bn, p1, p99]."""
    rows = (payload or {}).get("refRates") or []
    out = []
    for r in rows:
        typ = str(r.get("type") or "").upper()
        if not typ and r.get("rateName"):
            typ = {"Secured Overnight Financing Rate": "SOFR", "Effective Federal Funds Rate": "EFFR",
                   "Overnight Bank Funding Rate": "OBFR", "Tri-Party General Collateral Rate": "TGCR",
                   "Broad General Collateral Rate": "BGCR"}.get(r["rateName"], "")
        rate = pd.to_numeric(r.get("percentRate"), errors="coerce")
        d = pd.to_datetime(r.get("effectiveDate"), errors="coerce")
        if typ and pd.notna(rate) and pd.notna(d):
            out.append({"date": d, "type": typ, "rate": float(rate),
                        "volume_bn": pd.to_numeric(r.get("volumeInBillions"), errors="coerce"),
                        "p1": pd.to_numeric(r.get("percentPercentile1"), errors="coerce"),
                        "p99": pd.to_numeric(r.get("percentPercentile99"), errors="coerce")})
    return pd.DataFrame(out, columns=["date", "type", "rate", "volume_bn", "p1", "p99"])


def nyfed_history_frame(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Stack per-rate histories into a date x rate table (percent)."""
    good = [f for f in (frames or []) if f is not None and len(f)]
    d = pd.concat(good, ignore_index=True) if good else pd.DataFrame()
    if d.empty:
        return d
    return d.pivot_table(index="date", columns="type", values="rate", aggfunc="last").sort_index()


def parse_soma_summary(payload: dict) -> pd.DataFrame:
    """{"soma": {"summary": [{asOfDate, bills, notesbonds, tips, frn, mbs, cmbs, agencies, total, ...}]}}
    -> weekly DataFrame in $ billions, oldest first."""
    rows = ((payload or {}).get("soma") or {}).get("summary") or []
    df = pd.DataFrame(rows)
    if df.empty or "asOfDate" not in df:
        return pd.DataFrame()
    df.index = pd.to_datetime(df.pop("asOfDate"), errors="coerce")
    df = df.apply(pd.to_numeric, errors="coerce") / 1e9
    df = df[df.index.notna()].sort_index()
    if {"notesbonds", "bills"} <= set(df):
        df["treasuries"] = df[[c for c in ("bills", "notesbonds", "tips", "frn") if c in df]].sum(axis=1)
    if "mbs" in df:
        df["mbs_total"] = df["mbs"] + df.get("cmbs", 0)
    return df


# ================================================================ U.S. Treasury Fiscal Data
def _fd_num(v):
    return pd.to_numeric(None if v in (None, "null", "") else v, errors="coerce")


def _fd_date(v) -> pd.Timestamp:
    """'2026-11-24', '2026-11-24T00:00:00', '11/24/2026' -> Timestamp; '', 'null', None -> NaT."""
    if v in (None, "", "null", "NULL"):
        return pd.NaT
    d = pd.to_datetime(str(v)[:19], errors="coerce")
    return pd.NaT if pd.isna(d) else pd.Timestamp(d).normalize()


def parse_tga(payload: dict) -> pd.Series:
    """DTS operating_cash_balance -> TGA closing balance in $ billions by date.
    Since Apr-2022 the closing balance is its own row ('Treasury General Account (TGA) Closing Balance') with the
    value in open_today_bal and close_today_bal null; older rows use close_today_bal."""
    vals = {}
    for r in (payload or {}).get("data") or []:
        acct = str(r.get("account_type", ""))
        d = pd.to_datetime(r.get("record_date"), errors="coerce")
        if pd.isna(d):
            continue
        if "Closing Balance" in acct and "TGA" in acct:
            v = _fd_num(r.get("close_today_bal"))
            v = _fd_num(r.get("open_today_bal")) if pd.isna(v) else v
        elif "Federal Reserve Account" in acct and pd.notna(_fd_num(r.get("close_today_bal"))):
            v = _fd_num(r.get("close_today_bal"))                       # pre-2021 naming
        else:
            continue
        if pd.notna(v):
            vals[d] = float(v) / 1e3                                    # millions -> billions
    return pd.Series(vals, dtype=float).sort_index()


def parse_auctions(payload: dict, terms: list[str]) -> pd.DataFrame:
    """auctions_query -> completed coupon auctions for the given original terms, newest first.
    Columns: term, type, auction_date, issue_date, high_yield, bid_to_cover, offering_bn, indirect_pct, cusip.
    auction_date is the day of the sale and has no fallback: record_date is the issue date and the announcement comes
    days before the result, so either one would misdate it. indirect_pct is the share of competitive awards (the figure
    desks quote; the Fed's own rollover purchases are left out). TIPS and floating-rate notes are skipped."""
    out = []
    for r in (payload or {}).get("data") or []:
        term = str(r.get("original_security_term") or r.get("security_term") or "")
        if term not in terms or "Yes" in (r.get("inflation_index_security"), r.get("floating_rate")):
            continue
        btc = _fd_num(r.get("bid_to_cover_ratio"))
        hy = next((_fd_num(r.get(k)) for k in ("high_yield", "accepted_comp_bid_rate_amt", "high_investment_rate")
                   if pd.notna(_fd_num(r.get(k)))), np.nan)
        if pd.isna(btc) or pd.isna(hy):
            continue                                                    # announced but not yet auctioned
        ind_acc, tot = _fd_num(r.get("indirect_bidder_accepted")), _fd_num(r.get("comp_accepted"))
        ind = _fd_num(r.get("indirect_bid_pct_accepted"))
        if pd.isna(ind) and pd.notna(ind_acc) and pd.notna(tot) and tot:
            ind = ind_acc / tot * 100
        adate = _fd_date(r.get("auction_date"))
        if pd.isna(adate):
            continue                                                    # undated row: unusable for a scorecard
        out.append({"term": term, "type": r.get("security_type", ""),
                    "auction_date": adate, "issue_date": _fd_date(r.get("issue_date")),
                    "high_yield": float(hy), "bid_to_cover": float(btc),
                    "offering_bn": _fd_num(r.get("offering_amt")) / 1e9 if pd.notna(_fd_num(r.get("offering_amt"))) else np.nan,
                    "indirect_pct": ind, "cusip": r.get("cusip", "")})
    df = pd.DataFrame(out)
    return df.sort_values("auction_date", ascending=False).reset_index(drop=True) if len(df) else df


def parse_treasurydirect(payload, terms: list[str]) -> pd.DataFrame:
    """TreasuryDirect TA_WS 'auctioned' JSON (a list of camelCase records, blank strings until results are out)
    -> same frame as parse_auctions."""
    rows = payload if isinstance(payload, list) else (payload or {}).get("data") or []
    snake = lambda k: re.sub(r"(?<!^)(?=[A-Z])", "_", k).lower()
    conv = []
    for r in rows:
        d = {snake(k): v for k, v in (r or {}).items()}
        d["offering_amt"] = d.get("offering_amount", d.get("offering_amt"))
        d["auction_date"] = d.get("competitive_auction_close_date")         # its own auctionDate field is always blank
        d["indirect_bidder_accepted"] = d.get("indirect_bidders_competitive_par_awarded")
        d["comp_accepted"] = d.get("subtotal_competitive_par_awarded_inside_of_offering_amount")
        if d.get("inflation_protected") == "Yes" or d.get("type") == "TIPS":
            d["inflation_index_security"] = "Yes"
        conv.append(d)
    return parse_auctions({"data": conv}, terms)


# ================================================================ BIS REER, EIA
def parse_bis_csv(text: str, area_to_ccy: dict[str, str]) -> pd.DataFrame:
    """BIS SDMX CSV (columns incl. REF_AREA, TIME_PERIOD, OBS_VALUE) -> monthly DataFrame, one column per currency."""
    import io
    df = pd.read_csv(io.StringIO(text))
    col = lambda name: next((c for c in df.columns if c.split(":")[0].strip().upper() == name), None)
    a, t, v = col("REF_AREA"), col("TIME_PERIOD"), col("OBS_VALUE")
    if not (a and t and v):
        return pd.DataFrame()
    df = df[[a, t, v]].copy()
    df.columns = ["area", "period", "value"]
    df["area"] = df["area"].astype(str).str.split(":").str[0].str.strip()
    df["date"] = pd.to_datetime(df["period"].astype(str), errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["ccy"] = df["area"].map({v_: k for k, v_ in area_to_ccy.items()})
    df = df.dropna(subset=["date", "value", "ccy"])
    return df.pivot_table(index="date", columns="ccy", values="value", aggfunc="last").sort_index()


def parse_eia(payload: dict) -> dict[str, pd.Series]:
    """EIA v2 {"response": {"data": [{period, series, value, ...}]}} -> {series_id: Series (thousand barrels)}."""
    rows = ((payload or {}).get("response") or {}).get("data") or []
    df = pd.DataFrame(rows)
    if df.empty or not {"period", "value"} <= set(df):
        return {}
    sid = "series" if "series" in df else next((c for c in df if "series" in c.lower()), None)
    df["period"] = pd.to_datetime(df["period"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["period", "value"])
    if sid is None:
        return {"series": df.set_index("period")["value"].sort_index()}
    return {k: g.set_index("period")["value"].sort_index() for k, g in df.groupby(sid)}


# ================================================================ schema guards for the new sources
def validate_nyfed(d) -> None:
    h = d.get("history") if isinstance(d, dict) else None
    _need(isinstance(h, pd.DataFrame) and "SOFR" in h and h["SOFR"].dropna().size > 0, "no SOFR history")
    _need(h.stack().between(-1, 25).all(), "reference rates out of range")


def validate_soma(df) -> None:
    _need(isinstance(df, pd.DataFrame) and len(df) > 10 and "total" in df, "SOMA summary empty or missing 'total'")
    _need(df["total"].dropna().between(100, 20000).all(), "SOMA totals outside $0.1-20tn")


def validate_tga(s) -> None:
    _need(isinstance(s, pd.Series) and s.dropna().size > 5, "fewer than 5 TGA observations")
    _need(s.dropna().between(0, 3000).all(), "TGA balances outside $0-3tn")


def validate_auctions(df) -> None:
    _need(isinstance(df, pd.DataFrame) and len(df) > 0, "no completed coupon auctions")
    _need(df["bid_to_cover"].between(1, 6).all() and df["high_yield"].between(-1, 20).all(),
          "bid-to-cover or yield out of range")


def validate_reer(df) -> None:
    _need(isinstance(df, pd.DataFrame) and df.shape[1] >= 3 and len(df) > 24, "fewer than 3 currencies / 24 months")
    _need(df.stack().between(20, 300).all(), "REER index outside 20-300")


def validate_eia(d) -> None:
    _need(isinstance(d, dict) and any(len(v) > 10 for v in d.values()), "no EIA series with history")
