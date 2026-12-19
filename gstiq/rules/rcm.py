"""Reverse charge classification (R-rules in docs/rules.md).

RCM is recognised from source flags (GSTR-2B 'Supply attract reverse charge', books 'Reverse
Charge') and from transaction signals for documents that never reach GSTR-2B: imports of
services and supplies from unregistered persons. The taxable base, the liability by tax head
and the ITC table are kept separate.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..models import Document, Tax

CATEGORIES = [
    ("Import of services (IGST Act s.5(3))", r"import of services"),
    ("Legal services by an advocate", r"advocate|legal"),
    ("Director services (non-employee)", r"director|sitting fee"),
    ("Goods transport agency", r"\bgta\b|transport co|goods transport|freight"),
    ("Security services by a non-body-corporate", r"security"),
    ("Renting of property by an unregistered person", r"landlord|\brent\b"),
    ("Sponsorship", r"sponsor"),
]


@dataclass
class RcmInfo:
    is_rcm: bool = False
    category: str = ""
    base: float = 0.0
    liability: Tax = field(default_factory=Tax)
    itc_table: str = ""
    issue: str = ""            # '', 'NOT_BOOKED', 'BOOKS_FORWARD', 'BOOKS_ONLY_FLAG'
    evidence: list[str] = field(default_factory=list)


def _category(*texts: str) -> str:
    t = " ".join(x or "" for x in texts)
    for name, pat in CATEGORIES:
        if re.search(pat, t, re.I):
            return name
    return "Notified supply under reverse charge"


def classify_rcm(twob: Document | None, book: Document | None) -> RcmInfo:
    info = RcmInfo()
    flag_2b = bool(twob and twob.rcm)
    flag_bk = bool(book and book.rcm)
    ref = twob or book
    info.category = _category(book.ledger if book else "", ref.supplier if ref else "")
    import_svc = bool(book) and not book.gstin and re.search(r"import of services", book.ledger or "", re.I) is not None

    if flag_2b or flag_bk:
        info.is_rcm = True
        src = twob if flag_2b else book
        info.base, info.liability = src.taxable, src.tax
        info.evidence.append("R-01: reverse charge flag in " + " and ".join(x for x, f in (("GSTR-2B", flag_2b), ("books", flag_bk)) if f))
        if flag_2b and not flag_bk:
            info.issue = "BOOKS_FORWARD"
            info.evidence.append("R-04: supplier reported RCM = Y, books booked forward charge and took ITC")
        elif flag_bk and twob is not None and not flag_2b:
            info.issue = "BOOKS_ONLY_FLAG"
            info.evidence.append("R-04: books say RCM, supplier reported forward charge")
    elif import_svc:
        info.is_rcm = True
        info.base = book.taxable
        if book.tax.total == 0:
            rate = book.lines[0].rate or 18.0
            info.liability = Tax(igst=round(book.taxable * rate / 100, 2))
            info.issue = "NOT_BOOKED"
            info.evidence.append(f"R-03: import of services booked with no IGST — liability ₹{info.liability.total:,.2f} at {rate:g}% missing")
        else:
            info.liability = book.tax
    if info.is_rcm:
        info.itc_table = "4(A)(2)" if (import_svc or (book and not book.gstin and book.tax.is_inter and "Import" in info.category)) else "4(A)(3)"
        if book and not book.gstin and not twob:
            info.evidence.append("R-02: supplier has no GSTIN (import or unregistered) — never appears in GSTR-2B; self-invoice needed")
    return info
