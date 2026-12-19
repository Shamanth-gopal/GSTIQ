"""Document matching (FR-03 to FR-07).

Stages, applied in order to documents not yet matched; every source document is used at most once:

  M-01  exact        supplier GSTIN + document number as written                 auto
  M-02  normalised   GSTIN + number without separators, case or leading zeros    auto, when unique and
                                                                                  corroborated by date or value
  M-04  PAN          same PAN, different GSTIN, same normalised number + value   link as a GSTIN exception
  M-03  value        same GSTIN, date within the window, taxable and tax within   candidate for review
                     tolerance, number within M-05 edit distance
  M-06  amendment    B2BA / CDNRA linked to the books entry of the original       auto

Matching runs across every uploaded month. Whether the two sides sit in different months is
labelled later (cross-period), never hidden.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .config import Settings
from .models import Document
from .normalize import canon_doc, edit_distance, pan, raw_doc


@dataclass
class Link:
    twob: Document | None
    book: Document | None
    rule: str = ""                 # M-01 ... M-06, DUP
    confidence: str = "auto"       # auto | review
    duplicate_of: Document | None = None
    original: Document | None = None     # M-06: the GSTR-2B document an amendment replaces
    notes: list[str] = field(default_factory=list)


def _values_close(a: Document, b: Document, s: Settings) -> bool:
    return abs(a.taxable - b.taxable) <= s.tolerance_taxable and a.tax.max_head_diff(b.tax) <= s.tolerance_tax


def _ident(d: Document) -> tuple[str, str]:
    return (pan(d.gstin) or d.gstin or d.supplier.lower(), canon_doc(d.doc_no))


def find_duplicates(books: list[Document]) -> tuple[list[Document], list[Link]]:
    """Same supplier (PAN) + same normalised number + same kind on more than one voucher.

    Split-rate lines on one voucher were aggregated by the reader. If a document's rate lines
    sit on separate vouchers (same date, different rates), they are merged as one document,
    never flagged as duplicates (FR-07)."""
    groups: dict[tuple, list[Document]] = defaultdict(list)
    for b in books:
        groups[(*_ident(b), b.kind)].append(b)
    primary, dups = [], []
    for docs in groups.values():
        docs = sorted(docs, key=lambda d: (d.voucher_date, d.voucher_no))
        head = docs[0]
        for d in docs[1:]:
            if d.doc_date == head.doc_date and not (set(d.rates) & set(head.rates)):
                head.lines.extend(d.lines)
                head.voucher_no = f"{head.voucher_no}+{d.voucher_no}"
                continue
            dups.append(Link(None, d, rule="DUP", duplicate_of=head,
                             notes=[f"Same document already booked in voucher {head.voucher_no} dated {head.voucher_date:%d-%m-%Y}"]))
        primary.append(head)
    return primary, dups


def match_documents(twob: list[Document], books: list[Document], s: Settings,
                    decisions: dict | None = None) -> list[Link]:
    """Return one Link per document: pairs, 2B-only, books-only, duplicates and amendments.
    `decisions` maps a pair key to 'reject' for candidates a reviewer rejected (FR-14)."""
    decisions = decisions or {}
    base = [d for d in twob if not d.is_amendment]
    amendments = [d for d in twob if d.is_amendment]
    primary, links = find_duplicates(books)

    free_books = set(range(len(primary)))
    pairs: dict[int, Link] = {}

    def index(keyf):
        ix = defaultdict(list)
        for j in free_books:
            ix[keyf(primary[j])].append(j)
        return ix

    def run(stage, keyf_2b, keyf_bk, accept, confidence="auto"):
        ix = index(keyf_bk)
        for i, g in enumerate(base):
            if i in pairs:
                continue
            cands = [j for j in ix.get(keyf_2b(g), []) if j in free_books and accept(g, primary[j])]
            if len(cands) != 1:
                if len(cands) > 1:
                    g_note = f"{stage}: {len(cands)} candidates — not matched, sent to review"
                    pairs.setdefault(-1 - i, Link(g, None, notes=[g_note]))
                continue
            j = cands[0]
            if decisions.get(pair_key(g, primary[j])) == "reject":
                continue
            pairs[i] = Link(g, primary[j], rule=stage, confidence=confidence)
            free_books.discard(j)

    run("M-01", lambda g: (g.gstin, raw_doc(g.doc_no)), lambda b: (b.gstin, raw_doc(b.doc_no)), lambda g, b: True)
    run("M-02", lambda g: (g.gstin, canon_doc(g.doc_no)), lambda b: (b.gstin, canon_doc(b.doc_no)),
        lambda g, b: g.doc_date == b.doc_date or _values_close(g, b, s))
    run("M-04", lambda g: (pan(g.gstin), canon_doc(g.doc_no)), lambda b: (pan(b.gstin), canon_doc(b.doc_no)),
        lambda g, b: bool(pan(g.gstin)) and g.gstin != b.gstin and _values_close(g, b, s))

    def m03(g, b):
        if not (g.doc_date and b.doc_date) or abs((g.doc_date - b.doc_date).days) > s.date_window_days:
            return False
        return _values_close(g, b, s) and edit_distance(canon_doc(g.doc_no), canon_doc(b.doc_no)) <= s.fuzzy_max_edits
    run("M-03", lambda g: g.gstin, lambda b: b.gstin, m03, confidence="review")

    for i, g in enumerate(base):
        if i in pairs:
            links.append(pairs[i])
        else:
            extra = pairs.get(-1 - i)
            links.append(Link(g, None, notes=extra.notes if extra else []))
    for j in sorted(free_books):
        links.append(Link(None, primary[j]))

    # M-06 amendments: link to the books entry of the original document (it may already be paired).
    by_orig = defaultdict(list)
    for b in primary:
        by_orig[(b.gstin, canon_doc(b.doc_no))].append(b)
    orig_2b = defaultdict(list)
    for g in base:
        orig_2b[(g.gstin, canon_doc(g.doc_no), g.kind)].append(g)
    for a in amendments:
        hit = by_orig.get((a.gstin, canon_doc(a.original_doc or a.doc_no)), [])
        prev = [g for g in orig_2b.get((a.gstin, canon_doc(a.original_doc or a.doc_no), a.kind), []) if g.period <= a.period]
        links.append(Link(a, hit[0] if hit else None, rule="M-06", original=prev[-1] if prev else None, notes=[f"Amends {a.original_doc} dated "
                     f"{a.original_date:%d-%m-%Y}" if a.original_date else f"Amends {a.original_doc}"]))
    return links


def pair_key(g: Document, b: Document) -> str:
    return f"{g.gstin}|{g.doc_no}|{b.voucher_no}"
