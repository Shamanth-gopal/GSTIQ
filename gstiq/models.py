"""Canonical data model shared by readers, matching and rules."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

HEADS = ("igst", "cgst", "sgst", "cess")


@dataclass
class Tax:
    igst: float = 0.0
    cgst: float = 0.0
    sgst: float = 0.0
    cess: float = 0.0

    @property
    def total(self) -> float:
        return round(self.igst + self.cgst + self.sgst + self.cess, 2)

    def __add__(self, o: "Tax") -> "Tax":
        return Tax(*(round(getattr(self, h) + getattr(o, h), 2) for h in HEADS))

    def __sub__(self, o: "Tax") -> "Tax":
        return Tax(*(round(getattr(self, h) - getattr(o, h), 2) for h in HEADS))

    def scale(self, k: float) -> "Tax":
        return Tax(*(round(getattr(self, h) * k, 2) for h in HEADS))

    def minimum(self, o: "Tax") -> "Tax":
        return Tax(*(min(getattr(self, h), getattr(o, h)) for h in HEADS))

    def clip0(self) -> "Tax":
        return Tax(*(max(0.0, getattr(self, h)) for h in HEADS))

    def max_head_diff(self, o: "Tax") -> float:
        return max(abs(getattr(self, h) - getattr(o, h)) for h in HEADS)

    @property
    def is_intra(self) -> bool:
        return (self.cgst or self.sgst) and not self.igst

    @property
    def is_inter(self) -> bool:
        return bool(self.igst) and not (self.cgst or self.sgst)


ZERO = Tax()


@dataclass
class Source:
    file: str
    sheet: str
    row: int

    def __str__(self) -> str:
        return f"{self.file}!{self.sheet}:{self.row}"


@dataclass
class Line:
    rate: float
    taxable: float
    tax: Tax
    source: Source
    hsn: str = ""
    description: str = ""
    eligibility: str = ""
    ledger: str = ""


@dataclass
class Document:
    """A document after line aggregation. Credit-note amounts are held as positive values."""

    side: str                 # "2B" or "BOOKS"
    period: str               # YYYY-MM: GSTR-2B tax period, or books voucher month
    kind: str                 # INV, CN, DN, BOE, ISD
    gstin: str
    supplier: str
    doc_no: str
    doc_date: date | None
    lines: list[Line] = field(default_factory=list)
    rcm: bool = False
    section: str = ""         # 2B tab (B2B, B2BA, B2B-CDNR, ...) or books voucher type
    # GSTR-2B only
    itc_available: bool = True
    itc_reason: str = ""
    pos: str = ""
    original_doc: str = ""
    original_date: date | None = None
    # Books only
    voucher_no: str = ""
    voucher_date: date | None = None
    eligibility: str = ""
    ledger: str = ""

    @property
    def taxable(self) -> float:
        return round(sum(l.taxable for l in self.lines), 2)

    @property
    def tax(self) -> Tax:
        t = Tax()
        for l in self.lines:
            t = t + l.tax
        return t

    @property
    def rates(self) -> tuple[float, ...]:
        return tuple(sorted({round(l.rate, 2) for l in self.lines}))

    @property
    def sources(self) -> list[Source]:
        return [l.source for l in self.lines]

    @property
    def is_amendment(self) -> bool:
        return self.section in ("B2BA", "B2B-CDNRA", "ECOA", "ISDA")

    @property
    def sign(self) -> int:
        return -1 if self.kind == "CN" else 1

    def source_text(self) -> str:
        if not self.lines:
            return ""
        s0 = self.lines[0].source
        rows = ",".join(str(l.source.row) for l in self.lines)
        return f"{s0.file} › {s0.sheet} › row {rows}"
