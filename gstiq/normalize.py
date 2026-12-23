"""Identifier, date and period helpers."""
from __future__ import annotations

import calendar
import re
from datetime import date, datetime

import pandas as pd

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_CH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def raw_doc(v) -> str:
    """Document number as written, trimmed and upper-cased (M-01 key)."""
    return str(v or "").strip().upper()


def canon_doc(v) -> str:
    """Separators, case and leading zeros removed (M-02 key): 'SLT/26-27/0466' -> 'SLT2627466'."""
    tokens = re.findall(r"[A-Z]+|\d+", raw_doc(v))
    return "".join(t.lstrip("0") or "0" if t.isdigit() else t for t in tokens)


def pan(gstin: str) -> str:
    g = (gstin or "").strip().upper()
    return g[2:12] if len(g) == 15 else ""


def gstin_valid(g: str) -> bool:
    g = (g or "").strip().upper()
    if not GSTIN_RE.match(g):
        return False
    s = 0
    for i, c in enumerate(g[:14]):
        p = _CH.index(c) * (1 if i % 2 == 0 else 2)
        s += p // 36 + p % 36
    return _CH[(36 - s % 36) % 36] == g[14]


def edit_distance(a: str, b: str) -> int:
    """Optimal string alignment distance (counts a transposition as one edit)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def to_date(v) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    # ISO dates (2026-04-05, 2026/04/05, with or without a time) are year-first; everything else is
    # read day-first (Indian convention: 05-04-2026 is 5 April).
    yearfirst = bool(re.match(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}", s))
    x = pd.to_datetime(s, dayfirst=not yearfirst, yearfirst=yearfirst, errors="coerce")
    return None if pd.isna(x) else x.date()


def to_num(v) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", "").replace("₹", "").strip() or 0)
    except ValueError:
        return 0.0


def period_of(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def period_label(p: str) -> str:
    """'2026-04' -> 'Apr-2026'."""
    return f"{calendar.month_abbr[int(p[5:])]}-{p[:4]}"


def label_to_period(label: str) -> str:
    """'Apr-2026' or 'Apr-26' -> '2026-04'."""
    m, y = label.split("-")
    y = int(y) + (2000 if len(y) == 2 else 0)
    return f"{y:04d}-{list(calendar.month_abbr).index(m[:3].title()):02d}"


def next_period(p: str) -> str:
    y, m = int(p[:4]), int(p[5:])
    return f"{y + (m == 12):04d}-{(m % 12) + 1:02d}"


def fy_start(p: str) -> date:
    y, m = int(p[:4]), int(p[5:])
    return date(y if m >= 4 else y - 1, 4, 1)


def itc_deadline(doc_date: date) -> date:
    """Section 16(4): 30 November after the end of the document's financial year."""
    fy_end_year = doc_date.year + 1 if doc_date.month >= 4 else doc_date.year
    return date(fy_end_year, 11, 30)


def return_due(period: str, due_day: int = 20) -> date:
    n = next_period(period)
    return date(int(n[:4]), int(n[5:]), due_day)
