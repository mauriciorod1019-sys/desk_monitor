"""Synthetic market data for offline testing (DEMO MODE). Not market data.

Generates plausible daily OHLCV, 5-minute bars with a U-shaped volume profile, and
Black-Scholes-priced option chains, so every code path runs without network access.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

import config

_PROFILE = {
    "HYG": (79, 0.06, 0.30, 3e7), "LQD": (108, 0.07, 0.08, 2e7),  # ticker: (start price, annual vol, beta to market, ADV shares)
    "SPY": (600, 0.15, 1.0, 60e6), "QQQ": (520, 0.20, 1.2, 40e6), "IWM": (225, 0.22, 1.1, 30e6),
    "TLT": (90, 0.14, -0.2, 35e6), "IEF": (95, 0.07, -0.1, 8e6), "USO": (75, 0.32, 0.3, 4e6),
    "GLD": (240, 0.15, 0.05, 9e6), "^VIX": (17, 0.85, -4.0, 0), "^TNX": (4.2, 0.0, 0.0, 0),
    "GC=F": (2700, 0.15, 0.05, 2e5), "CL=F": (70, 0.32, 0.3, 3e5), "XBI": (95, 0.30, 1.1, 9e6), "IBB": (140, 0.22, 0.9, 1.5e6), "VRTX": (470, 0.25, 0.6, 1.3e6),
    "MRNA": (35, 0.60, 1.0, 9e6), "LLY": (800, 0.30, 0.7, 3.5e6), "TMO": (520, 0.24, 0.9, 1.8e6),
}


def _seed(ticker: str) -> int:
    return sum(ord(c) * (i + 1) for i, c in enumerate(ticker))


def _market(n: int) -> np.ndarray:
    return np.random.default_rng(1).normal(0, 0.15 / np.sqrt(252), n)


# Demo Yahoo yield tickers come from the same synthetic curve as the demo FRED series, so every page agrees.
_YIELD_MAP = {"^IRX": ("DGS2", -0.08), "2YY=F": ("DGS2", 0.0), "^FVX": ("DGS5", 0.0), "10Y=F": ("DGS10", 0.0),
              "^TNX": ("DGS10", 0.0), "^TYX": ("DGS30", 0.0)}


def _yield_frame(ticker: str, idx: pd.DatetimeIndex, rng) -> pd.DataFrame:
    sid, shift = _YIELD_MAP[ticker]
    base = _fi_block()[sid] + shift
    close = base.reindex(base.index.union(idx)).ffill().bfill().reindex(idx)
    close.iloc[-1] = close.iloc[-1] + rng.normal(0, 0.012)          # today's live tick vs yesterday's official close
    c = close.to_numpy()
    return pd.DataFrame({"Open": c, "High": c + 0.03, "Low": c - 0.03, "Close": c, "Volume": 1e5}, index=idx)


def daily_ohlcv(ticker: str, days: int = 504) -> pd.DataFrame:
    rng = np.random.default_rng(_seed(ticker))
    idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    if ticker.startswith("ZQ"):                    # fed funds futures: price = 100 - expected avg rate
        code, yy = ticker[2], int(ticker[3:5])
        m = 2000 + yy, "FGHJKMNQUVXZ".index(code) + 1
        today = pd.Timestamp.today()
        k = (m[0] - today.year) * 12 + m[1] - today.month   # months ahead
        px = np.full(days, 100 - (3.88 + 0.025 * max(k, 0)))
        return pd.DataFrame({"Open": px, "High": px, "Low": px, "Close": px, "Volume": 1e4}, index=idx)
    if ticker in _YIELD_MAP:
        return _yield_frame(ticker, idx, rng)
    yields = {}
    if ticker in yields:
        close = yields[ticker] + np.cumsum(rng.normal(0, 0.045, days)) * 0.6
        return pd.DataFrame({"Open": close, "High": close + 0.03, "Low": close - 0.03, "Close": close, "Volume": 1e5},
                            index=idx)
    p0, vol, beta, adv = _PROFILE.get(ticker, (_LEVELS.get(ticker, 100), _LEVEL_VOL.get(ticker, 0.25),
                                               _LEVEL_BETA.get(ticker, 1.0), 2e6))
    mkt = _market(days)
    if ticker == "^VIX":
        close = np.clip(17 * np.exp(np.cumsum(beta * mkt + rng.normal(0, 0.04, days)) * 0.6), 10, 60)
    else:
        idio = rng.normal(0, np.sqrt(max(vol**2 - (beta * 0.15) ** 2, 0.002)) / np.sqrt(252), days)
        jumps = rng.random(days) < 0.01
        idio[jumps] += rng.normal(0, vol / 4, jumps.sum())   # earnings / catalyst gaps
        close = p0 * np.exp(np.cumsum(beta * mkt + idio))
        if ticker not in _PROFILE and ticker in _LEVELS:           # anchor TODAY at a realistic level
            close = close / close[-1] * p0
    rng_hl = np.abs(rng.normal(0, 0.6 * vol / np.sqrt(252) + 1e-4, days))
    open_ = close * (1 + rng.normal(0, 0.002, days))
    high = np.maximum(open_, close) * (1 + rng_hl)
    low = np.minimum(open_, close) * (1 - rng_hl)
    volume = (adv * np.exp(rng.normal(0, 0.3, days))).round() if adv else np.zeros(days)
    return pd.DataFrame({"Open": open_, "High": high, "Low": low, "Close": close, "Volume": volume}, index=idx)


def intraday_5m(ticker: str, days: int = 40) -> pd.DataFrame:
    rng = np.random.default_rng(_seed(ticker) + 5)
    p0, vol, _, adv = _PROFILE.get(ticker, (100, 0.25, 1.0, 2e6))
    adv = adv or 1e6
    sessions = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=days)
    frames, px = [], p0
    t = np.arange(78)                                  # 78 five-minute bars per session
    u = 1.0 + 2.2 * np.exp(-t / 6) + 1.8 * np.exp(-(77 - t) / 5)   # U-shape: open + close
    u /= u.sum()
    for d in sessions:
        times = pd.date_range(d + pd.Timedelta("9h30min"), periods=78, freq="5min", tz="America/New_York")
        r = rng.normal(0, vol / np.sqrt(252 * 78) * np.sqrt(u * 78), 78)
        c = px * np.exp(np.cumsum(r)); px = c[-1]
        v = (adv * np.exp(rng.normal(0, 0.25)) * u * np.exp(rng.normal(0, 0.3, 78))).round()
        frames.append(pd.DataFrame({"Open": c * (1 - r / 2), "High": c * (1 + abs(r)), "Low": c * (1 - abs(r)),
                                    "Close": c, "Volume": v}, index=times))
    return pd.concat(frames)


def expiries(ticker: str, n: int = 8) -> list[str]:
    today = pd.Timestamp.today().normalize()
    fridays = pd.date_range(today + pd.Timedelta(days=1), periods=n * 7, freq="W-FRI")[:n]
    return [d.strftime("%Y-%m-%d") for d in fridays]


def option_chain(ticker: str, expiry: str, spot: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(_seed(ticker) + _seed(expiry))
    _, vol, _, _ = _PROFILE.get(ticker, (100, 0.25, 1.0, 2e6))
    T = max((pd.Timestamp(expiry) - pd.Timestamp.today().normalize()).days, 1) / 365
    step = 1 if spot < 100 else 5 if spot < 500 else 10
    strikes = np.arange(round(spot * 0.8 / step) * step, spot * 1.2, step)
    iv = vol * 1.08 * (1 + 0.6 * (np.log(strikes / spot)) ** 2 * 10)   # mild smile, small premium
    d1 = (np.log(spot / strikes) + 0.5 * iv**2 * T) / (iv * np.sqrt(T))
    d2 = d1 - iv * np.sqrt(T)
    call = spot * norm.cdf(d1) - strikes * norm.cdf(d2)
    put = strikes * norm.cdf(-d2) - spot * norm.cdf(-d1)

    def frame(px):
        half = np.maximum(px * 0.03, 0.02)
        bid = np.round(np.maximum(px - half, 0), 2)
        ask = np.round(px + half, 2)
        df = pd.DataFrame({"strike": strikes, "bid": bid, "ask": ask, "lastPrice": np.round(px, 2),
                           "volume": rng.integers(0, 5000, len(strikes)),
                           "openInterest": rng.integers(0, 20000, len(strikes)), "impliedVolatility": iv})
        return df

    return frame(call), frame(put)


# --------------------------------------------------------------------------------------
# Morning-briefing demo sources (synthetic)
# --------------------------------------------------------------------------------------
_LEVELS = {"2YY=F": 3.9, "10Y=F": 4.2, "TIP": 110, "IEI": 118, "^TYX": 4.7, "DX-Y.NYB": 100, "USDJPY=X": 150, "EURUSD=X": 1.10, "GBPUSD=X": 1.30, "USDCNH=X": 7.1,
           "ES=F": 6000, "NQ=F": 21000, "^GSPC": 6000, "^NDX": 21000, "^RUT": 2300, "SI=F": 32, "HG=F": 4.6,
           "CL=F": 70, "BZ=F": 74, "NG=F": 3.5, "^N225": 39000, "^HSI": 21000, "000001.SS": 3300,
           "^KS11": 2600, "^STOXX50E": 5100, "^GDAXI": 20000, "^FTSE": 8300, "^FCHI": 7600, "^VIX3M": 19,
           "^MOVE": 95, "BTC-USD": 90000, "GC=F": 2700}


# realistic annual vols for demo instruments that have a level but no full profile
_LEVEL_VOL = {"DX-Y.NYB": 0.07, "USDJPY=X": 0.10, "EURUSD=X": 0.08, "GBPUSD=X": 0.08, "USDCNH=X": 0.04,
              "^GSPC": 0.16, "^NDX": 0.22, "ES=F": 0.16, "NQ=F": 0.22, "^RUT": 0.22, "GC=F": 0.15, "SI=F": 0.28,
              "HG=F": 0.22, "CL=F": 0.32, "BZ=F": 0.30, "NG=F": 0.55, "BTC-USD": 0.55}


# equity-market beta for those instruments (FX barely loads on stocks; USD/JPY and AUD a little)
_LEVEL_BETA = {"DX-Y.NYB": -0.05, "USDJPY=X": 0.15, "EURUSD=X": 0.05, "GBPUSD=X": 0.08, "USDCNH=X": -0.02,
               "GC=F": 0.0, "SI=F": 0.3, "HG=F": 0.4, "CL=F": 0.4, "BZ=F": 0.4, "NG=F": 0.1, "BTC-USD": 1.2}


def briefing_daily(ticker: str, days: int = 70) -> pd.DataFrame:
    df = daily_ohlcv(ticker, days)
    if ticker in _YIELD_MAP:
        return daily_ohlcv(ticker, days)
    if ticker in ("2YY=F", "10Y=F"):          # yield futures: level + small bp moves
        rng = np.random.default_rng(_seed(ticker))
        close = _LEVELS[ticker] + np.cumsum(rng.normal(0, 0.05, days))
        df = pd.DataFrame({"Open": close, "High": close + 0.03, "Low": close - 0.03, "Close": close,
                           "Volume": 1e5}, index=df.index)
    elif ticker in _LEVELS and ticker not in _PROFILE:
        df = df / df["Close"].iloc[0] * _LEVELS[ticker]
        df["Volume"] = 1e6
    return df


_FRED_DEMO = {  # sid: (base level, step size, frequency)
    "DGS2": (3.9, 0.04, "B"), "T10YIE": (2.3, 0.015, "B"), "BAMLH0A0HYM2": (3.0, 0.04, "B"), "BAMLC0A0CM": (0.9, 0.01, "B"),
    "EFFR": (3.88, 0.0, "B"), "DFEDTARU": (4.0, 0.0, "B"), "ECBDFR": (2.5, 0.0, "B"), "DFII5": (1.6, 0.03, "B"),
    "DFII10": (1.9, 0.03, "B"), "UNRATE": (4.1, 0.08, "MS"), "PAYEMS": (159000, 120, "MS"), "ICSA": (222000, 6000, "W-SAT"),
    "A191RL1Q225SBEA": (2.2, 0.8, "QS"), "RSAFS": (720000, 2500, "MS"), "UMCSENT": (62, 2.0, "MS"),
    "INDPRO": (103, 0.3, "MS"), "HOUST": (1350, 40, "MS"), "PCEPILFE": (125, 0.25, "MS"), "PPIFIS": (148, 0.3, "MS"),
    "CP0000EZ19M086NEST": (128, 0.25, "MS"), "LRHUTTTTEZM156S": (6.3, 0.05, "MS"), "CLVMNACSCAB1GQEA19": (3000000, 9000, "QS"),
    "GBRCPIALLMINMEI": (135, 0.3, "MS"), "LRHUTTTTGBM156S": (4.4, 0.06, "MS"), "JPNCPIALLMINMEI": (110, 0.2, "MS"),
    "LRUN64TTJPM156S": (2.5, 0.05, "MS"), "CPALCY01CAM661N": (160, 0.3, "MS"), "LRUNTTTTCAM156S": (6.6, 0.08, "MS"),
    "LRUNTTTTAUM156S": (4.2, 0.06, "MS"),
    "DGS5": (3.85, 0.04, "B"), "DGS10": (4.15, 0.04, "B"), "DGS30": (4.70, 0.035, "B"), "T5YIFR": (2.25, 0.012, "B"),
    "IORB": (3.90, 0.0, "B"),
    "WALCL": (6_560_000, 9000, "W-SAT"), "WRESBAL": (2_950_000, 35_000, "W-SAT"), "RRPONTSYD": (12, 4, "B"),
    "GDPNOW": (2.4, 0.4, "QS"), "STLENI": (1.9, 0.3, "QS"), "NFCI": (-0.48, 0.02, "W-SAT"), "STLFSI4": (-0.7, 0.08, "W-SAT"),
}


def _ou(rng, n: int, mean: float, speed: float, vol: float, start: float | None = None) -> np.ndarray:
    """Mean-reverting path (Ornstein-Uhlenbeck): realistic for yields and spreads, unlike a pure random walk."""
    x = np.empty(n)
    x[0] = mean if start is None else start
    for i in range(1, n):
        x[i] = x[i - 1] + speed * (mean - x[i - 1]) + rng.normal(0, vol)
    return x


_FI_CACHE: dict = {}


def _fi_block() -> dict[str, pd.Series]:
    """One coherent fixed-income world: a level + slope factor drive the whole Treasury curve, real yields are nominal
    minus a mean-reverting breakeven, and HY/IG spreads co-move (HY ~4x IG)."""
    end = pd.Timestamp.today().normalize() - pd.Timedelta(days=1)
    if end in _FI_CACHE:
        return _FI_CACHE[end]
    rng = np.random.default_rng(_seed("fixed-income-world"))
    n = 800
    idx = pd.bdate_range(end=end, periods=n)
    level = _ou(rng, n, 0.0, 0.004, 0.045)
    slope = _ou(rng, n, 0.0, 0.006, 0.025)
    belly = _ou(rng, n, 0.0, 0.02, 0.012)
    base = {"DGS2": 3.95, "DGS5": 3.90, "DGS10": 4.15, "DGS30": 4.70}
    load = {"DGS2": -1.0, "DGS5": -0.3, "DGS10": 0.5, "DGS30": 1.0}
    out = {}
    for k in base:
        out[k] = base[k] + level + load[k] * slope + (belly if k == "DGS5" else 0) + rng.normal(0, 0.006, n)
    be10 = _ou(rng, n, 2.30, 0.01, 0.012)
    be5 = be10 - 0.05 + _ou(rng, n, 0.0, 0.05, 0.008)
    out["DFII10"] = out["DGS10"] - be10
    out["DFII5"] = out["DGS5"] - be5
    out["T10YIE"] = be10 + rng.normal(0, 0.004, n)
    out["T5YIFR"] = 2 * be10 - be5 + rng.normal(0, 0.006, n)
    credit = _ou(rng, n, 0.0, 0.008, 0.025)
    out["BAMLH0A0HYM2"] = 3.10 + 4.0 * credit + rng.normal(0, 0.02, n)
    out["BAMLC0A0CM"] = 0.90 + 1.0 * credit + rng.normal(0, 0.006, n)
    out["BAMLH0A3HYC"] = 9.20 + 11.0 * credit + rng.normal(0, 0.06, n)           # CCC: ~3x HY beta
    _FI_CACHE.clear()
    _FI_CACHE[end] = res = {k: pd.Series(v, index=idx) for k, v in out.items()}
    return res


def fred_series(sid: str) -> pd.Series:
    sid = {"CPIAUCNS": "CPIAUCSL", "CPILFENS": "CPILFESL"}.get(sid, sid)          # demo CPI has no seasonal pattern
    rng = np.random.default_rng(_seed(sid))
    if sid in ("CPIAUCSL", "CPILFESL"):
        idx = pd.date_range(end=pd.Timestamp.today() - pd.DateOffset(months=1), periods=30, freq="MS")
        g = 0.0024 if sid == "CPIAUCSL" else 0.0026
        return pd.Series(300 * np.exp(np.cumsum(rng.normal(g, 0.0012, 30))), index=idx)
    if sid.startswith("IRLTLT01"):
        idx = pd.date_range(end=pd.Timestamp.today() - pd.DateOffset(months=1), periods=36, freq="MS")
        base = {"US": 4.3, "DE": 2.7, "GB": 4.6, "JP": 1.6, "CA": 3.4, "AU": 4.5, "CH": 0.6, "IT": 3.7, "FR": 3.3, "NZ": 4.6}
        return pd.Series(base.get(sid[8:10], 3.0) + np.cumsum(rng.normal(0, 0.08, 36)), index=idx)
    fi = _fi_block()
    if sid in fi:
        return fi[sid]
    if sid == "SOFR":                                     # EFFR-ish with noise and quarter-end funding spikes
        idx = pd.bdate_range(end=pd.Timestamp.today() - pd.Timedelta(days=1), periods=800)
        from analytics.fixedincome import is_quarter_end_window
        spikes = is_quarter_end_window(idx) * rng.uniform(0.04, 0.14, len(idx))
        return pd.Series(3.89 + rng.normal(0, 0.008, len(idx)) + spikes, index=idx)
    base, step, freq = _FRED_DEMO.get(sid, (2.0, 0.02, "B"))
    end = pd.Timestamp.today() - pd.Timedelta(days=1)
    n = {"B": 800, "W-SAT": 120, "MS": 48, "QS": 20}[freq]
    if freq == "MS":
        end = end - pd.DateOffset(months=1)
    if freq == "QS":
        end = end - pd.DateOffset(months=4)
    idx = pd.bdate_range(end=end, periods=n) if freq == "B" else pd.date_range(end=end, periods=n, freq=freq)
    drift = step * 0.25 if sid in ("PAYEMS", "RSAFS", "INDPRO", "PCEPILFE", "PPIFIS", "CP0000EZ19M086NEST",
                                    "GBRCPIALLMINMEI", "JPNCPIALLMINMEI", "CPALCY01CAM661N", "CLVMNACSCAB1GQEA19") else 0
    if sid in ("GDPNOW", "STLENI", "NFCI", "STLFSI4", "UNRATE", "LRHUTTTTEZM156S", "LRHUTTTTGBM156S", "LRUN64TTJPM156S", "LRUNTTTTCAM156S",
               "LRUNTTTTAUM156S", "UMCSENT", "A191RL1Q225SBEA", "ICSA", "HOUST"):
        vals = base + rng.normal(0, step, n).cumsum() * 0.3
    else:
        vals = base + np.cumsum(rng.normal(drift, step, n))
    return pd.Series(vals, index=idx)


def news(n: int = 5) -> list[dict]:
    now = pd.Timestamp.now(tz="UTC")
    titles = ["[Demo] Treasury yields edge higher ahead of inflation data",
              "[Demo] Dollar firms against yen as rate differentials widen",
              "[Demo] Biotech shares rally after positive late-stage trial readout",
              "[Demo] Oil slips as inventories build more than expected",
              "[Demo] European stocks open mixed; autos lag on tariff worries",
              "[Demo] Asian markets close higher led by chipmakers"]
    return [{"title": t, "publisher": "Demo Wire", "link": None, "time": now - pd.Timedelta(minutes=25 * (i + 1))}
            for i, t in enumerate(titles[:n])]


def movers(n: int = 5) -> list[dict]:
    rng = np.random.default_rng(3)
    syms = [("MRNA", "Moderna"), ("NVDA", "NVIDIA"), ("VRTX", "Vertex Pharma"), ("TSLA", "Tesla"),
            ("BIIB", "Biogen"), ("XOM", "Exxon Mobil")]
    out = [{"symbol": s, "name": nm, "price": float(rng.uniform(30, 500)), "pct": float(rng.choice([-1, 1]) * rng.uniform(3, 12)),
            "rel_volume": float(rng.uniform(1.2, 4.5)), "mkt_cap": np.nan,
            "long_name": nm, "asof": _demo_session()} for s, nm in syms]
    return sorted(out, key=lambda r: -abs(r["pct"]))[:n]


def _demo_session() -> pd.Timestamp:
    """Latest weekday, so demo movers always have a valid session."""
    return pd.offsets.BDay().rollback(pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize())


def mover_charts() -> dict[str, pd.Series]:
    """Synthetic 5-minute path from the previous close to the mover's price."""
    out = {}
    for i, m in enumerate(movers(6)):
        rng = np.random.default_rng(100 + i)
        idx = pd.date_range(_demo_session() + pd.Timedelta(hours=9.5), periods=78, freq="5min", tz="America/New_York")
        prev = m["price"] / (1 + m["pct"] / 100)
        noise = rng.normal(0, 0.002, 78).cumsum()
        noise -= np.linspace(0, noise[-1], 78)
        out[m["symbol"]] = pd.Series(np.linspace(prev + (m["price"] - prev) * 0.6, m["price"], 78) * (1 + noise), idx)
    return out


def headline_pool() -> list[dict]:
    now = pd.Timestamp.now(tz="UTC")
    titles = ["[Demo] Treasury yields rise and stocks slip ahead of jobs data",
              "[Demo] Apple raises full-year forecast on strong demand",
              "[Demo] Equity funds see largest weekly outflow of the quarter",
              "[Demo] Biotech shares climb as deal hopes return",
              "[Demo] Yen firms as Bank of Japan signals tighter policy"]
    return [{"title": t, "publisher": "Demo Wire", "link": None, "time": now - pd.Timedelta(minutes=25 * (i + 1))}
            for i, t in enumerate(titles)]


def mover_evidence() -> dict[str, dict]:
    """Synthetic evidence covering each kind of answer, including 'no clear catalyst'."""
    day = _demo_session()
    t = min((day + pd.Timedelta(hours=15)).tz_localize("America/New_York").tz_convert("UTC"),
            pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=30))
    out = {}
    for i, m in enumerate(movers(6)):
        up = m["pct"] >= 0
        ev = {"news": [], "earnings": [], "ratings": [], "filings": [], "sector": "", "name": m["name"]}
        word = "jumps" if up else "falls"
        story = {"publisher": "Demo Wire", "link": None, "time": t, "summary": "Synthetic story for demo mode."}
        if i == 0:
            ev["news"] = [{**story, "title": f"[Demo] {m['name']} {word} after quarterly earnings"}]
        elif i == 1:
            ev["news"] = [{**story, "title": f"[Demo] {m['name']} in supply contract talks"}]
        elif i == 2:
            ev["ratings"] = [{"time": t, "firm": "[Demo] Broker", "to": "Buy" if up else "Sell",
                              "action": "up" if up else "down", "target": 120.0, "prior_target": 100.0}]
        elif i == 3:
            ev["earnings"] = [{"time": t, "estimate": 1.00, "actual": 1.20 if up else 0.80}]
        out[m["symbol"]] = ev
    return out


# --------------------------------------------------------------------------------------
# Terminal demo sources (synthetic)
# --------------------------------------------------------------------------------------
_FX_LVL = {"EUR": 1.10, "GBP": 1.30, "AUD": 0.66, "NZD": 0.60, "USD": 1.0, "CAD": 0.73, "CHF": 1.18, "JPY": 0.0066}


def _ccy_paths(hours: int = 24 * 7) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(11)
    drift = {"GBP": 0.00004, "USD": 0.00002, "JPY": -0.00002, "EUR": -0.00004, "NZD": -0.00003}
    return {c: _FX_LVL[c] * np.exp(np.cumsum(rng.normal(drift.get(c, 0), 0.0006, hours))) for c in _FX_LVL}


def hourly_fx(tickers) -> pd.DataFrame:
    hours = 24 * 7
    idx = pd.date_range(end=pd.Timestamp.now(tz="UTC").floor("h"), periods=hours, freq="h")
    usd_val = _ccy_paths(hours)            # value of 1 unit of each currency in "USD-ish" terms
    out = {}
    for t in tickers:
        pair = t.replace("=X", "")
        b, q = pair[:3], pair[3:]
        if b in usd_val and q in usd_val:
            out[t] = usd_val[b] / usd_val[q]
    return pd.DataFrame(out, index=idx)


def monthly(tickers, years: int = 25) -> pd.DataFrame:
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=years * 12, freq="ME")
    out = {}
    for t in tickers:
        rng = np.random.default_rng(_seed(t) + 17)
        season = np.sin(np.arange(12) * 2 * np.pi / 12 + _seed(t) % 6) * 0.008
        r = rng.normal(0.004, 0.04, len(idx)) + np.tile(season, years)[:len(idx)]
        out[t] = 100 * np.exp(np.cumsum(r))
    return pd.DataFrame(out, index=idx)


def cot(codes, weeks: int = 160) -> pd.DataFrame:
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=weeks, freq="W-TUE")
    rows = []
    for c in codes:
        rng = np.random.default_rng(_seed(c))
        oi = 400_000
        spec = np.clip(0.5 + np.cumsum(rng.normal(0, 0.02, weeks)), 0.15, 0.85)
        hedge = np.clip(1 - spec + rng.normal(0, 0.03, weeks), 0.1, 0.9)
        retail = np.clip(0.5 + rng.normal(0, 0.08, weeks), 0.2, 0.8)
        for i, d in enumerate(idx):
            rows.append({"cftc_contract_market_code": c, "date": d, "report_date_as_yyyy_mm_dd": d.isoformat(),
                         "open_interest_all": oi,
                         "noncomm_positions_long_all": oi * 0.4 * spec[i], "noncomm_positions_short_all": oi * 0.4 * (1 - spec[i]),
                         "comm_positions_long_all": oi * 0.5 * hedge[i], "comm_positions_short_all": oi * 0.5 * (1 - hedge[i]),
                         "nonrept_positions_long_all": oi * 0.1 * retail[i], "nonrept_positions_short_all": oi * 0.1 * (1 - retail[i])})
    return pd.DataFrame(rows)


def econ_calendar() -> pd.DataFrame:
    t = pd.Timestamp.today().normalize()
    ev = [("Nonfarm Payrolls", "US", -150, "119K", "50K", "22K"), ("Unemployment Rate", "US", -150, "4.4%", "4.4%", "4.3%"),
          ("Core CPI m/m", "US", -110, "0.2%", "0.3%", "0.3%"), ("Retail Sales m/m", "US", -100, "0.6%", "0.4%", "0.2%"),
          ("Initial Jobless Claims", "US", -16, "216K", "225K", "220K"), ("GDP q/q (2nd est.)", "US", -15, "2.9%", "2.8%", "3.8%"),
          ("CPI y/y (Flash)", "EU", -60, "2.1%", "2.2%", "2.1%"), ("Unemployment Rate", "EU", -70, "6.4%", "6.3%", "6.3%"),
          ("German Ifo Business Climate", "DE", -80, "87.6", "88.5", "88.4"), ("CPI y/y", "GB", -200, "3.6%", "3.6%", "3.8%"),
          ("Tokyo Core CPI y/y", "JP", -12, "2.8%", "2.7%", "2.5%"), ("Employment Change", "CA", -130, "67K", "-5K", "60K"),
          ("Employment Change", "AU", -140, "42K", "20K", "15K"), ("ISM Manufacturing PMI", "US", 34, "", "48.6", "48.2"),
          ("ECB President Speaks", "EU", 30, "", "", ""), ("BoJ Gov Ueda Speaks", "JP", 70, "", "", ""),
          ("Nonfarm Payrolls", "US", 154, "", "45K", "119K")]
    return pd.DataFrame([{"Event": e, "Region": r, "Event Time": t + pd.Timedelta(hours=h), "Actual": a,
                          "Expected": ex, "Last": la} for e, r, h, a, ex, la in ev])


def feed(n: int = 60) -> list[dict]:
    now = pd.Timestamp.now(tz="UTC")
    heads = [("[Demo] Fed officials signal patience as inflation stays sticky", ["^TNX", "DX-Y.NYB"]),
             ("[Demo] ECB's governing council debates further tightening", ["EURUSD=X", "^GDAXI"]),
             ("[Demo] Oil climbs as OPEC+ extends supply discipline", ["CL=F", "BZ=F"]),
             ("[Demo] Yen slides as BoJ keeps policy unchanged", ["USDJPY=X"]),
             ("[Demo] Gold hits record as real yields ease", ["GC=F"]),
             ("[Demo] Chip stocks rally on AI capex guidance", ["NQ=F", "^NDX"]),
             ("[Demo] US proposes new tariffs; China pushes back", ["ES=F", "DX-Y.NYB", "HG=F"]),
             ("[Demo] UK inflation surprises higher, gilts sell off", ["GBPUSD=X"]),
             ("[Demo] Australian CPI beats; RBA hike bets build", ["AUDUSD=X"]),
             ("[Demo] Bitcoin rebounds with risk appetite", ["BTC-USD"])]
    return [{"title": h, "publisher": "Demo Wire", "link": None, "time": now - pd.Timedelta(minutes=17 * (i + 1)),
             "tickers": tk} for i, (h, tk) in enumerate(heads[:n])]


# ======================================================================================
# v4 sources (shapes match what the live parsers return)
# ======================================================================================
def kalshi() -> pd.DataFrame:
    close = pd.Timestamp("2026-12-09 19:00", tz="UTC")
    rows = []
    def add(series, event, outs, close_time):
        for o, p in outs:
            rows.append({"series": series, "event": event, "ticker": f"{event}-{o[:6]}", "title": o, "outcome": o,
                         "yes_bid": max(p - 0.01, 0), "yes_ask": min(p + 0.01, 1), "last": p, "prob": p,
                         "volume": 250000 * p + 1000, "open_interest": 90000 * p, "close_time": close_time, "status": "active"})
    add("KXFEDDECISION", "KXFEDDECISION-26DEC", [("Cut 25bps", 0.72), ("Hold", 0.26), ("Hike 25bps", 0.01),
                                                  ("Cut >25bps", 0.01)], close)
    add("KXFED", "KXFED-26DEC", [("Above 3.50%", 0.97), ("Above 3.75%", 0.27), ("Above 4.00%", 0.02)], close)
    add("KXFED", "KXFED-27JAN", [("Above 3.25%", 0.95), ("Above 3.50%", 0.62), ("Above 3.75%", 0.15)],
        close + pd.Timedelta(days=49))
    add("KXCPIYOY", "KXCPIYOY-26NOV", [("Above 2.8%", 0.81), ("Above 3.0%", 0.48), ("Above 3.2%", 0.17)],
        pd.Timestamp("2026-12-10 13:30", tz="UTC"))
    add("KXPAYROLLS", "KXPAYROLLS-26NOV", [("Above 0K", 0.86), ("Above 50K", 0.61), ("Above 100K", 0.33),
                                            ("Above 150K", 0.12)], pd.Timestamp("2026-12-04 13:30", tz="UTC"))
    add("KXU3", "KXU3-26NOV", [("Above 4.3%", 0.74), ("Above 4.4%", 0.41), ("Above 4.5%", 0.14)],
        pd.Timestamp("2026-12-04 13:30", tz="UTC"))
    return pd.DataFrame(rows)


def dbnomics(sid: str) -> pd.Series:
    rng = np.random.default_rng(_seed(sid))
    idx = pd.date_range(end=pd.Timestamp.today() - pd.DateOffset(months=2), periods=48, freq="MS")
    if sid.startswith("STATJP"):
        return pd.Series(110 * np.exp(np.cumsum(rng.normal(0.0018, 0.002, 48))), index=idx)
    base = {"une_rt_m": 6.3, "GBR": 3.4, "D7G7": 3.4, "JPN": 2.6, "CAN": 2.2, "prc_hicp": 2.2}
    b = next((v for k, v in base.items() if k in sid), 2.5)
    return pd.Series(b + np.cumsum(rng.normal(0, 0.12, 48)) * 0.4, index=idx)


def cot_report(codes, report: str, weeks: int = 160) -> pd.DataFrame:
    """Normalized frame: date, code, open_interest_all, <group>_long/_short."""
    from sources import COT_GROUPS
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=weeks, freq="W-TUE")
    shares = {0: 0.35, 1: 0.35, 2: 0.2, 3: 0.1}
    rows = []
    for c in codes:
        rng = np.random.default_rng(_seed(c + report))
        oi = 400_000
        paths = [np.clip(0.5 + np.cumsum(rng.normal(0, 0.02, weeks)) * (1 if i != 1 else -1), 0.12, 0.88)
                 for i in range(4)]
        for i, d in enumerate(idx):
            r = {"cftc_contract_market_code": c, "date": d, "open_interest_all": oi}
            for j, g in enumerate(COT_GROUPS[report]):
                r[f"{g}_long"] = oi * shares[j] * paths[j][i]
                r[f"{g}_short"] = oi * shares[j] * (1 - paths[j][i])
            rows.append(r)
    return pd.DataFrame(rows)


def _curve(tenors: dict[str, float], days: int = 400, seed: str = "c") -> pd.DataFrame:
    rng = np.random.default_rng(_seed(seed))
    idx = pd.bdate_range(end=pd.Timestamp.today() - pd.Timedelta(days=1), periods=days)
    level = np.cumsum(rng.normal(0, 0.035, days))
    slope = np.cumsum(rng.normal(0, 0.015, days))
    out = {}
    for i, (t, base) in enumerate(tenors.items()):
        w = i / max(len(tenors) - 1, 1)
        out[t] = base + level + slope * (w - 0.5) + rng.normal(0, 0.01, days)
    return pd.DataFrame(out, index=idx).round(3)


def treasury_curve() -> pd.DataFrame:
    return _curve({"1M": 3.95, "3M": 3.9, "6M": 3.8, "1Y": 3.65, "2Y": 3.5, "3Y": 3.5, "5Y": 3.62, "7Y": 3.82,
                   "10Y": 4.05, "20Y": 4.58, "30Y": 4.65}, seed="ust")


def ecb_curve() -> pd.DataFrame:
    return _curve({"1Y": 1.95, "2Y": 2.0, "5Y": 2.25, "10Y": 2.65, "30Y": 3.05}, seed="ecb")


def boc_curve() -> pd.DataFrame:
    return _curve({"2Y": 2.55, "5Y": 2.8, "10Y": 3.25, "30Y": 3.6}, seed="boc")


def jgb_curve() -> pd.DataFrame:
    return _curve({"1Y": 0.85, "2Y": 1.05, "5Y": 1.4, "10Y": 1.85, "20Y": 2.75, "30Y": 3.2, "40Y": 3.5}, seed="jgb")


def cleveland() -> dict[str, pd.DataFrame]:
    mom = pd.DataFrame({"Month": ["November 2026", "October 2026"], "CPI": [0.21, 0.27], "Core CPI": [0.24, 0.26],
                        "PCE": [0.19, 0.24], "Core PCE": [0.22, 0.25], "Updated": ["11/26", "11/26"]})
    yoy = pd.DataFrame({"Month": ["November 2026", "October 2026"], "CPI": [2.98, 3.02], "Core CPI": [3.05, 3.08],
                        "PCE": [2.71, 2.76], "Core PCE": [2.88, 2.91], "Updated": ["11/26", "11/26"]})
    q = pd.DataFrame({"Quarter": ["2026:Q4"], "CPI": [2.9], "Core CPI": [3.1], "PCE": [2.6], "Core PCE": [2.9],
                      "Updated": ["11/26"]})
    return {"mom": mom, "yoy": yoy, "quarter": q}


def vx_curve(spot: float = 16.4) -> pd.DataFrame:
    exp = pd.date_range(pd.Timestamp.today().normalize(), periods=8, freq="MS") + pd.Timedelta(days=15)
    px = spot + 3.2 * (1 - np.exp(-np.arange(1, 9) / 2.5))
    codes = "FGHJKMNQUVXZ"
    return pd.DataFrame({"contract": [f"{codes[d.month - 1]}{d.year % 10}" for d in exp], "expiry": exp, "price": px.round(3)})


def gdelt(n: int = 40) -> list[dict]:
    now = pd.Timestamp.now(tz="UTC")
    src = [("[Demo] Bundesbank warns on German industrial slowdown", "Germany"),
           ("[Demo] Japan's finance ministry watches yen moves closely", "Japan"),
           ("[Demo] China's central bank trims reserve requirement", "China"),
           ("[Demo] Brazil real rallies as fiscal plan advances", "Brazil"),
           ("[Demo] UK gilt yields rise ahead of budget", "United Kingdom"),
           ("[Demo] Canada adds jobs, BoC cut bets fade", "Canada"),
           ("[Demo] Australia's RBA holds, flags sticky services inflation", "Australia"),
           ("[Demo] India's rupee hits record low on outflows", "India"),
           ("[Demo] Mexico peso steadies after Banxico decision", "Mexico"),
           ("[Demo] South Africa rand gains on metals rally", "South Africa"),
           ("[Demo] US Treasury refunding keeps coupon sizes steady", "United States"),
           ("[Demo] France spreads widen on budget politics", "France")]
    return [{"title": t, "link": None, "time": now - pd.Timedelta(minutes=23 * (i + 1)), "publisher": "demo.example",
             "country": c, "language": "English"} for i, (t, c) in enumerate(src[:n])]


def sec_facts(ticker: str) -> pd.DataFrame:
    rng = np.random.default_rng(_seed(ticker))
    yrs = list(range(2020, 2026))
    rev = 1e9 * np.cumprod(1 + rng.normal(0.08, 0.06, 6)) * (1 + _seed(ticker) % 40)
    ni = rev * rng.normal(0.12, 0.05, 6)
    return pd.DataFrame({"Revenue": rev, "Net income": ni, "Operating income": ni * 1.3,
                         "Diluted EPS": ni / 1e9 * 0.8, "Cash": rev * 0.25}, index=yrs)


def earnings_calendar() -> pd.DataFrame:
    t = pd.Timestamp.today().normalize()
    rows = [("CRM", "Salesforce", 1, 2.86, None), ("MRVL", "Marvell", 1, 0.76, None), ("AVGO", "Broadcom", 9, 1.86, None),
            ("ORCL", "Oracle", 12, 1.64, None), ("COST", "Costco", 14, 4.27, None), ("ADBE", "Adobe", 13, 5.4, None),
            ("HPE", "HP Enterprise", -1, 0.58, 0.62), ("DELL", "Dell", -2, 2.49, 2.59)]
    return pd.DataFrame([{"Symbol": s, "Company": c, "Event Start Date": t + pd.Timedelta(days=d, hours=21),
                          "EPS Estimate": e, "Reported EPS": r,
                          "Surprise(%)": (r / e - 1) * 100 if r else None} for s, c, d, e, r in rows])


def content_items() -> list[dict]:
    """Synthetic For You items across every arena (titles marked [Demo])."""
    from content_sources import ARENAS
    rng = np.random.default_rng(7)
    now = pd.Timestamp.now(tz="UTC")
    themes = {
        "Markets & macro": ["What the Fed is really pricing", "Inside the Treasury basis trade", "Why oil and the dollar "
                            "moved together", "Inflation is sticky: what now?", "Liquidity, QT and the repo market"],
        "Sales & trading / Wall Street careers": ["A day on a rates trading desk", "How to ace a sales & trading "
                                                  "superday", "From athlete to trader", "What desk heads look for"],
        "Investing & stock picking": ["Building a stock pitch that wins", "Deep dive: a quiet compounder",
                                      "How a hedge fund PM sizes positions", "Valuation in one hour"],
        "Options, vol & quant": ["Volatility explained for beginners", "Trend following through every crisis",
                                 "Gamma, VIX and market structure"],
        "Private equity & owning businesses": ["Buying a car wash with an SBA loan", "Search funds 101",
                                               "How small business acquisitions really work"],
        "Self-improvement & performance": ["The science of focus", "Habits that compound",
                                           "Handling pressure like an elite athlete", "Sleep and performance"],
        "Sales, communication & networking": ["Cold outreach that gets replies", "Speak with authority in 5 steps",
                                              "Networking without being awkward"],
        "Baseball & pitching": ["How pitchers add velocity", "Spin rate and pitch design explained"],
        "Golf": ["Course management for mid handicaps", "Lower scores without changing your swing"],
    }
    out = []
    for arena, titles in themes.items():
        for j, t in enumerate(titles):
            for fmt in ("Podcast", "Video"):
                k = len(out)
                src = f"Demo {('Show' if fmt == 'Podcast' else 'Channel')} {k % 7 + 1}"
                out.append({"id": f"demo:{k}", "title": f"[Demo] {t}" + (" (video)" if fmt == "Video" else ""),
                            "source": src, "source_id": f"demo:{src}", "url": "https://example.com/",
                            "format": fmt, "published": str(now - pd.Timedelta(days=int(rng.integers(0, 40)))),
                            "minutes": float(rng.choice([12, 25, 45, 60, 90])), "description": t + ". " +
                            " ".join(ARENAS[arena]["keywords"][:4]), "arena": arena, "query": "", "thumb": None})
    return out


# ======================================================================================
# v7 demo feeds: NY Fed reference rates + SOMA, Treasury TGA + auctions, BIS REER, EIA stocks, liquidity FRED
# ======================================================================================
def _end_bday() -> pd.Timestamp:
    return pd.bdate_range(end=pd.Timestamp.today().normalize() - pd.Timedelta(days=1), periods=1)[0]


def nyfed_rates(n: int = 260) -> dict:
    """Coherent with demo EFFR (3.88) / IORB (3.90): repo trades a touch above EFFR, spikes at quarter-ends."""
    from analytics.fixedincome import is_quarter_end_window
    rng = np.random.default_rng(_seed("nyfed"))
    idx = pd.bdate_range(end=_end_bday(), periods=n)
    qe = is_quarter_end_window(idx) * rng.uniform(0.03, 0.12, n)
    tgcr = 3.87 + rng.normal(0, 0.006, n) + qe
    h = pd.DataFrame({"TGCR": tgcr, "BGCR": tgcr + np.abs(rng.normal(0.004, 0.004, n)),
                      "SOFR": tgcr + 0.012 + np.abs(rng.normal(0, 0.006, n)) + qe * 0.3,
                      "EFFR": np.full(n, 3.88), "OBFR": np.full(n, 3.87)}, index=idx).round(2)
    last = h.iloc[-1]
    latest = pd.DataFrame([{"date": idx[-1], "type": k, "rate": float(v), "volume_bn": vol, "p1": float(v) - 0.05,
                            "p99": float(v) + 0.07} for (k, v), vol in zip(last.items(), [1010, 1090, 2750, 95, 225])])
    return {"latest": latest, "history": h}


def soma_summary() -> pd.DataFrame:
    """Weekly SOMA ($bn): runoff until Dec-2025, then reserve-management bill purchases."""
    idx = pd.date_range(end=pd.Timestamp.today().normalize(), periods=160, freq="W-WED")
    stop = pd.Timestamp("2025-12-03")
    wk = np.arange(len(idx))
    run = np.where(idx < stop, -(idx < stop).sum() + wk, 0)          # weeks before the stop (negative)
    after = np.clip((idx - stop).days / 7, 0, None)
    bills = 195 + after * 4.5
    notes = 4180 + np.where(idx < stop, -run * 4.0, 0) - np.where(idx < stop, 0, 0)
    mbs = 2100 + np.where(idx < stop, -run * 3.6, 0) - after * 3.4
    tips = np.full(len(idx), 280.0)
    df = pd.DataFrame({"bills": bills, "notesbonds": notes, "tips": tips, "frn": 18.0, "mbs": mbs, "cmbs": 7.5,
                       "agencies": 2.3}, index=idx)
    df["total"] = df.sum(axis=1)
    df["treasuries"] = df[["bills", "notesbonds", "tips", "frn"]].sum(axis=1)
    df["mbs_total"] = df["mbs"] + df["cmbs"]
    return df.round(1)


def tga() -> pd.Series:
    rng = np.random.default_rng(_seed("tga"))
    idx = pd.bdate_range(end=_end_bday(), periods=320)
    tax = np.isin(idx.month, [4, 6, 9, 12]) & (idx.day >= 15) & (idx.day <= 20)
    x = 850 + np.cumsum(rng.normal(0, 18, len(idx)) + tax * 22) * 0.35
    return pd.Series(np.clip(x, 450, 1100), index=idx).round(1)


def auctions() -> pd.DataFrame:
    rng = np.random.default_rng(_seed("auctions"))
    base = {"2-Year": (3.85, 2.6, 69), "5-Year": (3.92, 2.4, 70), "10-Year": (4.22, 2.5, 42), "30-Year": (4.78, 2.4, 25)}
    rows = []
    for k, (y, btc, size) in base.items():
        for i in range(8):
            d = pd.Timestamp.today().normalize() - pd.DateOffset(months=i) - pd.Timedelta(days=4)
            rows.append({"term": k, "type": "Bond" if k == "30-Year" else "Note", "auction_date": d,
                         "issue_date": d + pd.Timedelta(days=7), "high_yield": round(y + rng.normal(0, 0.08), 3),
                         "bid_to_cover": round(btc + rng.normal(0, 0.12), 2), "offering_bn": size,
                         "indirect_pct": round(65 + rng.normal(0, 5), 1), "cusip": f"91282C{k[:2].strip('-')}{i}X"})
    return pd.DataFrame(rows).sort_values("auction_date", ascending=False).reset_index(drop=True)


def bis_reer() -> pd.DataFrame:
    rng = np.random.default_rng(_seed("reer"))
    idx = pd.date_range(end=pd.Timestamp.today().normalize() - pd.DateOffset(months=1), periods=300, freq="MS")
    lvl = {"USD": 112, "EUR": 96, "JPY": 72, "GBP": 101, "CHF": 106, "CAD": 94, "AUD": 98, "NZD": 97}
    out = {}
    for c, end in lvl.items():
        walk = np.cumsum(rng.normal(0, 1.3, len(idx)))
        walk = walk - walk[-1]
        out[c] = 100 + (walk * 0.8) + (end - 100) * np.linspace(0.2, 1, len(idx))
    return pd.DataFrame(out, index=idx).round(2)


def eia_stocks() -> dict[str, pd.Series]:
    rng = np.random.default_rng(_seed("eia"))
    idx = pd.date_range(end=pd.Timestamp.today().normalize() - pd.Timedelta(days=2), periods=160, freq="W-FRI")
    season = np.sin((idx.day_of_year / 365.25 - 0.2) * 2 * np.pi)
    com = 430000 + season * 18000 + np.cumsum(rng.normal(0, 2500, len(idx))) * 0.4
    return {"WCESTUS1": pd.Series(com.round(0), index=idx),
            "WCSSTUS1": pd.Series((395000 + np.arange(len(idx)) * 120).astype(float), index=idx),
            "W_EPC0_SAX_YCUOK_MBBL": pd.Series((24000 + season * 3000 + rng.normal(0, 600, len(idx))).round(0),
                                               index=idx)}
