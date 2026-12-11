"""Deterministic natural-language parser: question -> Slots -> Plan (tool call).

The parser is deliberately rule-based so the app gives correct, repeatable
answers with no LLM. When an LLM is configured it is consulted only for
questions this parser cannot map with confidence.
"""

from __future__ import annotations

import calendar
import re
import unicodedata
from dataclasses import asdict, dataclass, field, replace
from datetime import date, timedelta
from functools import lru_cache
from typing import Any

from backend.engine import vocab
from backend.tools.common import VALID_STATES
from backend.tools.metrics import METRICS

# ----------------------------------------------------------------- data model


@dataclass
class Slots:
    intent: str = "metric"  # metric | retention | payments | distribution | relationship | explain | metadata
    metric: str | None = None
    metric2: str | None = None
    dimension: str | None = (
        None  # none|day|week|month|quarter|year|weekday|hour|customer_state|seller_state|category|seller|payment_type|installments|score
    )
    state: str | None = None
    states: list[str] = field(default_factory=list)  # several customer states, e.g. a region
    region_label: str | None = None
    seller_state: str | None = None
    categories: list[str] = field(default_factory=list)
    category_label: str | None = None
    from_date: str | None = None
    to_date: str | None = None
    period_label: str | None = None
    limit: int | None = None
    polarity: str | None = None  # good | bad | high | low
    rel_x: str | None = None
    rel_y: str | None = None
    level: str | None = None
    window_days: int | None = None
    min_orders: int | None = None
    periods: list[list[str]] = field(default_factory=list)  # [[from, to, label], [from, to, label]] for comparisons
    exclude_categories: list[str] = field(default_factory=list)
    min_value: float | None = None
    max_value: float | None = None
    chart: str | None = None  # requested chart type: bar | line | pie
    focus: str | None = None  # entity whose share was asked for ("share of revenue from SP")
    growth: bool = False  # show period-over-period change in a time series
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Plan:
    tool: str
    args: dict[str, Any]
    kind: str  # kpi | timeseries | ranking | distribution | share | relationship | comparison | metadata
    title: str
    slots: Slots
    notes: list[str] = field(default_factory=list)
    source: str = "parser"
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class Parsed:
    kind: str  # plan | greeting | thanks | help | out_of_scope | unknown
    plan: Plan | None = None
    message: str | None = None
    is_follow_up: bool = False
    slots: Slots | None = None


# ----------------------------------------------------------------- helpers


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = t.lower().replace("&", " and ").replace("'s", "s").replace("’s", "s")
    t = re.sub(r"[^a-z0-9%\-\s/.]", " ", t)
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)  # keep decimal points ("4.5"), drop other dots
    t = re.sub(r"(?<=[a-z0-9])-(?=[a-z])", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    # Years written as words: "twenty seventeen", "two thousand and eighteen".
    for word, n in (("sixteen", 6), ("seventeen", 7), ("eighteen", 8), ("nineteen", 9)):
        t = re.sub(rf"\b(?:twenty|two thousand(?: and)?) {word}\b", f"201{n}", t)
    return t


def states_phrase(s: Slots) -> str:
    """'in SP', 'in the Northeast region', 'outside SP, RJ' for several customer states."""
    if s.region_label:
        return s.region_label if s.region_label.startswith("outside") else f"in the {s.region_label}"
    return f"in {', '.join(s.states)}"


def _has(t: str, pattern: str) -> bool:
    return re.search(pattern, t) is not None


@lru_cache(maxsize=1)
def dataset_bounds() -> tuple[date, date]:
    try:
        from backend.tools.common import run

        rows, _ = run("SELECT value FROM dataset_info WHERE key IN ('first_order_date','last_order_date') ORDER BY key", [])
        first, last = rows[0]["value"], rows[1]["value"]
        return date.fromisoformat(first), date.fromisoformat(last)
    except Exception:
        return date(2016, 9, 15), date(2018, 8, 29)


@lru_cache(maxsize=1)
def known_categories() -> tuple[str, ...]:
    try:
        from backend.tools.analytics import list_categories

        return tuple(list_categories())
    except Exception:
        return ()


def _month_end(y: int, m: int) -> str:
    return f"{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}"


def fmt_month(y: int, m: int) -> str:
    return f"{calendar.month_name[m]} {y}"


def pretty_period(p: str) -> str:
    """2017-11 -> Nov 2017, 2017-Q4 -> Q4 2017, other values unchanged."""
    m = re.fullmatch(r"(\d{4})-(\d{2})", str(p))
    if m:
        return f"{calendar.month_abbr[int(m.group(2))]} {m.group(1)}"
    m = re.fullmatch(r"(\d{4})-Q([1-4])", str(p))
    if m:
        return f"Q{m.group(2)} {m.group(1)}"
    return str(p)


# ----------------------------------------------------------------- slot extraction


MONTH_RE = "|".join(sorted(vocab.MONTHS, key=len, reverse=True))


def _period_at(s: str) -> list[str] | None:
    """The period expression at the very start of ``s`` (month, quarter, half or year), if any."""
    m = re.match(rf"(?:the\s+)?(?:end of\s+)?({MONTH_RE})\s+(?:of\s+)?(20\d{{2}})\b", s)
    if m:
        mo, y = vocab.MONTHS[m.group(1)], int(m.group(2))
        return [f"{y}-{mo:02d}-01", _month_end(y, mo), fmt_month(y, mo)]
    m = re.match(r"(?:the\s+)?(?:end of\s+)?q([1-4])\s*(?:of\s+)?(20\d{2})\b", s)
    if m:
        q, y = int(m.group(1)), int(m.group(2))
        mo = 3 * (q - 1) + 1
        return [f"{y}-{mo:02d}-01", _month_end(y, mo + 2), f"Q{q} {y}"]
    m = re.match(r"(?:the\s+)?(?:end of\s+)?(20[12]\d)\b", s)
    if m:
        y = int(m.group(1))
        return [f"{y}-01-01", f"{y}-12-31", str(y)]
    return None


def _shift(d: str, days: int) -> str:
    return (date.fromisoformat(d) + timedelta(days=days)).isoformat()


def extract_dates(t: str) -> tuple[str | None, str | None, str | None, list[str]]:
    """Return (from_date, to_date, label, notes). Either bound may be None for open ranges."""
    notes: list[str] = []
    # Single days: "november 24 2017", "24th of november 2017"
    m = re.search(rf"\b({MONTH_RE})\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d{{2}})\b", t) or re.search(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({MONTH_RE}),?\s+(20\d{{2}})\b", t
    )
    if m:
        a, b, y = m.groups()
        mon, day = (a, b) if not a.isdigit() else (b, a)
        try:
            d = date(int(y), vocab.MONTHS[mon], int(day)).isoformat()
        except ValueError:
            notes.append(f"'{m.group(0)}' is not a valid calendar date, so no date filter was applied.")
            return None, None, None, notes
        return d, d, f"{date.fromisoformat(d):%d %b %Y}", notes
    m = re.search(r"\bblack friday(?:\s+(?:of\s+|in\s+)?(20\d{2}))?\b", t)
    if m:
        y = int(m.group(1) or 2017)
        nov = date(y, 11, 1)
        thursday = nov + timedelta(days=(3 - nov.weekday()) % 7 + 21)
        d = (thursday + timedelta(days=1)).isoformat()
        notes.append(f"Black Friday {y} is {date.fromisoformat(d):%d %b %Y} (the day after the fourth Thursday of November).")
        return d, d, f"Black Friday {y}", notes
    # "january through march 2017"
    m = re.search(rf"\b({MONTH_RE})\s+(?:through|to|until|till|-|and)\s+({MONTH_RE})\s+(20\d{{2}})\b", t)
    if m:
        m1, m2, y = vocab.MONTHS[m.group(1)], vocab.MONTHS[m.group(2)], int(m.group(3))
        if m1 <= m2:
            return f"{y}-{m1:02d}-01", _month_end(y, m2), f"{calendar.month_abbr[m1]}–{calendar.month_abbr[m2]} {y}", notes
    # Open ranges: "since june 2018", "after march 2018", "before 2017", "up to feb 2017"
    m = re.search(
        r"\b(since|after|starting(?: in| from)?|beginning(?: in)?|from|before|prior to|until|till|up to|up until|through|by)\s+", t
    )
    if m:
        p = _period_at(t[m.end() :])
        word = m.group(1)
        follows_range = re.search(r"\b(to|through|until|till|and)\b", t[m.end() :])
        if p and not (word == "from" and follows_range):
            if word in {"since", "from"} or word.startswith(("starting", "beginning")):
                return p[0], None, f"since {p[2]}", notes
            if word == "after":
                return _shift(p[1], 1), None, f"after {p[2]}", notes
            if word in {"before", "prior to"}:
                return None, _shift(p[0], -1), f"before {p[2]}", notes
            return None, p[1], f"up to {p[2]}", notes
    return _extract_period(t)


def _extract_period(t: str) -> tuple[str | None, str | None, str | None, list[str]]:
    first, last = dataset_bounds()
    notes: list[str] = []

    iso = re.findall(r"\b(20\d{2})-(\d{2})-(\d{2})\b", t)
    if len(iso) >= 2:
        a, b = ("-".join(iso[0]), "-".join(iso[1]))
        return a, b, f"{a} to {b}", notes
    if len(iso) == 1:
        a = "-".join(iso[0])
        return a, a, a, notes

    month_re = "|".join(sorted(vocab.MONTHS, key=len, reverse=True))
    # "november 2017", "nov 2017", "2017-11", "11/2017"
    m = re.search(rf"\b({month_re})\s+(?:of\s+)?(20\d{{2}})\b", t)
    if m:
        mo, y = vocab.MONTHS[m.group(1)], int(m.group(2))
        m2 = re.search(rf"\b(?:to|through|until|and|-)\s+({month_re})\s+(20\d{{2}})\b", t[m.end() :])
        if m2:
            mo2, y2 = vocab.MONTHS[m2.group(1)], int(m2.group(2))
            return f"{y}-{mo:02d}-01", _month_end(y2, mo2), f"{fmt_month(y, mo)} to {fmt_month(y2, mo2)}", notes
        return f"{y}-{mo:02d}-01", _month_end(y, mo), fmt_month(y, mo), notes
    m = re.search(r"\b(20\d{2})[-/](0[1-9]|1[0-2])\b", t) or re.search(r"\b(0?[1-9]|1[0-2])/(20\d{2})\b", t)
    if m:
        a, b = m.groups()
        y, mo = (int(a), int(b)) if len(a) == 4 else (int(b), int(a))
        return f"{y}-{mo:02d}-01", _month_end(y, mo), fmt_month(y, mo), notes

    # quarters: "q4 2017", "2017 q4", "fourth quarter of 2017"
    ords = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "last": 4}
    m = (
        re.search(r"\bq([1-4])\s*(?:of\s+)?(20\d{2})\b", t)
        or re.search(r"\b(20\d{2})\s*q([1-4])\b", t)
        or re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th) quarter (?:of )?(20\d{2})\b", t)
    )
    if m:
        g1, g2 = m.groups()
        if g1.isdigit() and len(g1) == 4:
            y, q = int(g1), int(g2)
        else:
            q, y = (int(g1) if g1.isdigit() else ords[g1]), int(g2)
        mo = 3 * (q - 1) + 1
        return f"{y}-{mo:02d}-01", _month_end(y, mo + 2), f"Q{q} {y}", notes

    m = re.search(r"\b(first|second) half (?:of )?(20\d{2})\b|\bh([12])\s*(20\d{2})\b", t)
    if m:
        half = 1 if (m.group(1) == "first" or m.group(3) == "1") else 2
        y = int(m.group(2) or m.group(4))
        return (f"{y}-01-01", f"{y}-06-30", f"H1 {y}", notes) if half == 1 else (f"{y}-07-01", f"{y}-12-31", f"H2 {y}", notes)

    # any 20xx year counts (so "2030" says the data does not cover it), but not "top 2000"-style counts
    years = [int(y) for y in re.findall(r"(?<!top )(?<!first )(?<!last )\b(20\d\d)\b", t)]
    if len(years) >= 2 and _has(t, r"\b(from|between)\b.*\b(to|and|through|until)\b"):
        a, b = min(years), max(years)
        return f"{a}-01-01", f"{b}-12-31", f"{a} to {b}", notes
    if years:
        y = years[0]
        if y > last.year or y < first.year:
            notes.append(f"The dataset covers {first:%b %Y} to {last:%b %Y}; {y} has no orders.")
        elif y == last.year:
            notes.append(f"{y} data runs only to {last:%d %b %Y}.")
        return f"{y}-01-01", f"{y}-12-31", str(y), notes

    m = re.search(r"\b(?:last|past|previous|final) (\d+|" + "|".join(vocab.NUMBER_WORDS) + r") months?\b", t)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else vocab.NUMBER_WORDS[m.group(1)]
        end_y, end_m = last.year, last.month
        y, mo = end_y, end_m - n + 1
        while mo <= 0:
            mo += 12
            y -= 1
        notes.append(f"'Last {n} months' is relative to the end of the data ({last:%b %Y}).")
        return f"{y}-{mo:02d}-01", last.isoformat(), f"last {n} months of data", notes
    m = re.search(r"\b(last|previous|past|this|current|latest|most recent) (month|quarter)\b", t)
    if m:
        which, grain = m.groups()
        prior = which in {"last", "previous", "past"}
        if grain == "month":
            y, mo = last.year, last.month
            if prior and last.day < 28:
                y, mo = (y, mo - 1) if mo > 1 else (y - 1, 12)
            notes.append(f"'{m.group(0).capitalize()}' is read as {fmt_month(y, mo)}, the latest month in the data.")
            if (y, mo) == (last.year, last.month) and last.day < calendar.monthrange(y, mo)[1]:
                notes.append(f"The data ends on {last:%d %b %Y}.")
            return f"{y}-{mo:02d}-01", _month_end(y, mo), fmt_month(y, mo), notes
        q, y = (last.month + 2) // 3, last.year
        complete = last.month % 3 == 0 and last.day >= 28
        if prior and not complete:
            q, y = (q - 1, y) if q > 1 else (4, y - 1)
        mo = 3 * (q - 1) + 1
        if prior:
            notes.append(f"'{m.group(0).capitalize()}' is read as Q{q} {y}, the latest full quarter in the data.")
        else:
            notes.append(f"Q{q} {y} is the latest quarter in the data and runs only to {last:%d %b %Y}.")
        return f"{y}-{mo:02d}-01", _month_end(y, mo + 2), f"Q{q} {y}", notes
    if _has(t, r"\b(last|previous) year\b"):
        y = last.year - 1
        notes.append(f"'Last year' is read as {y}, the last full year in the data.")
        return f"{y}-01-01", f"{y}-12-31", str(y), notes
    if _has(t, r"\b(this|latest|current|most recent) year\b"):
        y = last.year
        notes.append(f"{y} data runs only to {last:%d %b %Y}.")
        return f"{y}-01-01", f"{y}-12-31", str(y), notes

    month_only = re.search(rf"\b(?:in|during|for)\s+({month_re})\b", t)
    if month_only and month_only.group(1) not in {"may", "mar"}:
        notes.append("A month without a year is ambiguous, so all years are included.")
    return None, None, None, notes


def extract_periods(t: str) -> list[list[str]]:
    """Every explicit period mentioned (month, quarter, half or year), in text order."""
    month_re = "|".join(sorted(vocab.MONTHS, key=len, reverse=True))
    found: list[tuple[int, int, list[str]]] = []

    def free(a: int, b: int) -> bool:
        return not any(s < b and a < e for s, e, _ in found)

    for m in re.finditer(rf"\b({month_re})\s+(?:of\s+)?(20\d{{2}})\b", t):
        mo, y = vocab.MONTHS[m.group(1)], int(m.group(2))
        found.append((m.start(), m.end(), [f"{y}-{mo:02d}-01", _month_end(y, mo), fmt_month(y, mo)]))
    for m in re.finditer(r"\bq([1-4])\s*(?:of\s+)?(20\d{2})\b|\b(20\d{2})\s*q([1-4])\b", t):
        if free(m.start(), m.end()):
            q, y = (int(m.group(1)), int(m.group(2))) if m.group(1) else (int(m.group(4)), int(m.group(3)))
            mo = 3 * (q - 1) + 1
            found.append((m.start(), m.end(), [f"{y}-{mo:02d}-01", _month_end(y, mo + 2), f"Q{q} {y}"]))
    for m in re.finditer(r"\bh([12])\s*(20\d{2})\b|\b(first|second) half (?:of )?(20\d{2})\b", t):
        if free(m.start(), m.end()):
            half = 1 if (m.group(1) == "1" or m.group(3) == "first") else 2
            y = int(m.group(2) or m.group(4))
            span = (f"{y}-01-01", f"{y}-06-30") if half == 1 else (f"{y}-07-01", f"{y}-12-31")
            found.append((m.start(), m.end(), [*span, f"H{half} {y}"]))
    for m in re.finditer(r"\b(20[12]\d)\b", t):
        if free(m.start(), m.end()):
            y = int(m.group(1))
            found.append((m.start(), m.end(), [f"{y}-01-01", f"{y}-12-31", str(y)]))
    found.sort()
    out: list[list[str]] = []
    for _, _, p in found:
        if p not in out:
            out.append(p)
    return out


def align_periods(a: list[str], b: list[str]) -> tuple[list[str], list[str], str | None]:
    """Trim two same-length calendar periods to the months the data covers in both."""
    _, last = dataset_bounds()
    end = last.isoformat()
    later, earlier = (a, b) if a[1] > b[1] else (b, a)
    if later[1] <= end or later[0] > end:
        return a, b, None
    ly, lm = int(later[1][:4]), int(later[1][5:7])
    cut = (ly - last.year) * 12 + (lm - last.month)
    ey, em = int(earlier[1][:4]), int(earlier[1][5:7]) - cut
    while em <= 0:
        em += 12
        ey -= 1
    new_later = [later[0], _month_end(last.year, last.month), _span_label(later[0], last.year, last.month)]
    new_earlier = [earlier[0], _month_end(ey, em), _span_label(earlier[0], ey, em)]
    note = f"The data ends on {last:%d %b %Y}, so both periods are cut to the same months ({new_earlier[2]} vs {new_later[2]})."
    return (new_later, new_earlier, note) if later is a else (new_earlier, new_later, note)


def _span_label(start: str, y: int, m: int) -> str:
    sy, sm = int(start[:4]), int(start[5:7])
    if (sy, sm) == (y, m):
        return fmt_month(y, m)
    if sy == y:
        return f"{calendar.month_abbr[sm]}–{calendar.month_abbr[m]} {y}"
    return f"{calendar.month_abbr[sm]} {sy}–{calendar.month_abbr[m]} {y}"


def extract_region(t: str) -> tuple[str | None, list[str]]:
    aliases = "|".join(sorted(vocab.REGION_ALIASES, key=len, reverse=True))
    m = re.search(rf"\b(?:in|from|for|across|of|the|to)\s+(?:the\s+)?({aliases})(?:\s+(?:region|brazil))?\b|\b({aliases})\s+region\b", t)
    if not m:
        return None, []
    key = vocab.REGION_ALIASES[m.group(1) or m.group(2)]
    label, codes = vocab.REGIONS[key]
    return label, list(codes)


MIN_ORDERS_PHRASE = (
    r"\b(?:with |having )?(?:at least|min(?:imum)?(?: of)?|no fewer than|more than|over)\s+\d{1,5}\s+(?:delivered\s+)?orders?\b"
    r"|\b(?:with |having )?\d{1,5}\s*(?:\+|or more)\s+(?:delivered\s+)?orders?\b"
)


def extract_min_orders(t: str) -> int | None:
    m = re.search(r"\b(?:at least|min(?:imum)?(?: of)?|no fewer than)\s+(\d{1,5})\s+(?:delivered\s+)?orders?\b", t) or re.search(
        r"\b(\d{1,5})\s*(?:\+|or more)\s+(?:delivered\s+)?orders?\b", t
    )
    if m:
        return max(1, int(m.group(1)))
    m = re.search(r"\b(?:more than|over)\s+(\d{1,5})\s+(?:delivered\s+)?orders?\b", t)
    return int(m.group(1)) + 1 if m else None


def extract_states(text: str, t: str) -> list[str]:
    found: list[tuple[int, str]] = []
    for name in sorted(vocab.STATE_NAMES, key=len, reverse=True):
        for m in re.finditer(rf"\b{name}\b", t):
            if name in vocab.AMBIGUOUS_STATE_NAMES and not re.search(rf"\b(in|from|to|state of|state)\s+{name}\b", t):
                continue
            found.append((m.start(), vocab.STATE_NAMES[name]))
            t = t[: m.start()] + "#" * len(name) + t[m.end() :]
    for m in re.finditer(r"\b([A-Z]{2})\b", text):
        if m.group(1) in VALID_STATES:
            found.append((m.start(), m.group(1)))
    lists = r"\b(?:in|from|to|for|state|states|than|excluding|except|outside)\s+([a-z]{2}\b(?:\s*(?:and|or)?\s*[a-z]{2}\b)*)"
    for m in re.finditer(lists, t):
        codes = [c for c in re.finditer(r"\b[a-z]{2,3}\b", m.group(1)) if c.group(0) not in {"and", "or"}]
        for i, c in enumerate(codes):
            code = c.group(0).upper()
            if code not in VALID_STATES:
                break
            if code in {"TO", "AS", "IN", "OR", "GO", "SE", "ES", "PA"} and i > 0:
                break  # ordinary words after the first code end the list
            if i == 0 and code in {"TO", "AS", "IN", "OR"}:
                break
            found.append((m.start(1) + c.start(), code))
    out: list[str] = []
    for _, code in sorted(found):
        if code not in out:
            out.append(code)
    return out


EXCLUDE_RE = r"\b(?:excluding|exclude|except(?: for)?|outside(?: of)?|other than|not in|apart from|besides|ignoring)\s+(?:the\s+)?(?:state of\s+|states?\s+|categor(?:y|ies)\s+)?"


def split_exclusions(raw: str) -> tuple[str, str]:
    """Split a question into (kept text, excluded text): 'revenue excluding SP by month' -> ('revenue by month', 'SP')."""
    m = re.search(EXCLUDE_RE, raw, flags=re.IGNORECASE)
    if not m:
        return raw, ""
    rest = raw[m.end() :]
    stop = re.search(
        r"\s(?:by|per|during|for|in (?=\d)|in 20|since|after|before|sorted|ranked|with|where|this|last)\b|[?.;]", rest, flags=re.IGNORECASE
    )
    cut = stop.start() if stop else len(rest)
    if re.match(r"\s*(all |any )?(the )?(\w+ )?filters?\b|\s*(dates?|time)\b", rest[:cut], flags=re.IGNORECASE):
        return raw, ""
    return raw[: m.start()] + " " + rest[cut:], rest[:cut]


def state_roles(t: str, states: list[str]) -> dict[str, str]:
    """Which states are seller locations and which are customer locations, from nearby words."""
    roles: dict[str, str] = {}
    names = {v: k for k, v in vocab.STATE_NAMES.items()}
    for code in states:
        for token in (code.lower(), names.get(code, "#")):
            for m in re.finditer(rf"\b{re.escape(token)}\b", t):
                before = t[max(0, m.start() - 40) : m.start()]
                seller = re.search(
                    r"(sellers?|merchants?|vendors?|stores?|shipped from|ships from|sold from|based)\W+(\w+\W+){0,3}$", before
                )
                customer = re.search(
                    r"(customers?|buyers?|shoppers?|clients?|delivered to|shipped to|deliveries to|orders to)\W+(\w+\W+){0,3}$", before
                )
                if seller and (not customer or seller.end() > customer.end()):
                    roles[code] = "seller"
                elif customer:
                    roles[code] = "customer"
    return roles


def extract_thresholds(t: str) -> tuple[float | None, float | None, str | None]:
    """'average review above 4.5', 'revenue over 500k', 'fewer than 1000 orders' -> (min, max, unit word after the number)."""
    num = r"(\d+(?:[.,]\d+)?)\s*(k|m|thousand|million)?"
    lo = re.search(rf"\b(?:above|over|greater than|more than|higher than|at least|exceeding|>=?)\s*(?:r\s*)?{num}\s*(\w+)?", t)
    hi = re.search(rf"\b(?:below|under|less than|fewer than|lower than|at most|<=?)\s*(?:r\s*)?{num}\s*(\w+)?", t)

    def val(m: re.Match[str] | None) -> float | None:
        if not m:
            return None
        v = float(m.group(1).replace(",", ""))
        if not m.group(2) and 2000 <= v <= 2100 and v == int(v):
            return None  # a year, not a threshold
        mult = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6}.get(m.group(2) or "", 1)
        return v * mult

    word = (lo or hi).group(3) if (lo or hi) else None
    return val(lo), val(hi), word


def extract_categories(t: str) -> tuple[list[str], str | None, list[str]]:
    """Return (categories, label, notes). Exact multi-word names win over friendly groups."""
    cats: list[str] = []
    labels: list[str] = []
    notes: list[str] = []
    known = known_categories()

    def take_exact(multi_word: bool) -> None:
        nonlocal t
        for name in sorted(known, key=len, reverse=True):
            phrase = name.replace("_", " ")
            if (" " in phrase) != multi_word or (len(phrase) < 4 and phrase != "art"):
                continue
            if not multi_word and phrase in vocab.CATEGORY_GROUPS:
                continue  # e.g. "electronics" means the friendly group
            pat = rf"\b{re.escape(phrase)}s?\b|\b{re.escape(name)}\b"
            if re.search(pat, t):
                cats.append(name)
                labels.append(phrase)
                t = re.sub(pat, " ", t)

    take_exact(True)
    for word, group in sorted(vocab.CATEGORY_GROUPS.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(word)}\b", t):
            members = [c for c in group if not known or c in known]
            cats.extend(members)
            labels.append(word)
            t = re.sub(rf"\b{re.escape(word)}\b", " ", t)
            if len(members) > 1:
                notes.append(f"'{word.capitalize()}' covers {len(members)} categories: {', '.join(members)}.")
    take_exact(False)
    cats = list(dict.fromkeys(cats))
    return cats, (", ".join(dict.fromkeys(labels)) if cats else None), notes


def extract_limit(t: str) -> int | None:
    words = "|".join(vocab.NUMBER_WORDS)
    m = re.search(
        rf"\b(?:top|bottom|first|last|best|worst|leading|biggest|largest|smallest|highest|lowest|slowest|fastest|cheapest|"
        rf"most|least|busiest)\s+(\d{{1,3}}|{words})\b(?!\s*(?:days?|months?|years?|%|stars?))",
        t,
    )
    if not m:
        m = re.search(rf"\b(\d{{1,3}}|{words})\s+(?:best|worst|top|biggest|largest|highest|lowest|leading|fastest|slowest|most|least)\b", t)
    if not m:
        m = re.search(rf"\b(?:which|what|the)\s+(\d{{1,2}}|{words})\s+(?:states?|categories|sellers|regions|months|products)\b", t)
    if not m:
        m = re.search(r"\blimit (?:to )?(\d{1,3})\b", t)
    if not m:
        return None
    v = m.group(1)
    n = int(v) if v.isdigit() else vocab.NUMBER_WORDS[v]
    if 1900 < n:
        return None
    return max(1, min(100, n))


def extract_polarity(t: str) -> str | None:
    # Explicit direction words ("top 10 lowest rated") beat generic ones ("top", "best").
    if _has(t, r"\b(lowest|least|fewest|smallest|cheapest|minimum|fastest|quickest|shortest)\b"):
        return "low"
    if _has(t, r"\b(highest|most|largest|biggest|maximum|greatest|slowest|longest|priciest)\b"):
        return "high"
    if _has(t, r"\b(worst|poorest|weakest|underperform\w*|lagging|problem\w*|struggl\w*|flop\w*|bad)\b"):
        return "bad"
    if _has(t, r"\bbottom\b"):
        return "low"
    if _has(t, r"\b(best|top|leading|strongest|outperform\w*)\b"):
        return "good"
    if _has(t, r"\bmore\b"):
        return "high"
    return None


def extract_dimension(t: str) -> str | None:
    if _has(t, r"\b(day of (the )?week|weekday|which day|days of the week|weekend)\b"):
        return "weekday"
    if _has(t, r"\b(hour|time of day|hourly)\b"):
        return "hour"
    m = re.search(r"\b(which|what|best|worst|busiest|peak|biggest|strongest|weakest|quietest|top) (single )?(month|quarter|year|week)\b", t)
    if m:
        return m.group(3)
    if _has(t, r"\b(daily|per day|by day|each day|day by day)\b"):
        return "day"
    if _has(t, r"\b(weekly|per week|by week|each week|week by week)\b"):
        return "week"
    if _has(t, r"\b(quarterly|per quarter|by quarter|each quarter|quarter by quarter|quarters)\b"):
        return "quarter"
    if _has(t, r"\b(yearly|annual|annually|per year|by year|each year|year over year|yoy|year by year|years)\b"):
        return "year"
    if _has(
        t,
        r"\b(monthly|per month|by month|each month|month by month|month over month|mom|trend|trends|over time|time series|evolution|evolve|grow|growth|seasonal\w*|history|timeline|months)\b",
    ):
        return "month"
    if _has(t, r"\bseller(s)? states?\b|\bstates? (of|where) (the )?sellers?\b|sellers? (are )?(located|based)"):
        return "seller_state"
    if _has(t, r"\b(states?|regions?|regional|geograph\w*|where|cities|location|locations)\b"):
        return "customer_state"
    if _has(t, r"\b(categor\w*|product lines?|products?|departments?|segments?)\b"):
        return "category"
    if _has(t, r"\b(sellers?|merchants?|vendors?|stores?|shops?|suppliers?|partners)\b"):
        return "seller"
    return None


def extract_metrics(t: str) -> list[tuple[int, int, str]]:
    """All metric mentions as (start, end, metric), in text order, without overlaps."""
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, int, str]] = []
    for pattern, metric in vocab.METRIC_PATTERNS:
        for m in re.finditer(pattern, t):
            if any(s < m.end() and m.start() < e for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            if metric == "late_or_ontime":
                metric = "on_time_rate" if _has(t, r"on time|on-time|punctual|meet") else "late_rate"
            found.append((m.start(), m.end(), metric))
    found.sort()
    specific_delivery = any(m in {"on_time_rate", "late_rate", "avg_days_late", "avg_delivery_days"} for _, _, m in found)
    found = [(a, b, "on_time_rate" if m == "delivery" else m) for a, b, m in found if not (m == "delivery" and specific_delivery)]
    out: list[tuple[int, int, str]] = []
    for item in found:
        if item[2] not in [o[2] for o in out]:
            out.append(item)
    return out


COUNTING = r"(how many|number of|count of|total number|how much|total|count)"
WEAK = {"customers", "orders", "items"}


def choose_metrics(t: str, found: list[tuple[int, int, str]], dimension: str | None) -> tuple[str | None, str | None]:
    """Pick the primary (and optional secondary) metric from all mentions."""
    if not found:
        return None, None
    names = [m for _, _, m in found]
    if "repeat_rate" in names:
        return "repeat_rate", None
    by_metric = next((m for s, _, m in found if re.search(r"\bby\s+(the\s+)?(total\s+|average\s+|avg\s+)?$", t[:s])), None)

    def joined(i: int) -> bool:
        if i + 1 < len(found):
            between = t[found[i][1] : found[i + 1][0]]
            if re.search(r"\b(and|vs|versus|with|against|alongside|plus|together)\b|,", between) and len(between) < 40:
                return True
        if i > 0:
            between = t[found[i - 1][1] : found[i][0]]
            if re.search(r"\b(and|vs|versus|with|against|alongside|plus|together)\b|,", between) and len(between) < 40:
                return True
        return False

    active: list[str] = []
    for i, (s, _e, m) in enumerate(found):
        if (
            m not in WEAK
            or m == by_metric
            or joined(i)
            or len(found) == 1
            or re.search(rf"{COUNTING}\s+(of\s+)?(unique |distinct |new |delivered |total )?$", t[:s])
            or (
                m == "customers"
                and dimension == "customer_state"
                and _has(t, r"where|most customers|fewest customers|customers (by|per|in each) state")
            )
        ):
            active.append(m)
    if not active:
        active = [names[0]]
    if by_metric:
        primary = by_metric
        rest = [m for m in active if m != primary]
        return primary, (rest[0] if rest else None)
    primary = active[0]
    secondary = next((m for i, (_, _, m) in enumerate(found) if m != primary and m in active and joined(i)), None)
    return primary, secondary


# ----------------------------------------------------------------- parse


def parse(text: str, previous: Slots | None = None) -> Parsed:
    raw = text.strip()
    t = normalise(raw)
    if not t:
        return Parsed("help")
    if re.match(vocab.GREETING, t):
        return Parsed("greeting")
    if re.match(vocab.THANKS, t):
        return Parsed("thanks")
    if re.match(vocab.HELP, t):
        return Parsed("help")

    if re.search(vocab.WRITE_REQUEST, t) or "drop table" in t:
        return Parsed("out_of_scope", message=vocab.WRITE_MESSAGE)
    for pattern, message in vocab.OUT_OF_SCOPE:
        if _has(t, pattern):
            return Parsed("out_of_scope", message=message)
    definition = _definition(t)
    if definition:
        return Parsed("info", message=definition)

    if _has(
        t,
        r"what (data|dataset)|which (data|dataset)|about (the|this) (data|dataset)|dataset (cover|span|range|contain|overview|summary)|date range|time (period|range|span)|what (years|period|dates)|which years|how (big|large) is the data|data (cover|span|range)|coverage|earliest|latest (date|order)|first and last|how far back",
    ):
        slots = Slots(intent="metadata")
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    if _has(
        t,
        r"^(how many|number of|count of|total number of) (sellers|categories|product categories|products|states)\b( are there| exist| do we have| in (the )?(data|dataset|catalog))?\s*$",
    ):
        slots = Slots(intent="metadata")
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    kept_raw, excluded_raw = split_exclusions(raw)
    if excluded_raw:
        t = normalise(kept_raw)
    ex_t = normalise(excluded_raw)
    ex_states = extract_states(excluded_raw, ex_t) if excluded_raw else []
    ex_region, ex_region_states = extract_region("in " + ex_t) if excluded_raw else (None, [])
    ex_cats = extract_categories(ex_t)[0] if excluded_raw else []

    from_date, to_date, period_label, date_notes = extract_dates(t)
    states = [s for s in extract_states(kept_raw if excluded_raw else raw, t) if s not in ex_states]
    region_label, region_states = extract_region(t)
    cats, cat_label, cat_notes = extract_categories(t)
    dimension = extract_dimension(_strip_state_words(_strip_relative_dates(t), states, region_label))
    # "with at least 100 orders" is a threshold, not a metric or a sort direction.
    t_core = re.sub(MIN_ORDERS_PHRASE, " ", t)
    mentions = extract_metrics(t_core)
    metrics = [m for _, _, m in mentions]
    limit = extract_limit(t_core)
    polarity = extract_polarity(t_core)

    min_value, max_value, threshold_word = extract_thresholds(re.sub(MIN_ORDERS_PHRASE, " ", t))
    slots = Slots(
        from_date=from_date,
        to_date=to_date,
        period_label=period_label,
        categories=cats,
        category_label=cat_label,
        limit=limit,
        polarity=polarity,
        min_orders=extract_min_orders(t),
        min_value=min_value,
        max_value=max_value,
        chart=_chart_request(t),
        notes=list(date_notes) + cat_notes,
    )
    if ex_cats:
        slots.exclude_categories = ex_cats
        slots.notes.append(f"Excluded: {', '.join(ex_cats)}.")
    excluded_codes = ex_states or ex_region_states
    if excluded_codes and not states and not region_states:
        slots.states = sorted(VALID_STATES - set(excluded_codes))
        slots.region_label = f"outside {ex_region or ', '.join(excluded_codes)}"
    if excluded_raw and not (ex_cats or excluded_codes):
        slots.notes.append(f"I couldn't match '{excluded_raw.strip()}' to a state or category, so nothing was excluded.")
    unknown = _unknown_entity(raw, t, states, cats)
    if unknown:
        slots.notes.append(unknown)
    if dimension == "customer_state" and _has(t, r"\b(city|cities|town|towns)\b"):
        slots.notes.append("City-level rankings aren't available, so this is grouped by customer state.")
    if _has(t, r"\bmedian\b"):
        slots.notes.append("Medians aren't computed; this shows the average (mean).")
    window = re.search(r"\b(?:within|in|inside)\s+(\d{1,3})\s*days?\b", t)

    seller_context = _has(t, r"\bsellers?\b|\bmerchants?\b|\bvendors?\b|\bstores?\b")
    seller_side = seller_context and not _has(
        t, r"customers? (in|from|based in|located in)|(buyers|shoppers|clients) (in|from)|(delivered|shipped|deliveries|orders) to"
    )
    roles = state_roles(t, states) if len(states) > 1 else {}
    if region_states and not states:
        slots.states, slots.region_label = region_states, region_label
        if seller_side and not roles:
            slots.notes.append(f"Region filters apply to customer location ({region_label}).")
    elif states and roles and any(r == "seller" for r in roles.values()) and any(r == "customer" for r in roles.values()):
        # "sellers in RJ delivering to customers in SP"
        slots.seller_state = next(c for c in states if roles.get(c) == "seller")
        customer_codes = [c for c in states if roles.get(c) == "customer"]
        if len(customer_codes) == 1:
            slots.state = customer_codes[0]
        else:
            slots.states = customer_codes
    elif states:
        if seller_side and region_states:
            slots.seller_state = states[0]
            slots.states, slots.region_label = region_states, region_label
        elif seller_side:
            slots.seller_state = states[0]
            if len(states) > 1:
                slots.notes.append(f"Several states were mentioned; showing sellers in {states[0]}.")
        elif len(states) == 1:
            slots.state = states[0]
        else:
            slots.states = states
            if dimension is None:
                dimension = "customer_state"

    # ---- order status / cancellations
    if _has(
        t,
        r"\b(cancel\w*|order status\w*|statuses|\bstatus\b|status of (the )?orders|unavailable|undelivered|not (yet )?delivered|never delivered|"
        r"(still|currently) (shipped|in transit|processing|invoiced|open|pending)|in transit|being processed|invoiced)\b",
    ):
        slots.intent = "status"
        if dimension in {"month", "quarter", "year"}:
            slots.dimension = "month"
        elif dimension == "customer_state":
            slots.dimension = "customer_state"
        elif dimension:
            slots.notes.append("Order status can be split by customer state or month only; showing the total.")
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    # ---- explicit two-period comparisons ("2017 vs 2018", "compare Q1 2018 with Q1 2017")
    periods = extract_periods(t)
    compare_cue = _has(t, r"\b(vs|versus|compared? (to|with)|compare|comparison|against|relative to|difference between|change from)\b")
    why_cue = _has(t, r"\b(why|what caused|what drove|what explains)\b")
    if len(periods) >= 2 and (compare_cue or why_cue):
        a, b = sorted(periods[:2], key=lambda p: p[0])
        a, b, note = align_periods(a, b)
        if note:
            slots.notes.append(note)
        slots.intent = "explain"
        slots.periods = [a, b]
        slots.from_date = slots.to_date = slots.period_label = None
        primary, _ = choose_metrics(t_core, mentions, dimension)
        slots.metric = primary if primary in COMPARABLE else "revenue"
        slots.dimension = (
            dimension
            if dimension in {"category", "customer_state", "seller_state"}
            else ("category" if slots.metric in ADDITIVE_COMPARE else "none")
        )
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    # ---- growth rankings ("which categories are growing fastest")
    if _has(
        t,
        r"grow(ing|n|s)? (the )?(fastest|most)|fastest[- ]growing|biggest (growth|gain|increase)|most growth|grew (the )?most|"
        r"declin\w* (the )?(most|fastest)|fastest[- ]declining|biggest (decline|drop|fall|loss)|shr[iu]nk\w* (the )?most|lost the most|dropped the most|fell the most",
    ):
        slots.intent = "explain"
        slots.metric = next((m for m in metrics if m in ADDITIVE_COMPARE), "revenue")
        slots.dimension = dimension if dimension in {"category", "customer_state", "seller_state"} else "category"
        slots.polarity = "low" if _has(t, r"declin|drop|fall|shr[iu]nk|loss|lost") else "high"
        if len(periods) >= 2:
            a, b = sorted(periods[:2], key=lambda p: p[0])
            a, b, note = align_periods(a, b)
            if note:
                slots.notes.append(note)
            slots.periods = [a, b]
            slots.from_date = slots.to_date = slots.period_label = None
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    # ---- analysis intents
    if _has(
        t,
        r"\b(why|what caused|what drove|what explains|reason for|reasons for|explain (the )?(drop|rise|increase|decrease|decline|growth|change|spike|dip|jump|fall))\b",
    ) and _has(t, r"revenue|sales|orders|drop|fall|fell|decline|decrease|increase|rise|rose|grow|grew|spike|dip|jump|change|down|up"):
        slots.intent = "explain"
        slots.metric = "orders" if ("orders" in metrics and "revenue" not in metrics) else "revenue"
        slots.dimension = "customer_state" if dimension == "customer_state" else "category"
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    if (
        _has(t, r"review|rating|score|stars?|satisf")
        and _has(
            t,
            r"(late|on[- ]?time|delayed) (orders|deliveries|delivery|ones)|on[- ]?time (vs|versus|and|or) late|late (vs|versus|and|or) on[- ]?time",
        )
        and not _has(t, r"correlat|relationship|days late|hurt|harm|affect|impact|influence|drive|matter|damage|lead to|cause")
    ):
        slots.intent = "metric"
        slots.metric = "avg_review"
        slots.metric2 = None
        slots.dimension = "delivery_status"
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    rel_vars = _relationship_vars(t)
    if len(rel_vars) >= 2 and _has(
        t,
        r"correlat|relationship|related|relate|affect|impact|influence|effect|linked|link between|associated|depend|lead to|leads to|get better|get worse|have better|have worse|higher|lower|better|worse|more|less|vs|versus|against|hurt|harm|damage|drive|drives|matter",
    ):
        slots.intent = "relationship"
        slots.rel_x, slots.rel_y = _order_relationship(rel_vars)
        slots.level = (
            "seller"
            if seller_context
            else "category"
            if dimension == "category"
            else "customer_state"
            if dimension == "customer_state"
            else "order"
        )
        if slots.level != "order" and not _has(t, r"days late|how late|length of (the )?delay"):
            slots.rel_x, slots.rel_y = ("late_rate" if v == "days_late" else v for v in (slots.rel_x, slots.rel_y))
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    if _has(t, r"payment|\bpay\b|\bpaid\b|paying|credit card|boleto|voucher|debit|installment|instalment|parcel"):
        slots.intent = "payments"
        slots.dimension = "installments" if _has(t, r"installment|instalment|parcel") else "payment_type"
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    primary, secondary = choose_metrics(t_core, mentions, dimension)

    if primary == "repeat_rate":
        slots.intent = "retention"
        m = window or re.search(r"\b(\d{1,3})\s*days?\b", t)
        slots.window_days = int(m.group(1)) if m else None
        slots.dimension = (
            "customer_state" if dimension == "customer_state" else ("cohort_month" if dimension in {"month", "quarter"} else "none")
        )
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    if (
        _has(t, r"\b(how many|number of|share of|percent\w*|proportion of)\b.*\b(1|2|3|4|5|one|two|three|four|five) stars?\b")
        and dimension is None
    ):
        primary = "avg_review"
    if primary in {"avg_review", "positive_share", "negative_share"} and _has(
        t,
        r"distribution|breakdown|split|histogram|how many (\d|one|two|three|four|five)|star (count|split)|by (score|star|rating)|each (score|star|rating)|spread|"
        r"(how many|number of|share of|percent\w*|proportion of|%) .*\b(1|2|3|4|5|one|two|three|four|five) stars?\b",
    ):
        slots.intent = "distribution"
        slots.metric = primary
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    # ---- overview
    if (
        _has(
            t,
            r"overview|summary|summari[sz]e|snapshot|kpis?|key (metrics|numbers|figures)|how (are|is) (we|the business|it|business) doing|health of|big picture|headline (numbers|metrics)|at a glance|dashboard",
        )
        and not dimension
    ):
        slots.intent = "overview"
        return Parsed("plan", plan=build_plan(slots), slots=slots)

    share_q = _has(t, r"\b(share|percent\w*|proportion|fraction|%) of (total )?(the )?(revenue|sales|orders|items|freight)|\bconcentrat")
    if share_q and primary in {None, "revenue", "orders", "items", "freight"}:
        primary = primary or "revenue"
        focus_dim = None
        if slots.state and not dimension:
            focus_dim, slots.focus, slots.state = "customer_state", slots.state, None
        elif slots.seller_state and not dimension:
            focus_dim, slots.focus, slots.seller_state = "seller_state", slots.seller_state, None
        elif len(cats) == 1 and not dimension:
            focus_dim, slots.focus = "category", cats[0]
            slots.categories, slots.category_label = [], None
        if focus_dim:
            dimension = focus_dim
            slots.limit = slots.limit or 100
    if window:
        slots.window_days = int(window.group(1))
    has_slots = bool(
        from_date
        or to_date
        or states
        or region_states
        or cats
        or limit
        or polarity
        or dimension
        or window
        or slots.min_orders
        or slots.chart
    )
    is_fragment = _is_follow_up_fragment(t, primary, dimension, has_slots)
    if previous is not None and is_fragment:
        merged = merge_follow_up(previous, slots, t, dimension, primary, secondary)
        return Parsed("plan", plan=build_plan(merged), slots=merged, is_follow_up=True)

    if primary is None and dimension is None:
        if cats or states or from_date:
            primary = "revenue"
            slots.notes.append("No metric was named, so this shows revenue.")
        else:
            return Parsed("unknown", slots=slots)

    if primary is None:
        primary = _default_metric(dimension, t)
        if dimension in {"seller", "category", "customer_state", "seller_state"} and _has(t, r"\b(best|top|worst|leading|bottom)\b"):
            slots.notes.append(
                f"Ranked by {METRICS[primary].label.lower()}. Ask for another measure (orders, rating, delivery time) to re-rank."
            )

    # A threshold on a count ("fewer than 1000 orders") applies only when that count is the ranked metric.
    if threshold_word and (slots.min_value is not None or slots.max_value is not None):
        counted = {"orders": "orders", "order": "orders", "items": "items", "customers": "customers", "reviews": "reviews"}.get(
            threshold_word
        )
        if counted and counted != primary:
            slots.min_value = slots.max_value = None
    ranking_cue = _has(t, r"\b(top|bottom|best|worst|which|rank\w*|by|per|each|every|most|least|highest|lowest|list|compare|vs|versus)\b")
    if (
        not ranking_cue
        and not slots.focus
        and (
            (dimension in {"seller", "seller_state"} and slots.seller_state)
            or (dimension == "customer_state" and (slots.state or slots.region_label))
        )
    ):
        dimension = None
    if _has(t, r"\b(growth|grow\w*|month over month|mom|year over year|yoy|change|changes)\b") and dimension in TIME_DIMS:
        slots.growth = True
    if dimension == "customer_state" and _has(t, r"\b(by|per|each|across|which) regions?\b|\bregions?\b") and not slots.region_label:
        dimension = "customer_region"
    slots.metric, slots.metric2 = primary, secondary
    slots.dimension = dimension
    return Parsed("plan", plan=build_plan(slots), slots=slots)


def _default_metric(dimension: str | None, t: str) -> str:
    return "revenue"


def _chart_request(t: str) -> str | None:
    m = re.search(r"\b(bar|column|line|pie|donut|doughnut)\s*(?:chart|graph|plot)\b|\bas (?:a )?(bars|lines?|pie)\b", t)
    if not m:
        return None
    w = (m.group(1) or m.group(2)).rstrip("s")
    return {"column": "bar", "donut": "pie", "doughnut": "pie"}.get(w, w)


def _definition(t: str) -> str | None:
    """Answer 'how is revenue calculated?' / 'what does on time mean?' with the definition itself."""
    if not _has(
        t,
        r"\b(how (is|are|do you) \w+ (calculated|computed|defined|measured)|what (does|do) .+ mean|define|definition of|meaning of|how do you (calculate|compute|define|measure))\b",
    ):
        return None
    for _, _, metric in extract_metrics(t):
        if metric in METRICS:
            mt = METRICS[metric]
            return f"**{mt.label}**: {mt.definition}. Only delivered orders count unless a question says otherwise; dates use the purchase date."
    return None


def _unknown_entity(raw: str, t: str, states: list[str], cats: list[str]) -> str | None:
    """Flag a capitalised place or a named category that matched nothing ('revenue in Atlantis')."""
    known_words = set(vocab.STATE_NAMES) | set(vocab.MONTHS) | {"brazil", "brasil", "olist", "the", "total", "q1", "q2", "q3", "q4"}
    m = re.search(r"\b(?:in|from)\s+([A-Z][a-z]{3,})\b", raw)
    if m and not states and normalise(m.group(1)) not in known_words and not cats and not extract_region("in " + normalise(m.group(1)))[1]:
        return f"'{m.group(1)}' isn't a Brazilian state or category I know, so it was ignored."
    m = re.search(
        r"\b(?:for|in|of|from) (?:the )?categor(?:y|ies)\s+(?:called\s+|named\s+)?([a-z_]{4,})\b|\bcategor(?:y|ies) (?:called|named)\s+([a-z_]{4,})\b",
        t,
    )
    stop = {
        "with",
        "that",
        "have",
        "has",
        "sold",
        "sells",
        "where",
        "which",
        "performance",
        "revenue",
        "sales",
        "ranking",
        "breakdown",
        "share",
        "level",
        "names",
        "list",
    }
    word = (m.group(1) or m.group(2)) if m else None
    if word and not cats and word not in stop and word not in vocab.CATEGORY_GROUPS:
        return f"No category called '{word}' was found, so all categories are shown."
    return None


ADDITIVE_COMPARE = {"revenue", "orders", "items", "freight", "customers"}
COMPARABLE = ADDITIVE_COMPARE | {"aov", "avg_review", "avg_delivery_days", "on_time_rate", "late_rate", "avg_freight", "avg_price"}


def _strip_relative_dates(t: str) -> str:
    """'in the last 3 months' is a date filter, not a request for a monthly breakdown."""
    words = "|".join(vocab.NUMBER_WORDS)
    return re.sub(
        rf"\b(?:last|past|previous|final|first)\s+(?:\d+|{words})\s+(?:months?|years?|quarters?|weeks?|days?)\b"
        r"|\b(?:last|previous|this|current|latest|most recent) (?:month|quarter|year)\b",
        " ",
        t,
    )


def _strip_state_words(t: str, states: list[str], region: str | None) -> str:
    """'revenue in the state of SP' names a filter, not a by-state breakdown."""
    if region:
        t = re.sub(r"\bregion(al)?\b", " ", t)
    if not states:
        return t
    names = sorted([*vocab.STATE_NAMES, *(c.lower() for c in VALID_STATES)], key=len, reverse=True)
    alt = "|".join(re.escape(n) for n in names)
    t = re.sub(rf"\bstate (of )?(?=({alt})\b)", " ", t)
    return re.sub(rf"\b({alt}) state\b", r"\1", t)


REL_PATTERNS = [
    (
        "delivery_days",
        r"delivery (time|speed|days)|fast(er|est)? deliver|slow(er|est)? deliver|deliver(y|ies|ed|s)? (fast|slow|quick)|shipping time|how long|transit time|speed|delivery",
    ),
    ("days_late", r"\blate\b|delay|lateness"),
    ("review_score", r"reviews?|ratings?|satisfaction|scores?|stars?|happ"),
    ("freight", r"freight|shipping cost|shipping fee|delivery cost"),
    ("order_value", r"order value|price|expensive|cheap|basket|spend|ticket"),
    ("items", r"\bitems\b|number of items|basket size"),
]


def _relationship_vars(t: str) -> list[str]:
    hits: list[tuple[int, str]] = []
    taken: list[tuple[int, int]] = []
    for var, pattern in REL_PATTERNS:
        m = re.search(pattern, t)
        if m and not any(s < m.end() and m.start() < e for s, e in taken):
            taken.append((m.start(), m.end()))
            hits.append((m.start(), var))
    found = [v for _, v in sorted(hits)]
    explicit_speed = _has(t, r"delivery (time|speed|days)|how long|transit|fast|slow|quick|shipping time")
    if "days_late" in found and "delivery_days" in found and not explicit_speed:
        found.remove("delivery_days")  # "late delivery" is about lateness, not delivery time
    return found


def _order_relationship(found: list[str]) -> tuple[str, str]:
    # Put the outcome (review score) on the y axis when present.
    if "review_score" in found:
        return next(v for v in found if v != "review_score"), "review_score"
    return found[0], found[1]


def _is_follow_up_fragment(t: str, metric: str | None, dimension: str | None, has_slots: bool = True) -> bool:
    words = t.split()
    cue = _has(
        t,
        r"^(what about|how about|and|now|also|same|ok now|okay now|then|only|just|instead|but|what if|show (me )?(that|this|the same|it)|do (that|the same)|filter|remove|clear|reset|without|exclude|switch|change|make it|break (it|that|this) down|split (it|that|this)|by|per|within)\b|^(show|give|list)( me)?( the)? (top|bottom|best|worst|slowest|fastest|highest|lowest|cheapest|most|least|\d+)\b|\b(instead|as well|too|same (thing|chart|query|analysis)|that|those|these|this one|it|their|them|they)\b",
    )
    if metric is None and dimension is None:
        return has_slots or (cue and len(words) <= 6)
    return cue and len(words) <= 12


def merge_follow_up(prev: Slots, new: Slots, t: str, dimension: str | None, metric: str | None, metric2: str | None) -> Slots:
    s = replace(prev, notes=list(new.notes), categories=list(prev.categories))
    clear_all = _has(
        t, r"\b(remove|clear|reset|drop|without) (all )?(the )?filters?\b|\ball (data|time|years|dates|states|categories)\b|\beverything\b"
    )
    if clear_all or _has(t, r"\ball (years|dates|time)\b|any (time|date)|whole (period|dataset)|full (period|range)"):
        s.from_date = s.to_date = s.period_label = None
    if clear_all or _has(
        t, r"\ball (states|regions)\b|nationwide|whole country|all of brazil|national\w*|(remove|clear|drop|without) (the )?(state|region)"
    ):
        s.state = s.seller_state = s.region_label = None
        s.states = []
    if clear_all or _has(t, r"\ball categories\b|(remove|clear|drop|without) (the )?categor"):
        s.categories, s.category_label = [], None
    if new.from_date:
        s.from_date, s.to_date, s.period_label = new.from_date, new.to_date, new.period_label
    if new.states:
        s.states, s.region_label, s.state, s.seller_state = list(new.states), new.region_label, None, None
    if new.state:
        s.state, s.seller_state, s.states, s.region_label = new.state, None, [], None
        if prev.seller_state or prev.dimension == "seller":
            s.seller_state, s.state = new.state, None
    if new.seller_state:
        s.seller_state, s.state = new.seller_state, None
    if new.categories:
        s.categories, s.category_label = new.categories, new.category_label
    if new.limit:
        s.limit = new.limit
    if new.polarity:
        s.polarity = new.polarity
    if new.chart:
        s.chart = new.chart
    if new.exclude_categories:
        s.exclude_categories = list(new.exclude_categories)
    if new.region_label and new.region_label.startswith("outside"):
        s.states, s.region_label, s.state = list(new.states), new.region_label, None
    if new.min_value is not None or new.max_value is not None:
        s.min_value, s.max_value = new.min_value, new.max_value
    if new.min_orders:
        s.min_orders = new.min_orders
    if new.window_days and s.intent == "retention":
        s.window_days = new.window_days
    if dimension and s.intent == "retention":
        mapped = {"month": "cohort_month", "quarter": "cohort_month", "customer_state": "customer_state", "year": "cohort_month"}.get(
            dimension
        )
        if mapped:
            s.dimension = mapped
        else:
            s.notes.append("Repeat purchases can be split by customer state or first-purchase month only.")
    elif dimension and s.intent in {"metric", "distribution"}:
        if s.intent == "distribution":
            s.intent = "metric"
            s.metric = s.metric or "avg_review"
        s.dimension = dimension
    if metric and s.intent == "metric":
        s.metric, s.metric2 = metric, metric2
    return s


# ----------------------------------------------------------------- plan building

ENTITY_DIMS = {"category", "seller", "customer_state", "seller_state", "customer_region"}
TIME_DIMS = {"day", "week", "month", "quarter", "year", "weekday", "hour"}
DELIVERY_METRICS = {"avg_delivery_days", "on_time_rate", "late_rate", "avg_days_late"}
RANKABLE = {
    "category": {
        "revenue",
        "orders",
        "items",
        "aov",
        "avg_price",
        "freight",
        "avg_freight",
        "freight_ratio",
        "avg_review",
        "negative_share",
        "positive_share",
        "avg_delivery_days",
        "on_time_rate",
        "late_rate",
        "late_orders",
        "reviews",
        "customers",
    },
    "seller": {
        "revenue",
        "orders",
        "items",
        "aov",
        "avg_review",
        "negative_share",
        "avg_delivery_days",
        "on_time_rate",
        "late_rate",
        "late_orders",
        "reviews",
        "avg_freight",
        "customers",
    },
    "customer_state": {
        "revenue",
        "orders",
        "customers",
        "aov",
        "items",
        "freight",
        "avg_freight",
        "freight_ratio",
        "avg_review",
        "negative_share",
        "avg_delivery_days",
        "on_time_rate",
        "late_rate",
        "late_orders",
        "reviews",
        "gmv",
        "positive_share",
        "orders_per_customer",
        "items_per_order",
    },
}
RANKABLE["seller_state"] = RANKABLE["customer_state"]
RANKABLE["customer_region"] = RANKABLE["customer_state"]


def _filters(s: Slots, allow_seller_state: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if s.from_date:
        out["from_date"] = s.from_date
    if s.to_date:
        out["to_date"] = s.to_date
    if s.state:
        out["state"] = s.state
    if s.states:
        out["states"] = list(s.states)
    if s.seller_state and allow_seller_state:
        out["seller_state"] = s.seller_state
    if s.categories:
        out["categories"] = s.categories
    if s.exclude_categories:
        out["exclude_categories"] = s.exclude_categories
    return out


def _sort_order(metric: str, polarity: str | None) -> str:
    hib = METRICS[metric].higher_is_better if metric in METRICS else True
    if polarity in {"high", None}:
        return "desc"
    if polarity == "low":
        return "asc"
    if polarity == "good":
        return "asc" if hib is False else "desc"
    return "desc" if hib is False else "asc"  # bad


def _scope_label(s: Slots) -> str:
    parts = []
    if s.category_label:
        parts.append(s.category_label)
    if s.state:
        parts.append(f"customers in {s.state}")
    if s.states:
        parts.append(f"customers {states_phrase(s)}")
    if s.seller_state:
        parts.append(f"sellers in {s.seller_state}")
    if s.period_label:
        parts.append(s.period_label)
    return " · ".join(parts)


def build_plan(s: Slots) -> Plan:
    notes = list(s.notes)
    scope = _scope_label(s)
    suffix = f" — {scope}" if scope else ""

    if s.intent == "metadata":
        return Plan("get_dataset_metadata", {}, "metadata", "Dataset coverage", s, notes)

    if s.intent == "status":
        if s.dimension in {"customer_state", "month"}:
            kind = "timeseries" if s.dimension == "month" else "ranking"
            title = "Canceled share by " + ("month" if s.dimension == "month" else "customer state")
            return Plan(
                "get_order_status", {"group_by": s.dimension, **_filters(s)}, kind, title + suffix, s, notes, meta={"show": ["cancel_rate"]}
            )
        return Plan("get_order_status", _filters(s), "status", "Orders by status" + suffix, s, notes)

    if s.intent == "overview":
        metrics = ["revenue", "orders", "aov", "customers", "avg_review", "on_time_rate"]
        return Plan(
            "get_order_trends", {"metrics": metrics, "group_by": "none", **_filters(s)}, "kpi", f"Business overview{suffix}", s, notes
        )

    if s.intent == "payments":
        args = {"group_by": s.dimension or "payment_type", **_filters(s)}
        title = "Credit-card installments" if s.dimension == "installments" else "Payment methods by value"
        return Plan("get_payment_breakdown", args, "share" if s.dimension != "installments" else "ranking", title + suffix, s, notes)

    if s.intent == "retention":
        args: dict[str, Any] = {
            "group_by": s.dimension or "none",
            **{k: v for k, v in _filters(s).items() if k in {"from_date", "to_date", "state", "states"}},
        }
        if s.window_days:
            args["window_days"] = s.window_days
        kind = "kpi" if args["group_by"] == "none" else ("timeseries" if args["group_by"] == "cohort_month" else "ranking")
        return Plan("get_customer_retention", args, kind, "Repeat-purchase rate" + suffix, s, notes)

    if s.intent == "distribution":
        return Plan(
            "get_customer_review_analysis",
            {"group_by": "score", **_filters(s)},
            "distribution",
            "Review score distribution" + suffix,
            s,
            notes,
        )

    if s.intent == "relationship":
        args = {"x": s.rel_x, "y": s.rel_y, "level": s.level or "order", **_filters(s)}
        if s.min_orders and args["level"] != "order":
            args["min_orders"] = s.min_orders
        from backend.tools.analytics import REL_VARS

        title = f"{REL_VARS[s.rel_x][2]} vs {REL_VARS[s.rel_y][2]}"
        level_word = {"order": "orders", "seller": "sellers", "category": "categories", "customer_state": "states"}[args["level"]]
        return Plan("analyze_relationship", args, "relationship", f"{title} across {level_word}{suffix}", s, notes)

    if s.intent == "explain":
        return _explain_plan(s, notes, suffix)

    metric = s.metric or "revenue"
    dim = s.dimension

    if dim == "delivery_status":
        return Plan(
            "get_customer_review_analysis",
            {"group_by": "delivery_status", "sort_by": "avg_review", "sort_order": "desc", **_filters(s)},
            "ranking",
            "Average review: on-time vs late deliveries" + suffix,
            s,
            notes,
        )

    # Rankings of entities
    if dim in ENTITY_DIMS:
        if metric == "repeat_rate":
            metric = "customers"
        if metric not in RANKABLE[dim]:
            if metric in {"payment_value"}:
                metric = "revenue"
                notes.append("Payments can't be split by this dimension, so revenue is shown.")
            else:
                if metric in METRICS:
                    notes.append(f"{METRICS[metric].label} can't be ranked this way, so revenue is shown.")
                metric = "revenue"
        order = _sort_order(metric, s.polarity)
        thresholds = s.min_value is not None or s.max_value is not None
        default_limit = {"customer_state": 27, "seller_state": 27, "customer_region": 5}.get(dim, 10)
        wants_all = thresholds or (s.min_orders and not s.polarity)  # "which categories have more than 1000 orders"
        limit = s.limit or (100 if wants_all and dim in {"category", "seller"} else default_limit)
        args = {"sort_by": metric, "sort_order": order, "limit": limit, **_filters(s, allow_seller_state=dim != "seller_state")}
        if metric in {
            "avg_review",
            "negative_share",
            "positive_share",
            "avg_delivery_days",
            "on_time_rate",
            "late_rate",
            "aov",
            "avg_price",
            "avg_freight",
            "freight_ratio",
        }:
            args["min_orders"] = {"seller": 30, "category": 50, "seller_state": 30, "customer_state": 30}.get(dim, 1)
        if s.min_orders:
            args["min_orders"] = s.min_orders
        if s.min_value is not None:
            args["min_value"] = s.min_value
        if s.max_value is not None:
            args["max_value"] = s.max_value
        label = METRICS[metric].label.lower()
        entity = {
            "category": "categories",
            "seller": "sellers",
            "customer_state": "customer states",
            "seller_state": "seller states",
            "customer_region": "regions",
        }[dim]
        count = f"{limit} " if dim in {"category", "seller"} or s.limit else ""
        hib = METRICS[metric].higher_is_better
        if count and hib is not False and order == "desc":
            title = f"Top {count}{entity} by {label}"
        elif count and hib is not False and order == "asc":
            title = f"Bottom {count}{entity} by {label}"
        else:
            title = f"{count}{entity} by {label}, {'highest' if order == 'desc' else 'lowest'} first"
        title = title[0].upper() + title[1:]
        if s.metric2 and s.metric2 in RANKABLE[dim] and s.metric2 != metric:
            args["metrics"] = [metric, s.metric2]
        if dim == "category":
            tool = "get_product_category_performance"
        elif dim == "seller":
            tool = "get_seller_performance"
        else:
            tool = "get_state_performance"
            args["level"] = dim
            if dim == "customer_state" and s.state:
                args.pop("state", None)
                notes.append("A state ranking covers every state, so the state filter was not applied.")
        if (
            metric in DELIVERY_METRICS
            and dim == "customer_state"
            and (not s.metric2 or s.metric2 in DELIVERY_METRICS)
            and not thresholds
            and not s.focus
        ):
            tool = "get_delivery_performance"
            args = {
                "group_by": "customer_state",
                "sort_by": metric,
                "sort_order": order,
                **{k: v for k, v in _filters(s).items() if k != "state"},
            }
            if s.limit:
                args["limit"] = s.limit
            if s.min_orders:
                args["min_orders"] = s.min_orders
        return Plan(tool, args, "ranking", title + suffix, s, notes, meta={"focus": s.focus} if s.focus else {})

    # Time series
    if dim in TIME_DIMS:
        metrics = [metric] + ([s.metric2] if s.metric2 and s.metric2 != metric else [])
        metrics = [m if m in METRICS else "revenue" for m in metrics]
        label = " and ".join(METRICS[m].label.lower() for m in metrics)
        grain = {
            "day": "Daily",
            "week": "Weekly",
            "month": "Monthly",
            "quarter": "Quarterly",
            "year": "Yearly",
            "weekday": "By weekday:",
            "hour": "By hour of purchase:",
        }[dim]
        title = (
            f"{grain} {label}"
            if dim not in {"weekday", "hour"}
            else f"{label.capitalize()} by {'day of week' if dim == 'weekday' else 'hour of purchase'}"
        )
        if dim == "day" and not s.from_date:
            notes.append("Daily data across the full period is dense; add a month or year to zoom in.")
        fetch = metrics + (["orders"] if "orders" not in metrics else [])
        return Plan(
            "get_order_trends",
            {"metrics": fetch, "group_by": dim, **_filters(s)},
            "timeseries",
            title + suffix,
            s,
            notes,
            meta={"show": metrics},
        )

    # Single number (KPI)
    metrics = [metric] + ([s.metric2] if s.metric2 and s.metric2 != metric else [])
    metrics = [m if m in METRICS else "revenue" for m in metrics]
    companions = {
        "revenue": ["orders", "aov"],
        "orders": ["revenue", "aov"],
        "aov": ["orders", "revenue"],
        "customers": ["orders", "revenue"],
        "avg_review": ["reviews", "positive_share", "negative_share"],
        "on_time_rate": ["avg_delivery_days", "avg_days_late"],
        "late_rate": ["avg_days_late", "avg_delivery_days"],
        "avg_delivery_days": ["on_time_rate", "late_rate"],
        "late_orders": ["late_rate", "orders"],
        "avg_freight": ["freight_ratio", "freight"],
        "freight": ["avg_freight", "freight_ratio"],
    }.get(metric, [])
    metrics = list(dict.fromkeys(metrics + companions))[:4]
    return Plan(
        "get_order_trends", {"metrics": metrics, "group_by": "none", **_filters(s)}, "kpi", METRICS[metrics[0]].label + suffix, s, notes
    )


def _explain_plan(s: Slots, notes: list[str], suffix: str) -> Plan:
    first, last = dataset_bounds()
    if len(s.periods) == 2:
        (a0, a1, label_a), (b0, b1, label_b) = s.periods
        a, b = (a0, a1), (b0, b1)
        if a0[:4] == str(first.year) or b0[:4] == str(first.year):
            notes.append(f"{first.year} has very few orders in the data, so percentage changes are large and unreliable.")
    elif s.from_date and s.to_date and s.from_date[:7] == s.to_date[:7]:
        y, m = int(s.from_date[:4]), int(s.from_date[5:7])
        py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
        a = (f"{py}-{pm:02d}-01", _month_end(py, pm))
        b = (s.from_date, s.to_date)
        label_a, label_b = fmt_month(py, pm), fmt_month(y, m)
    elif s.from_date and s.to_date and s.from_date[:4] == s.to_date[:4]:
        y = int(s.from_date[:4])
        end_month = last.month if y == last.year else int(s.to_date[5:7])
        start_month = int(s.from_date[5:7])
        b = (f"{y}-{start_month:02d}-01", _month_end(y, end_month))
        a = (f"{y - 1}-{start_month:02d}-01", _month_end(y - 1, end_month))
        label_b = (
            f"{calendar.month_abbr[start_month]}–{calendar.month_abbr[end_month]} {y}" if (start_month, end_month) != (1, 12) else str(y)
        )
        label_a = (
            f"{calendar.month_abbr[start_month]}–{calendar.month_abbr[end_month]} {y - 1}"
            if (start_month, end_month) != (1, 12)
            else str(y - 1)
        )
        if y == last.year:
            notes.append(f"{y} data ends in {last:%B}, so both periods cover the same months.")
        if y - 1 < first.year or (y - 1 == first.year):
            notes.append(f"{y - 1} has very few orders in the data, so percentage changes are large and unreliable.")
    else:
        # Default: the latest six full months vs the same months a year earlier.
        end_y, end_m = last.year, last.month
        start_m = end_m - 5
        b = (f"{end_y}-{start_m:02d}-01", _month_end(end_y, end_m))
        a = (f"{end_y - 1}-{start_m:02d}-01", _month_end(end_y - 1, end_m))
        label_b = f"{calendar.month_abbr[start_m]}–{calendar.month_abbr[end_m]} {end_y}"
        label_a = f"{calendar.month_abbr[start_m]}–{calendar.month_abbr[end_m]} {end_y - 1}"
        notes.append("No period was named, so the latest six months are compared with the same months a year earlier.")
    args = {"metric": s.metric or "revenue", "by": s.dimension or "category", "a_from": a[0], "a_to": a[1], "b_from": b[0], "b_to": b[1]}
    args.update({k: v for k, v in _filters(s).items() if k in {"state", "states", "seller_state", "categories"}})
    if s.polarity in {"high", "low"} and args["by"] != "none":
        args["sort_order"] = "desc" if s.polarity == "high" else "asc"
    s.period_label = None
    return Plan(
        "compare_periods",
        args,
        "comparison",
        f"{METRICS[args['metric']].label}: {label_b} vs {label_a}",
        s,
        notes,
        meta={"labels": {"a": label_a, "b": label_b}},
    )
