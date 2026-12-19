"""Section 17(5) blocked-credit screening, rules BC-01 to BC-13 (see docs/rules.md).

GSTR-2B never flags blocked credit, so the evidence comes from the books and masters only.
A keyword alone never blocks: it makes the document a candidate for review.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..models import Document, Tax

BOOKS_FLAG = re.compile(r"ineligible|17\s*\(\s*5\s*\)|blocked", re.I)
BOOKS_ELIGIBLE = re.compile(r"^(inputs?|input services?|capital goods?|eligible)$", re.I)

# (clause, pattern) — matched against ledger, supplier name and description.
SIGNALS = [
    ("17(5)(b)(i) food and beverages / catering", r"cater|canteen|restaurant|\bfood\b|lunch|dinner|\bmeals?\b|snack|pantry|offsite|staff welfare|team party"),
    ("17(5)(b)(i) rent-a-cab / passenger vehicle hire", r"\bcabs?\b|fleet|rent-a-cab|taxi|employee transport"),
    ("17(5)(b)(i) life and health insurance", r"employee insurance|group health|mediclaim|health insurance|life insurance"),
    ("17(5)(b)(i) beauty and health services", r"salon|\bspa\b|beauty|cosmetic|clinic|hospital"),
    ("17(5)(a)/(ab) motor vehicle and its repair or insurance", r"motors?\b|car service|workshop|vehicle repair|car repair|vehicle insurance"),
    ("17(5)(b)(ii) club, health and fitness membership", r"\bclub\b|\bgym\b|fitness"),
    ("17(5)(b)(iii) leave travel", r"leave travel|\bltc\b|holiday package"),
    ("17(5)(c)/(d) construction of immovable property", r"construction|civil work|interior|fit-?out|renovation|building|leasehold improvement|capital work in progress|\bcwip\b"),
    ("17(5)(fa) CSR obligations", r"\bcsr\b|corporate social"),
    ("17(5)(g) personal consumption", r"\bpersonal\b"),
    ("17(5)(h) gifts, free samples, losses", r"\bgifts?\b|hamper|free sample|write-?off|written off|\bscrap\b|destroyed|stolen"),
]
HSN_SIGNALS = [("8703", "17(5)(a) motor vehicle"), ("9954", "17(5)(c)/(d) construction"), ("9963", "17(5)(b)(i) food and beverages (not room charges)"),
               ("9966", "17(5)(b)(i) vehicle hire"), ("9993", "17(5)(b)(i) health services"), ("9995", "17(5)(b)(ii) membership")]


@dataclass
class BlockedScreen:
    status: str = "NOT_BLOCKED"          # BLOCKED | PROBABLE_BLOCKED | CONFLICT | NOT_BLOCKED | EXCEPTION
    rules: list[str] = field(default_factory=list)
    clause: str = ""
    evidence: list[str] = field(default_factory=list)
    exception: str = "None tested"
    blocked_share: float = 1.0           # BC-08: share of the document's tax that is blocked

    @property
    def is_blocked(self) -> bool:
        return self.status == "BLOCKED"

    @property
    def needs_review(self) -> bool:
        return self.status in ("PROBABLE_BLOCKED", "CONFLICT")


def _signal_hits(text: str) -> list[str]:
    return [clause for clause, pat in SIGNALS if re.search(pat, text or "", re.I)]


def screen_blocked(book: Document | None, twob: Document | None = None, ledger_master: dict | None = None,
                   vendor: dict | None = None, review: str | None = None) -> BlockedScreen:
    """Screen one document. `review` is a reviewer decision: 'confirm' or 'clear' (FR-14)."""
    ledger_master = ledger_master or {}
    res = BlockedScreen()
    if book is None:                              # nothing to screen on: GSTR-2B carries no 17(5) evidence
        return res

    sources: dict[str, list[str]] = {}
    # BC-01 books flag, per line (BC-08 mixed invoices)
    flagged = [l for l in book.lines if BOOKS_FLAG.search(l.eligibility or "")]
    if not flagged and BOOKS_FLAG.search(book.eligibility or ""):
        flagged = list(book.lines)
    # BC-02 ledger (master policy first, then ledger name)
    lm = ledger_master.get((book.ledger or "").strip().lower(), {})
    if lm.get("itc_policy", "").startswith("block"):
        sources["BC-02"] = [lm.get("clause") or "ledger master policy: blocked"]
    else:
        hits = _signal_hits(book.ledger)
        if hits:
            sources["BC-02"] = hits
    # BC-03 HSN/SAC
    hs = [c for l in book.lines for p, c in HSN_SIGNALS if str(l.hsn).startswith(p)]
    if hs:
        sources["BC-03"] = hs
    # BC-04 supplier name and description
    text = " ".join([book.supplier] + [l.description for l in book.lines])
    hits = _signal_hits(text)
    if hits:
        sources["BC-04"] = hits

    clauses = [c for v in sources.values() for c in v]
    res.clause = clauses[0] if clauses else ""
    for rid, v in sources.items():
        res.evidence.append(f"{rid}: {', '.join(dict.fromkeys(v))}")

    if flagged:
        res.status, res.rules = "BLOCKED", ["BC-01"] + [r for r in sources]
        res.evidence.insert(0, f"BC-01: books ITC eligibility = '{flagged[0].eligibility or book.eligibility}'")
        if not sources:
            res.rules.append("BC-13")
            res.evidence.append("BC-13: books flag is the only evidence — kept blocked (conservative)")
            res.clause = res.clause or "Clause to confirm"
        if len(flagged) < len(book.lines):
            share = sum(l.tax.total for l in flagged) / (book.tax.total or 1)
            res.blocked_share = round(share, 6)
            res.rules.append("BC-08")
            res.evidence.append(f"BC-08: mixed invoice — {len(flagged)} of {len(book.lines)} lines blocked")
    elif sources:
        exc = lm.get("exception_evidence") or ("same line of business (vendor master)" if (vendor or {}).get("same_line_of_business") else "")
        if exc:
            res.status, res.rules, res.exception = "EXCEPTION", list(sources) + ["BC-05"], exc
        elif BOOKS_ELIGIBLE.match((book.eligibility or "").strip()) and len(sources) >= 2:
            res.status, res.rules = "CONFLICT", list(sources) + ["BC-07"]
            res.evidence.append("BC-07: books say eligible but two or more signals point to a blocked category")
        else:
            res.status, res.rules = "PROBABLE_BLOCKED", list(sources) + ["BC-06"]
        if any("(c)/(d)" in c for c in clauses):
            res.rules.append("BC-09")
            res.evidence.append("BC-09: construction / capital signal — needs asset register to test the plant and machinery exception")
        res.exception = res.exception if res.status == "EXCEPTION" else "No exception evidence on file"
    for c in clauses:
        if "(g)" in c and "BC-10" not in res.rules and res.status != "NOT_BLOCKED":
            res.rules.append("BC-10")
        if "(h)" in c and "BC-11" not in res.rules and res.status != "NOT_BLOCKED":
            res.rules.append("BC-11")
    if res.status in ("BLOCKED", "PROBABLE_BLOCKED", "CONFLICT") and (book.rcm or (twob and twob.rcm)):
        res.rules.append("BC-12")
        res.evidence.append("BC-12: reverse charge applies — tax is still payable in cash; only the ITC is blocked")

    if review == "confirm" and res.status in ("PROBABLE_BLOCKED", "CONFLICT"):
        res.status = "BLOCKED"
        res.evidence.append("Reviewer confirmed blocked")
    elif review == "clear" and res.status in ("PROBABLE_BLOCKED", "CONFLICT"):
        res.status = "NOT_BLOCKED"
        res.evidence.append("Reviewer cleared the signal")
    return res


def blocked_tax(screen: BlockedScreen, tax: Tax) -> Tax:
    return tax.scale(screen.blocked_share) if screen.is_blocked else Tax()
