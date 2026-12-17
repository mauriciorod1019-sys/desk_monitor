"""Top 5 headlines: one per desk slot. Pure logic: no HTTP, no Streamlit.

Slots: macro driver, single-stock story, flow/positioning, sector theme, wildcard (abroad, commodities, credit).
A headline must pass three checks, or the slot stays empty:
  1. Does it change what someone trades today?   fresh (<24h), trusted source, and matches a tradable topic
  2. Who's affected?                             it maps to named stocks, ETFs or sectors
  3. What's the takeaway?                        its topic has a one-line, trade-relevant read
Takeaways are fixed desk rules of thumb for each topic. They say what to watch and never predict direction.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from analytics import catalysts as cat

MAX_AGE_HOURS = 24
SLOTS = {"macro": "Macro driver", "stock": "Single-stock story", "flow": "Flow / positioning",
         "sector": "Sector theme", "wild": "Wildcard"}

TRUSTED = re.compile(r"reuters|bloomberg|cnbc|wall street journal|\bwsj\b|financial times|\bft\b|barron|marketwatch|"
                     r"yahoo finance|associated press|investor's business daily|business ?wire|pr ?newswire|"
                     r"globe ?newswire|demo wire", re.I)
_TOP = re.compile(r"reuters|bloomberg|wall street journal|\bwsj\b|financial times|\bft\b|cnbc", re.I)
_SKIP = re.compile(
    r"\?|^\s*(how|why|what|opinion|commentary)\b|newsletter|podcast|\bpoll finds\b|"
    r"retire|401\(?k|mortgage tips|credit cards?|savings account|social security|personal finance|student loan|"
    r"gen z|millennials|dividend stocks|stocks? to (?:buy|watch)|top picks?|i'm buying|should you|"
    r"better buy|get a grip|stocks that explain|cramer|fast money|\bthis \w*\s*(?:\w+ )?stock\b|declares? .*(?:distribution|dividend)|"
    r"company announcement|\bcandidate\b|could be next|ghost of|class action|shareholder alert|law firm|markets? [ap]\.m\.", re.I)
_POLITICS = re.compile(r"senat\w+|congress|election|democrat\w*|republican\w*|white house|governor|campaign", re.I)
_CRYPTO = re.compile(r"bitcoin|crypto\w*|ethereum|stablecoin", re.I)
_EQUITY = re.compile(r"\bstocks?\b|shares?\b|equit\w+|wall street|s&p|nasdaq|futures|dow\b|yields?|stake", re.I)
_FOREIGN = re.compile(r"nigeria\w*|africa\w*|india\w*|australia\w*|japan\w*|china|chinese|beijing|hong kong|korea\w*|"
                      r"europe\w*|euro ?zone|\becb\b|\bboj\b|bank of (?:japan|england)|\buk\b|german\w*|france|french|canad\w+|"
                      r"brazil\w*|mexic\w+|saudi|dangote|\btata\b", re.I)
# Wildcards need a market or supply link in the headline. Naming a country isn't enough.
_MARKET = re.compile(r"\bstocks?\b|shares|equit\w+|bonds?\b|yields?|spreads?|\byen\b|yuan|\beuro\b|currency|nikkei|"
                     r"hang seng|stoxx|\bDAX\b|rate[- ](?:hike|cut|rise)s?|interest rates?|tighter policy|stimulus|"
                     r"export (?:curbs?|bans?|controls?)|restricts? exports?|tariffs?|\bOPEC\b|"
                     r"(?:oil|crude|brent|gold|copper|silver)\b.*\b(?:prices?|ris\w+|rose|falls?|fell|slips?|slid\w*|"
                     r"jumps?|gains?|drops?|climbs?|surges?|losses|record|output|supply)|financing|\bdebt\b|loans?", re.I)
_BILLION = re.compile(r"\$\s?\d[\d.,]*\s*(?:billion|bn|b)\b", re.I)
_WIRE = re.compile(r"business ?wire|pr ?newswire|globe ?newswire", re.I)
_PAST = re.compile(r"\b(?:last week|last month|for november|rough november)\b", re.I)


@dataclass(frozen=True)
class Topic:
    name: str
    pattern: str
    why: str
    watch: str = ""             # "" = the story itself must name the stocks
    data: tuple = ()            # market keys whose live move is shown next to the takeaway
    weight: float = 0


TOPICS = {
    "macro": [
        Topic("Jobs", r"jobs (?:data|report)|payrolls?|unemployment|job openings|jobless claims|\bJOLTS\b",
              "Hot jobs data can lift yields and pressure high-multiple stocks. Weak data can lower yields but raise "
              "growth worries.", "SPY, QQQ, IWM, XLF, XLRE", ("10Y=F", "ES=F"), 2),
        Topic("Inflation", r"\bCPI\b|\bPCE\b|\bPPI\b|inflation",
              "Inflation resets Fed pricing: rate-sensitive growth, small caps and real estate usually react first.",
              "QQQ, IWM, XLRE, XLU", ("10Y=F", "ES=F"), 2),
        Topic("Fed", r"\bFed\b|federal reserve|\bFOMC\b|powell|warsh|rate[- ](?:hike|cut)s?",
              "A change in expected Fed policy moves the discount rate, so watch growth stocks, banks and small caps.",
              "QQQ, XLF, IWM, KRE", ("10Y=F", "ES=F"), 2),
        Topic("Tariffs", r"tariffs?|trade war",
              "Tariffs hit margins and supply chains, so watch importers, industrials and chip hardware.",
              "XRT, XLI, SMH", ("ES=F",), 1),
        Topic("Treasury yields", r"treasur(?:y|ies)|\byields?\b",
              "Higher yields put pressure on stock valuations, while lower yields ease it. Check whether growth or "
              "inflation is driving them.", "QQQ, XLF, XLRE, XLU", ("10Y=F", "ES=F"), 1),
    ],
    "stock": [
        Topic("M&A", r"\bto acquire\b|(?:agrees?|agreed|deal|bid|offers?) to buy\b|acquir\w+|merger|takeover|buyout|\bdefinitive agreement\b",
              "Merger-arb spreads are in focus, and volume can pick up in every listed company involved.", "", (), 3),
        Topic("Share sale", r"(?:share|stock|public|secondary|follow-on|equity) offering|share sale|block trade|"
                            r"convertible (?:notes?|bonds?|debt)",
              "New supply is coming. Watch the discount, block demand and hedging flow.", "", (), 3),
        Topic("IPO", r"\bIPO\b|\bgo(?:es|ing)? public\b|lock-?up",
              "IPO supply and lockups can move the stock. Compare demand and valuation with listed peers.", "", (), 2),
        Topic("Guidance", r"guidance|(?:cuts?|raises?|lowers?|lifts?|boosts?) (?:its |full-year |annual )*(?:\w+ )?"
                          r"(?:forecast|outlook)|profit warning",
              "Estimates need to reset. Watch volume, the size of the gap and the read-across to peers.", "", (), 2),
        Topic("Analyst call", r"upgrad\w+|downgrad\w+|price target",
              "Analyst calls can draw early volume. Check whether the move holds after the open and spreads to peers.",
              "", (), 1),
    ],
    "flow": [
        Topic("Index rebalance", r"rebalanc\w+|(?:join|added to|inclusion in|removed from|enter)\w* (?:the )?"
                                 r"(?:s&p|nasdaq|russell|msci|dow)\b.*|index (?:inclusion|addition|changes?)",
              "Index funds must trade whatever the news, and much of that volume lands in the closing auction.",
              "SPY, IWM and the stocks being added or removed", (), 3),
        Topic("Options expiration", r"options? expir\w+|\bopex\b|(?:triple|quad\w*) witching|dealer gamma",
              "Expiring options force hedges to change. Watch pinning near big strikes and closing volume.",
              "SPY, QQQ and heavily traded single-stock options", ("^VIX",), 3),
        Topic("Short squeeze", r"short[- ](?:squeeze|covering|sellers?|interest)",
              "Short covering can stretch a move beyond the news. Check volume, borrow cost and days to cover.",
              "IWM and heavily shorted stocks", (), 2),
        Topic("Fund flows", r"fund (?:in|out)?flows?|\bETF (?:in|out)flows?|hedge funds? (?:buy|bought|sell|sold|dump|cut|"
                            r"add|pile)\w*|(?:equity|stock) funds? (?:see|draw|attract|post|record)\w*|"
                            r"\bCTAs?\b|systematic (?:funds|selling|buying)",
              "This is positioning, not new fundamentals. Check whether the flow is crowded or likely to reverse.",
              "SPY, QQQ, IWM", ("ES=F", "^VIX"), 2),
        Topic("Buyback", r"buybacks?|share repurchase\w*|repurchase program",
              "Buybacks can add steady demand. Compare the size with average daily volume and check the timing.",
              "", (), 2),
        Topic("Big holder / block", r"block (?:trade|sale)|(?:equity |government |\d+% )stake|stake in\b|"
                                    r"(?:buys?|sells?|sold|cuts?|trims?|builds?|raises?) (?:\w+ ){0,3}stake|"
                                    r"takes? (?:a |US )?stake",
              "A large holder can shift supply and demand. Confirm the size, price and timing, and whether it's only "
              "a proposal.", "", (), 2),
    ],
    "sector": [
        Topic("AI / semis", r"\b(?:AI|chip|semiconductor|tech)\s+(?:stocks|shares|names|trade|complex|sector|rally|"
                            r"sell-?off|rout|rebound)|chipmakers|semiconductors",
              "Check breadth. If semis rise together it's a group trade, but if one mega-cap leads it's narrower.",
              "SMH, XLK, NVDA, AVGO, AMD", ("XLK",), 2),
        Topic("Biotech / healthcare", r"\bbiotechs?\b|\b(?:drug|pharma|health ?care|health insurer)\w*\s+(?:stocks|shares|"
                                      r"sector|names)|drugmakers|health insurers|obesity drugs?",
              "Check whether this is policy, trial data or deal news. Each has a different read-across to peers.",
              "XBI, XLV, LLY, VRTX, MRNA", ("XLV",), 2),
        Topic("Banks", r"bank (?:stocks|shares|earnings)|(?:big|regional|us|wall street) banks",
              "Watch the yield curve and credit spreads to see if it's a lending-margin story or a credit story.",
              "XLF, KRE, JPM, GS, BAC", ("XLF",), 1),
        Topic("Energy", r"\b(?:energy|oil|power|utility|nuclear)\s+(?:stocks|shares|companies|producers|sector)",
              "Compare the stocks with crude and power prices to see if the group is following the commodity.",
              "XLE, XOM, CVX, XLU", ("XLE", "CL=F"), 1),
        Topic("Software", r"\b(?:software|cybersecurity|cloud)\s+(?:stocks|shares|names|sector|downturn|rally|sell-?off)",
              "Check whether money is rotating between software and semis, or moving the whole tech group.",
              "IGV, MSFT, CRM, PANW", ("XLK",), 1.5),
    ],
    "wild": [
        Topic("Japan / yen", r"\byen\b|japan\w*|nikkei|\bBOJ\b|bank of japan|\bJGBs?\b",
              "A sharp yen rise can unwind carry trades and hit crowded US growth stocks. Watch USD/JPY and JGB yields.",
              "QQQ, EWJ, DXJ", ("USDJPY=X", "^N225"), 3),
        Topic("Credit", r"credit (?:spreads?|markets?|stress)|junk bonds?|high[- ]yield|private credit|leveraged loans?|"
                        r"corporate (?:bonds?|debt)|\bAI (?:debt|financing)",
              "Wider credit spreads can warn of trouble for stocks, especially banks, small caps and indebted companies.",
              "HYG, LQD, KRE, IWM", ("HYG", "LQD"), 3),
        Topic("China", r"china|chinese|beijing|hang seng|shanghai|\byuan\b",
              "China stress or support can spill into US-listed China stocks, chips, materials and luxury.",
              "FXI, KWEB, SMH, XLB", ("^HSI", "HG=F"), 2),
        Topic("Oil", r"\boil\b|crude|\bOPEC\b|brent",
              "Oil moves energy profits, airline costs and inflation expectations.", "XLE, XOM, CVX, JETS",
              ("CL=F",), 1.5),
        Topic("Europe", r"europe\w*|\bECB\b|stoxx|\bDAX\b|\bgilts?\b|bank of england",
              "Europe can set the early tone. Check whether banks, autos or yields are carrying the move into the US.",
              "VGK, XLF, XLI", ("^STOXX50E",), 1.5),
        Topic("Metals", r"\bgold\b|copper|silver",
              "Copper gives a read on growth, and gold on real yields and safe-haven demand. Check that miners confirm it.",
              "GDX, FCX, XLB", ("GC=F", "HG=F"), 1),
    ],
}
_RX = {t: re.compile(t.pattern, re.I) for ts in TOPICS.values() for t in ts}

# Companies recognised by name. Other deal companies are looked up on Yahoo (see deal_names).
NAMES = {"Nvidia": "NVDA", "Tesla": "TSLA", "Apple": "AAPL", "Microsoft": "MSFT", "Amazon": "AMZN", "Alphabet": "GOOGL",
         "Google": "GOOGL", "Meta": "META", "Broadcom": "AVGO", "AMD": "AMD", "Intel": "INTC", "Micron": "MU",
         "Marvell": "MRVL", "Oracle": "ORCL", "Salesforce": "CRM", "Palantir": "PLTR", "Netflix": "NFLX",
         "Palo Alto Networks": "PANW", "CrowdStrike": "CRWD", "CoreWeave": "CRWV", "JPMorgan": "JPM",
         "Goldman Sachs": "GS", "Morgan Stanley": "MS", "Bank of America": "BAC", "Citigroup": "C",
         "Wells Fargo": "WFC", "Eli Lilly": "LLY", "Pfizer": "PFE", "Merck": "MRK", "Moderna": "MRNA",
         "Vertex": "VRTX", "Biogen": "BIIB", "Amgen": "AMGN", "UnitedHealth": "UNH", "Thermo Fisher": "TMO",
         "Boston Scientific": "BSX", "Exxon": "XOM", "Chevron": "CVX", "Boeing": "BA", "Ford": "F",
         "General Motors": "GM", "Walmart": "WMT", "Costco": "COST", "Nike": "NKE", "Disney": "DIS"}
_BROKERS = re.compile(r"(?:Morgan Stanley|Goldman(?: Sachs)?|JPMorgan|Citi\w*|Wells Fargo|Bank of America|BofA)", re.I)
_CAP = r"[A-Z][\w&'’.-]*(?:\s+(?:[A-Z][\w&'’.-]*|&|\d+))*"


@dataclass
class Pick:
    slot: str
    topic: str = ""
    title: str = ""
    why: str = ""
    watch: str = ""
    publisher: str = ""
    link: str | None = None
    time: pd.Timestamp | None = None
    data: tuple = ()
    sources: int = 1                                    # publishers carrying a similar headline
    also: list[dict] = field(default_factory=list)      # similar headlines from other publishers
    scheduled: bool = False                             # from the calendar, not a news story

    @property
    def empty(self) -> bool:
        return not self.title


# ------------------------------------------------------------------------------------------ helpers
_STOP = set("the a an of to in on for as and at by from with after amid over is are its us says say said report reports "
            "stock stocks shares share market markets".split())


def _words(title: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in _STOP and len(w) > 1}


def similar(a: str, b: str) -> bool:
    x, y = _words(a), _words(b)
    return len(x & y) >= 3 and len(x & y) / max(min(len(x), len(y)), 1) >= 0.45


def deal_names(title: str) -> list[str]:
    """Companies in a deal headline: 'Targa Resources to Acquire Kinetik Holdings for $13B' -> both names."""
    m = re.search(rf"({_CAP}?)\s+(?:(?:agrees|agreed|plans|nears deal)\s+)?(?:to\s+)?(?:[Aa]cquires?|[Bb]uys?|[Bb]uy)\s+"
                  rf"({_CAP})", title)
    if m:
        return [m.group(1).strip(), re.sub(r"[’']s$", "", m.group(2)).strip()]
    m = re.match(rf"({_CAP}?)\s+(?:[Aa]nnounces|[Pp]rices|[Ll]aunches|[Cc]uts|[Rr]aises|[Ll]owers|[Ll]ifts|[Ff]iles)\b", title)
    return [m.group(1).strip()] if m else []


def tickers(title: str, lookup: dict[str, str], skip_brokers: bool = False) -> list[str]:
    text = _BROKERS.sub(" ", title) if skip_brokers else title
    out = [s for n, s in NAMES.items() if re.search(rf"\b{re.escape(n)}\b", text)]
    out += re.findall(r"\((?:NYSE|NASDAQ|Nasdaq)\s*:\s*([A-Z]{1,5})\)", text)
    out += [lookup[n] for n in deal_names(text) if lookup.get(n)]
    return list(dict.fromkeys(out))


def usable(story: dict, now: pd.Timestamp) -> bool:
    """Source, age and the skip list (politics and crypto only count with an equity angle)."""
    title, t = story.get("title") or "", cat._utc(story.get("time"))
    if t is None or not pd.Timedelta(minutes=-10) <= now - t <= pd.Timedelta(hours=MAX_AGE_HOURS):
        return False
    if not TRUSTED.search(story.get("publisher") or "") or _SKIP.search(title) or _PAST.search(title):
        return False
    return not ((_POLITICS.search(title) or _CRYPTO.search(title)) and not _EQUITY.search(title))


def _match(slot: str, title: str) -> Topic | None:
    if slot == "macro" and (_FOREIGN.search(title) or re.match(r"\s*(gold|oil|copper|silver|bitcoin|dollar)\b", title, re.I)):
        return None
    return next((t for t in TOPICS[slot] if _RX[t].search(title)), None)


def grade(slot: str, story: dict, now: pd.Timestamp, movers: list[dict], lookup: dict[str, str],
          moves: dict[str, float]) -> tuple[float, Topic, str] | None:
    """(score, topic, names to watch), or None if the story fails one of the three checks."""
    if not usable(story, now):
        return None
    title = story["title"]
    topic = _match(slot, title)                                         # check 1 and 3: tradable topic with a takeaway
    if topic is None or (slot == "wild" and not _MARKET.search(title)) or (slot == "sector" and _FOREIGN.search(title)):
        return None
    if slot in ("stock", "flow") and _WIRE.search(story.get("publisher") or "") and not _BILLION.search(title):
        return None                                                     # press releases must be large to matter here
    found = tickers(title, lookup, skip_brokers=topic.name == "Analyst call")
    if slot == "stock":
        if any(m["symbol"] in found or cat.mentions(title, m["symbol"], m.get("long_name") or m.get("name") or "")
               for m in movers):
            return None                                                 # already covered in the movers card
    if slot == "stock" and _FOREIGN.search(title) and not found:
        return None
    watch = ", ".join(dict.fromkeys(found + (topic.watch.split(", ") if topic.watch else [])))
    if not watch:                                                       # check 2: nobody identifiable to trade
        return None
    age = (now - cat._utc(story["time"])).total_seconds() / 3600
    score = topic.weight + 2 * bool(_TOP.search(story.get("publisher") or "")) + 2 * (1 - age / MAX_AGE_HOURS)
    score += 1.5 * (slot == "macro" and bool(_EQUITY.search(title))) + (slot == "flow" and bool(found))
    if slot == "stock" and _BILLION.search(title):
        score += 2
    if slot == "sector":
        score += min(max((abs(moves[k]) for k in topic.data if k in moves), default=0), 3)
    return score, topic, watch


def third_friday(year: int, month: int) -> pd.Timestamp:
    first = pd.Timestamp(year, month, 1)
    return first + pd.Timedelta(days=(4 - first.weekday()) % 7 + 14)


def _scheduled(slot: str, now: pd.Timestamp, macro: list[tuple[str, str, str]]) -> Pick | None:
    """If no story passes, a scheduled event today can still fill the macro or flow slot."""
    today = now.tz_convert(cat.ET).tz_localize(None).normalize()
    if slot == "macro":
        ev = next((e for e in macro if pd.Timestamp(e[0]) == today), None)
        if ev:
            topic = _match("macro", ev[2]) or next(t for t in TOPICS["macro"] if t.name == "Fed")
            return Pick(slot, topic.name, f"Scheduled today: {ev[2]}, {ev[1]} ET", topic.why, topic.watch,
                        "Macro calendar", data=topic.data, scheduled=True)
    if slot == "flow" and today == third_friday(today.year, today.month):
        topic = next(t for t in TOPICS["flow"] if t.name == "Options expiration")
        big = " (quarterly, so stock and index futures expire too)" if today.month % 3 == 0 else ""
        return Pick(slot, topic.name, f"Scheduled today: monthly options expiration{big}", topic.why, topic.watch,
                    "Options calendar", data=topic.data, scheduled=True)
    return None


def pick(pool: list[dict], now: pd.Timestamp, movers: list[dict] = (), lookup: dict[str, str] | None = None,
         moves: dict[str, float] | None = None, macro: list[tuple[str, str, str]] = ()) -> list[Pick]:
    """One Pick per slot, in order. Every story competes for every slot, but is used only once."""
    fresh, seen = [], set()
    for s in pool:
        key = (re.sub(r"\W+", "", (s.get("title") or "").lower()), s.get("publisher"))
        if key not in seen and usable(s, now):
            seen.add(key)
            fresh.append(s)
    out: list[Pick] = []
    for slot in SLOTS:
        best = None
        for s in fresh:
            if any(similar(s["title"], p.title) for p in out if p.title):
                continue
            g = grade(slot, s, now, list(movers), lookup or {}, moves or {})
            if g is None:
                continue
            also = [x for x in fresh if x is not s and x.get("publisher") != s.get("publisher")
                    and similar(x["title"], s["title"])]
            n = 1 + len({x.get("publisher") for x in also})
            total = g[0] + min(n - 1, 4)                                # carried by more publishers = bigger story
            if best is None or total > best[0]:
                best = (total, s, g[1], g[2], also, n)
        if best:
            _, s, topic, watch, also, n = best
            why = topic.why
            if topic.name == "M&A" and re.search(r"talks|report|potential|consider\w*|weigh\w*|explor\w*|nears?|"
                                                 r"clos(?:e|er|ing) (?:in|to)|could|may\b", s["title"], re.I):
                why = "Not a confirmed deal yet. Watch for a company statement and sharp moves on each update."
            out.append(Pick(slot, topic.name, s["title"], why, watch, s.get("publisher") or "", s.get("link"),
                            cat._utc(s["time"]), topic.data, n, also[:3]))
        else:
            out.append(_scheduled(slot, now, list(macro)) or Pick(slot))
    return out
