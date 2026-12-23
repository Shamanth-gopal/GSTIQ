"""End-to-end run: read → match → screen → decide → summarise.

Each output row is one document in one month. A cross-period pair gives two rows (one per
month), an amendment gives its own row in the month it appears. Every row keeps its source
file, sheet and row numbers.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import RULE_VERSION, __version__
from .config import Organisation, Settings
from .matching import Link, match_documents, pair_key
from .models import Document, Tax
from .normalize import canon_doc, fy_start, itc_deadline, next_period, pan, period_label, return_due
from .readers import IngestReport, read_gstr2b, read_ledger_master, read_purchase_register, read_vendor_master
from .rules import classify_rcm, screen_blocked
from .rules.blocked_credit import blocked_tax
from .rules.status import ITC, MATCH

OWNER_ACTION = {
    "MISMATCH_VALUE": ("Vendor", "Ask the supplier for a credit note or amendment; claim the lower value meanwhile"),
    "MISMATCH_RATE": ("Vendor", "Confirm the correct HSN rate; get a revised invoice or correct the books"),
    "MISMATCH_TAX_HEAD": ("Vendor", "Supplier to amend the tax head (IGST vs CGST+SGST); hold the ITC until then"),
    "MISMATCH_GSTIN": ("Books", "Correct the supplier GSTIN in the vendor master and the voucher"),
    "MISMATCH_RCM": ("Books", "Reverse the forward-charge ITC entry; book the RCM liability and pay it in cash"),
    "MATCHED_DOCNO": ("Books", "Align the document number in the books with the supplier's invoice"),
    "MATCHED_CANDIDATE": ("Reviewer", "Confirm or reject the suggested match; then correct the document number in the books"),
    "MATCHED_DATE": ("Books", "Correct the supplier invoice date in the books"),
    "DUPLICATE": ("Books", "Reverse the duplicate voucher"),
    "HELD_NOT_IN_2B": ("Vendor", "Follow up with the supplier to report the invoice in GSTR-1; claim when it appears in GSTR-2B"),
    "HELD_NOT_BOOKED": ("Books", "Obtain the invoice, confirm receipt and book it; then claim"),
    "NOT_AVAILABLE_BOOKED": ("Books", "Reverse the ITC taken in the books; report in 4(D)(2)"),
    "NO_ITC_COMPOSITION": ("Books", "Reverse the ITC booked on a bill of supply; charge the tax to cost"),
    "NO_ITC_NO_INVOICE": ("Books", "Remove GST from the provision; claim only against the tax invoice"),
    "RCM_NOT_BOOKED": ("Books", "Book the reverse-charge liability, raise a self-invoice and pay it in cash"),
    "PROBABLE_BLOCKED": ("Reviewer", "Confirm or clear the Section 17(5) signal"),
    "CONFLICT": ("Reviewer", "Books say eligible but rules point to 17(5): confirm or clear"),
    "PRIOR_PERIOD": ("Tax", "Check the earlier GSTR-3B: claim only if not already claimed and still within Sec 16(4)"),
    "AMENDMENT_MISMATCH": ("Vendor", "Amended value still differs from the books: follow up"),
}


def case_id(d: Document) -> str:
    who = pan(d.gstin) or d.gstin or d.supplier.lower()
    num = canon_doc(d.original_doc or d.doc_no)
    return "GQ-" + hashlib.sha1(f"{who}|{num}|{'CN' if d.kind == 'CN' else 'D'}".encode()).hexdigest()[:6].upper()


@dataclass
class Result:
    org: Organisation
    detail: pd.DataFrame
    blocked: pd.DataFrame
    actions: pd.DataFrame
    carry: pd.DataFrame
    summary: pd.DataFrame
    reviews: pd.DataFrame
    ingest: list[IngestReport]
    run_id: str
    run_at: str
    periods: list[str] = field(default_factory=list)
    audit: list[dict] = field(default_factory=list)


class _Ctx:
    def __init__(self, s: Settings, vendors: dict, ledgers: dict, decisions: dict,
                 gstins_in_2b: set | None = None, months: int = 0):
        self.s, self.vendors, self.ledgers, self.decisions = s, vendors, ledgers, decisions
        self.gstins_in_2b, self.months = gstins_in_2b or set(), months


def _compare(g: Document, b: Document, link: Link, s: Settings) -> tuple[str, list[str]]:
    notes = []
    dt = abs(g.taxable - b.taxable)
    dh = g.tax.max_head_diff(b.tax)
    if g.rcm != b.rcm:
        return "MISMATCH_RCM", [f"GSTR-2B RCM = {'Y' if g.rcm else 'N'}, books RCM = {'Y' if b.rcm else 'N'}"]
    if (g.tax.is_intra and b.tax.is_inter) or (g.tax.is_inter and b.tax.is_intra):
        return "MISMATCH_TAX_HEAD", [f"GSTR-2B {'CGST+SGST' if g.tax.is_intra else 'IGST'} vs books {'CGST+SGST' if b.tax.is_intra else 'IGST'}"]
    if g.rates != b.rates and g.kind != "BOE":
        return "MISMATCH_RATE", [f"Rate: GSTR-2B {'/'.join(f'{r:g}%' for r in g.rates)} vs books {'/'.join(f'{r:g}%' for r in b.rates)}"]
    if link.rule == "M-04":
        return "MISMATCH_GSTIN", [f"GSTIN in books {b.gstin} differs from GSTR-2B {g.gstin} (same PAN)"]
    if dt > s.tolerance_taxable or dh > s.tolerance_tax:
        return "MISMATCH_VALUE", [f"Taxable 2B − books ₹{g.taxable - b.taxable:+,.2f}; tax ₹{g.tax.total - b.tax.total:+,.2f}"]
    if link.rule == "M-03":
        return "MATCHED_CANDIDATE", [f"Document no. differs: 2B '{g.doc_no}' vs books '{b.doc_no}' (value-assisted, edit distance)"]
    if g.doc_date and b.doc_date and g.doc_date != b.doc_date:
        notes.append(f"Date: 2B {g.doc_date:%d-%m-%Y} vs books {b.doc_date:%d-%m-%Y}")
        return "MATCHED_DATE", notes
    if link.rule == "M-02":
        return "MATCHED_DOCNO", [f"Document no. format: 2B '{g.doc_no}' vs books '{b.doc_no}'"]
    if dt > 0.005 or dh > 0.005:
        return "MATCHED_TOLERANCE", [f"Within tolerance: taxable ₹{g.taxable - b.taxable:+,.2f}, tax ₹{g.tax.total - b.tax.total:+,.2f}"]
    return "MATCHED", notes


def _row(period, g: Document | None, b: Document | None, cid: str) -> dict:
    ref = g or b
    bt, gt = (b.tax if b else Tax()), (g.tax if g else Tax())
    return {
        "Month": period_label(period), "_period": period, "Case ID": cid,
        "Supplier": b.supplier if (b and g is not None and g.kind == "BOE") else ref.supplier,
        "GSTIN (GSTR-2B)": g.gstin if g else "", "GSTIN (books)": b.gstin if b else "",
        "Doc no. (GSTR-2B)": g.doc_no if g else "", "Doc no. (books)": b.doc_no if b else "",
        "Doc date (GSTR-2B)": g.doc_date if g else None, "Doc date (books)": b.doc_date if b else None,
        "Doc type": {"INV": "Invoice", "CN": "Credit note", "DN": "Debit note", "BOE": "Bill of entry", "ISD": "ISD credit"}[ref.kind if not (g and b) else g.kind],
        "GSTR-2B section": g.section if g else "", "GSTR-2B month": period_label(g.period) if g else "",
        "Voucher no.": b.voucher_no if b else "", "Voucher date": b.voucher_date if b else None,
        "Books month": period_label(b.period) if b else "",
        "Taxable (2B)": g.taxable if g else None, "Taxable (books)": b.taxable if b else None,
        "IGST (2B)": gt.igst if g else None, "CGST (2B)": gt.cgst if g else None, "SGST (2B)": gt.sgst if g else None, "Cess (2B)": gt.cess if g else None,
        "IGST (books)": bt.igst if b else None, "CGST (books)": bt.cgst if b else None, "SGST (books)": bt.sgst if b else None, "Cess (books)": bt.cess if b else None,
        "Tax difference 2B − books": round(gt.total - bt.total, 2) if (g and b) else None,
        "Source (GSTR-2B)": g.source_text() if g else "", "Source (books)": b.source_text() if b else "",
        "_sign": -1 if ref.kind == "CN" else 1, "_g": g, "_b": b,
    }


def _finish(row: dict, match: str, rule: str, itc: str, *, claim: Tax = Tax(), table: str = "", held: Tax = Tax(),
            blocked: Tax = Tax(), na: Tax = Tax(), reverse: Tax = Tax(), rcm_base: float = 0.0, rcm_tax: Tax = Tax(),
            rules: list[str] | None = None, evidence: list[str] | None = None, owner_key: str | None = None,
            note: str = "") -> dict:
    owner, action = OWNER_ACTION.get(owner_key or "", ("", ""))
    row.update({
        "Match result": MATCH[match], "_match": match, "Match rule": rule, "Cross-period / amendment note": note,
        "ITC decision": ITC[itc], "_itc": itc, "Rule IDs": ", ".join(dict.fromkeys(rules or [])),
        "Evidence": "; ".join(dict.fromkeys(e for e in (evidence or []) if e)),
        "ITC screened IGST": claim.igst, "ITC screened CGST": claim.cgst, "ITC screened SGST": claim.sgst, "ITC screened Cess": claim.cess,
        "GSTR-3B table": table, "ITC held": held.total, "ITC blocked": blocked.total, "ITC not available": na.total,
        "Credit-note reversal": reverse.total, "RCM taxable base": rcm_base, "RCM tax liability": rcm_tax.total,
        "_claim": claim, "_reverse": reverse, "_rcm_tax": rcm_tax, "_blocked": blocked, "_held": held,
        "Action": action, "Owner": owner, "Status": "Open" if owner else "Closed",
    })
    return row


def _decide_pair(link: Link, ctx: _Ctx) -> list[dict]:
    g, b, s = link.twob, link.book, ctx.s
    cid = case_id(g)
    match, notes = _compare(g, b, link, s)
    accepted = ctx.decisions.get(pair_key(g, b)) == "accept"
    if match == "MATCHED_CANDIDATE" and accepted:
        notes.append("Reviewer accepted the suggested match")
    rules = [link.rule] + (["M-05"] if link.rule == "M-03" else [])
    later = max(g.period, b.period)
    cross = g.period != b.period
    review = ctx.decisions.get(f"BLK|{cid}")
    screen = screen_blocked(b, g, ctx.ledgers, ctx.vendors.get(b.gstin), review)
    rcm = classify_rcm(g, b)
    ev = notes + screen.evidence + rcm.evidence
    rows = []

    out = _row(later, g, b, cid)
    barred = bool(g.doc_date) and return_due(later, s.return_due_day) > itc_deadline(g.doc_date)
    tax_min = g.tax.minimum(b.tax)
    owner = match if match in OWNER_ACTION and match != "MATCHED_CANDIDATE" else None
    if match == "MATCHED_CANDIDATE":
        owner = None if accepted else "MATCHED_CANDIDATE"

    if not g.itc_available:
        out = _finish(out, match, link.rule, "NOT_AVAILABLE", na=g.tax, table="4(D)(2)", rules=rules + ["E-02"],
                      evidence=[f"GSTR-2B ITC Availability = No: {g.itc_reason}"] + ev,
                      owner_key="NOT_AVAILABLE_BOOKED" if b.tax.total else None)
    elif barred:
        out = _finish(out, match, link.rule, "TIME_BARRED", na=g.tax, table="4(D)(2)", rules=rules + ["E-03"],
                      evidence=[f"Claim month {period_label(later)} return due {return_due(later, s.return_due_day):%d-%m-%Y} is after the Sec 16(4) limit {itc_deadline(g.doc_date):%d-%m-%Y}"] + ev,
                      owner_key="NOT_AVAILABLE_BOOKED")
    elif screen.is_blocked:
        blk = blocked_tax(screen, g.tax)
        ok = (g.tax - blk).minimum(b.tax - blocked_tax(screen, b.tax)).clip0()
        out = _finish(out, match, link.rule, "BLOCKED", claim=ok + blk, blocked=blk,
                      table=("4(A)(3), 3.1(d)" if rcm.is_rcm else "4(A)(5)") + " and 4(B)(1)", rules=rules + screen.rules + ["E-04"],
                      evidence=ev, rcm_base=rcm.base if rcm.is_rcm else 0.0, rcm_tax=rcm.liability if rcm.is_rcm else Tax(),
                      owner_key=owner)
        out["_blocked_screen"] = screen
    elif screen.needs_review:
        out = _finish(out, match, link.rule, "PROBABLE_BLOCKED" if screen.status == "PROBABLE_BLOCKED" else "CONFLICT",
                      held=tax_min, rules=rules + screen.rules, evidence=ev, owner_key=screen.status)
        out["_blocked_screen"] = screen
        out["_review_key"] = f"BLK|{cid}"
    elif match == "MISMATCH_TAX_HEAD":
        out = _finish(out, match, link.rule, "HELD_TAX_HEAD", held=g.tax, rules=rules + ["E-08"], evidence=ev, owner_key=owner)
    elif rcm.is_rcm:
        code = "RCM_FLAG" if rcm.issue == "BOOKS_FORWARD" else "RCM"
        out = _finish(out, match, link.rule, code, claim=rcm.liability, table=f"3.1(d) and {rcm.itc_table}",
                      rcm_base=rcm.base, rcm_tax=rcm.liability, rules=rules + ["R-01"], evidence=ev, owner_key=owner)
    elif g.kind == "CN":
        rev = Tax(*(max(getattr(g.tax, h), getattr(b.tax, h)) for h in ("igst", "cgst", "sgst", "cess")))
        out = _finish(out, match, link.rule, "CREDIT_NOTE", reverse=rev, table="4(B)(2)", rules=rules + ["E-13"],
                      evidence=ev + (["Reversed at the higher of GSTR-2B and books"] if g.tax.total != b.tax.total else []), owner_key=owner)
    elif g.kind == "BOE":
        out = _finish(out, match, link.rule, "IMPORT", claim=g.tax, table="4(A)(1)", rules=rules + ["E-16"],
                      evidence=ev + (["Bill of entry value governs; correct the books"] if match == "MISMATCH_VALUE" else []),
                      owner_key=owner if match != "MISMATCH_VALUE" else None)
        if match == "MISMATCH_VALUE":
            out["Owner"], out["Action"], out["Status"] = "Books", "Align the books to the bill of entry assessable value and IGST", "Open"
    elif match == "MATCHED_CANDIDATE" and not accepted:
        out = _finish(out, match, link.rule, "HELD_REVIEW", held=tax_min, rules=rules, evidence=ev, owner_key="MATCHED_CANDIDATE")
        out["_review_key"] = pair_key(g, b)
    else:
        held = (g.tax - tax_min).clip0()
        code = "ELIGIBLE_LOWER" if held.total > 0.005 or match in ("MISMATCH_VALUE", "MISMATCH_RATE") else "ELIGIBLE"
        prior = g.doc_date and g.doc_date < fy_start(later)
        out = _finish(out, match, link.rule, code, claim=tax_min, held=held, table="4(A)(5)",
                      rules=rules + (["E-07"] if match in ("MISMATCH_VALUE", "MISMATCH_RATE") else []), evidence=ev, owner_key=owner)
        if prior:
            out["Evidence"] += "; Earlier-year document: confirm it was not claimed before"

    if cross:
        early = min(g.period, b.period)
        first = _row(early, g if g.period == early else None, b if b.period == early else None, cid)
        side = "GSTR-2B" if g.period == early else "books"
        note = (f"In {side} in {period_label(early)}, the other side in {period_label(later)}; "
                f"ITC decided in {period_label(later)}")
        first = _finish(first, "CROSS_PERIOD", link.rule, "HELD_TIMING",
                        held=g.tax if g.period == early else b.tax, rules=rules + ["E-15"],
                        evidence=[f"Matched to {'books voucher ' + b.voucher_no if side == 'GSTR-2B' else 'GSTR-2B ' + period_label(g.period)}"],
                        note=note)
        first["Status"] = f"Resolved in {period_label(later)}"
        first["_inner_match"] = match
        out["_inner_match"] = match
        out["Cross-period / amendment note"] = note
        out["Match result"] = MATCH["CROSS_PERIOD"] + (f" ({MATCH[match].lower()})" if match != "MATCHED" else "")
        out["_match"] = "CROSS_PERIOD"
        out["Rule IDs"] = ", ".join(dict.fromkeys(out["Rule IDs"].split(", ") + ["E-15"]))
        rows.append(first)
    rows.append(out)
    return rows


def _decide_2b_only(g: Document, link: Link, ctx: _Ctx) -> dict:
    s, cid = ctx.s, case_id(g)
    row = _row(g.period, g, None, cid)
    barred = bool(g.doc_date) and return_due(g.period, s.return_due_day) > itc_deadline(g.doc_date)
    ev = list(link.notes)
    if not g.itc_available:
        return _finish(row, "TWOB_ONLY", "", "NOT_AVAILABLE", na=g.tax, table="4(D)(2)", rules=["E-02"],
                       evidence=[f"GSTR-2B ITC Availability = No: {g.itc_reason}"] + ev)
    if barred:
        return _finish(row, "TWOB_ONLY", "", "TIME_BARRED", na=g.tax, table="4(D)(2)", rules=["E-03"],
                       evidence=[f"Return due {return_due(g.period, s.return_due_day):%d-%m-%Y} is after the Sec 16(4) limit {itc_deadline(g.doc_date):%d-%m-%Y}"] + ev)
    if g.kind == "CN":
        r = _finish(row, "TWOB_ONLY", "", "CREDIT_NOTE", reverse=g.tax, table="4(B)(2)", rules=["E-13"],
                    evidence=["Credit note in GSTR-2B not recorded in books"] + ev)
        r["Owner"], r["Action"], r["Status"] = "Books", "Record the supplier credit note (Debit Note voucher)", "Open"
        return r
    if g.doc_date and g.doc_date < fy_start(g.period):
        return _finish(row, "TWOB_ONLY", "", "PRIOR_PERIOD", claim=g.tax, table="4(A)(5)", rules=["E-15", "E-03"],
                       evidence=[f"Document dated {g.doc_date:%d-%m-%Y}, before this financial year; usually booked in an earlier year",
                                 f"Sec 16(4) limit {itc_deadline(g.doc_date):%d-%m-%Y} not yet passed"] + ev, owner_key="PRIOR_PERIOD")
    if g.rcm:
        rcm = classify_rcm(g, None)
        r = _finish(row, "TWOB_ONLY", "", "RCM", claim=Tax(), table="3.1(d)", rcm_base=rcm.base, rcm_tax=rcm.liability,
                    held=g.tax, rules=["R-01", "E-10"], evidence=rcm.evidence + ev, owner_key="HELD_NOT_BOOKED")
        return r
    return _finish(row, "TWOB_ONLY", "", "HELD_NOT_BOOKED", held=g.tax, rules=["E-10"], evidence=ev, owner_key="HELD_NOT_BOOKED")


def _decide_books_only(b: Document, link: Link, ctx: _Ctx) -> dict:
    cid = case_id(b)
    row = _row(b.period, None, b, cid)
    vendor = ctx.vendors.get(b.gstin, {})
    if link.rule == "DUP":
        return _finish(row, "DUPLICATE", "DUP", "NO_ITC_DUPLICATE", rules=["E-09"], evidence=link.notes, owner_key="DUPLICATE")
    rcm = classify_rcm(None, b)
    if rcm.is_rcm:
        if rcm.issue == "NOT_BOOKED":
            return _finish(row, "BOOKS_ONLY", "", "RCM_NOT_BOOKED", claim=rcm.liability, table=f"3.1(d) and {rcm.itc_table}",
                           rcm_base=rcm.base, rcm_tax=rcm.liability, rules=["R-03"], evidence=rcm.evidence, owner_key="RCM_NOT_BOOKED")
        screen = screen_blocked(b, None, ctx.ledgers, vendor, ctx.decisions.get(f"BLK|{cid}"))
        blk = blocked_tax(screen, rcm.liability)
        r = _finish(row, "BOOKS_ONLY", "", "BLOCKED" if screen.is_blocked else "RCM", claim=rcm.liability, blocked=blk,
                    table=f"3.1(d) and {rcm.itc_table}" + (" and 4(B)(1)" if screen.is_blocked else ""),
                    rcm_base=rcm.base, rcm_tax=rcm.liability, rules=["R-01", "R-02"] + screen.rules,
                    evidence=[f"RCM category: {rcm.category}"] + rcm.evidence + screen.evidence)
        r["_rcm_books_only"] = True
        return r
    if vendor.get("composition"):
        return _finish(row, "BOOKS_ONLY", "", "NO_ITC_COMPOSITION", rules=["E-05"],
                       evidence=["Vendor master: composition taxpayer — bill of supply, no ITC",
                                 f"Books took ₹{b.tax.total:,.2f} as ITC"], owner_key="NO_ITC_COMPOSITION")
    if b.doc_no.startswith("PROV") or "provision" in (b.ledger + b.section).lower():
        return _finish(row, "BOOKS_ONLY", "", "NO_ITC_NO_INVOICE", rules=["E-01"],
                       evidence=["Provision / accrual booked with GST and no tax invoice (Sec 16(2)(a))"], owner_key="NO_ITC_NO_INVOICE")
    screen = screen_blocked(b, None, ctx.ledgers, vendor, ctx.decisions.get(f"BLK|{cid}"))
    ev = list(link.notes) + screen.evidence
    if screen.is_blocked:
        r = _finish(row, "BOOKS_ONLY", "", "BLOCKED", blocked=blocked_tax(screen, b.tax), rules=screen.rules + ["E-01"], evidence=ev)
        r["_blocked_screen"] = screen
        return r
    r = _finish(row, "BOOKS_ONLY", "", "HELD_NOT_IN_2B", held=b.tax, rules=["E-01"] + (screen.rules if screen.needs_review else []),
                evidence=ev + ([f"17(5) screening: {screen.status.replace('_', ' ').lower()}"] if screen.needs_review else []),
                owner_key="HELD_NOT_IN_2B")
    if b.gstin and b.gstin not in ctx.gstins_in_2b and ctx.months >= 3 and not vendor:
        r["Evidence"] = "; ".join(x for x in [r["Evidence"], f"E-05 signal: supplier GSTIN appears in none of the {ctx.months} "
                                  "uploaded GSTR-2B months — possible composition supplier or non-filer; check its registration type"] if x)
        r["Rule IDs"] += ", E-05"
        r["Owner"], r["Action"] = "Reviewer", "Check the supplier's registration type (composition?) before chasing it for GSTR-1"
    if screen.needs_review:
        r["_blocked_screen"] = screen
        r["_review_key"] = f"BLK|{cid}"
    return r


def _decide_amendment(link: Link, ctx: _Ctx) -> dict:
    """An amendment replaces the original GSTR-2B values. Only the change matters (E-14):
    - the GSTR-2B total moves by (amended − original);
    - the ITC already decided on the original is re-decided on the amended values, and only the
      difference is claimed, reversed or reclaimed in the amendment month."""
    a, b, orig = link.twob, link.book, link.original
    cid = case_id(a)
    row = _row(a.period, a, b, cid)
    note = link.notes[0] if link.notes else ""
    diff_2b = (a.tax - orig.tax) if orig else a.tax
    row["_amend_diff"] = diff_2b.scale(a.sign)
    if b is None:
        return _finish(row, "TWOB_ONLY", "M-06", "HELD_NOT_BOOKED", held=a.tax, rules=["M-06", "E-14"],
                       evidence=link.notes + ["Original document not found in books"], owner_key="HELD_NOT_BOOKED")
    ok = abs(a.taxable - b.taxable) <= ctx.s.tolerance_taxable and a.tax.max_head_diff(b.tax) <= ctx.s.tolerance_tax
    match = "AMENDMENT_RESOLVED" if ok else "AMENDMENT_MISMATCH"
    ev = [note, f"GSTR-2B tax changes by ₹{diff_2b.total * a.sign:+,.2f} against the original",
          "Amended values agree with books" if ok else "Amended values still differ from books"]
    owner = None if ok else "AMENDMENT_MISMATCH"
    if orig is None:
        return _finish(row, match, "M-06", "NO_IMPACT", rules=["M-06", "E-14"], evidence=ev + ["Original not in the uploaded months"],
                       owner_key=owner, note=note)
    heads = ("igst", "cgst", "sgst", "cess")
    if a.kind == "CN":
        # the original month reversed the higher of GSTR-2B and books; recompute on the amended values
        was = Tax(*(max(getattr(orig.tax, h), getattr(b.tax, h)) for h in heads))
        now = Tax(*(max(getattr(a.tax, h), getattr(b.tax, h)) for h in heads))
        delta = was - now                       # > 0: earlier month reversed too much
        if delta.total > 0.004:
            return _finish(row, match, "M-06", "RECLAIM", claim=delta, table="4(A)(5) and 4(D)(1)", rules=["M-06", "E-14", "E-13"],
                           evidence=ev + [f"Earlier month reversed ₹{was.total:,.2f}; correct reversal is ₹{now.total:,.2f}: reclaim ₹{delta.total:,.2f}"],
                           owner_key=owner, note=note)
        if delta.total < -0.004:
            return _finish(row, match, "M-06", "CREDIT_NOTE", reverse=delta.scale(-1), table="4(B)(2)", rules=["M-06", "E-14", "E-13"],
                           evidence=ev + [f"Amended credit note is larger: reverse a further ₹{-delta.total:,.2f}"], owner_key=owner, note=note)
    else:
        was, now = orig.tax.minimum(b.tax), a.tax.minimum(b.tax)
        delta = now - was
        if delta.total > 0.004:
            return _finish(row, match, "M-06", "ELIGIBLE", claim=delta, table="4(A)(5)", rules=["M-06", "E-14"],
                           evidence=ev + [f"Amendment raises the claimable ITC by ₹{delta.total:,.2f}"], owner_key=owner, note=note)
        if delta.total < -0.004:
            return _finish(row, match, "M-06", "CREDIT_NOTE", reverse=delta.scale(-1), table="4(B)(2)", rules=["M-06", "E-14"],
                           evidence=ev + [f"Amendment lowers the ITC already claimed: reverse ₹{-delta.total:,.2f}"], owner_key=owner, note=note)
    return _finish(row, match, "M-06", "NO_IMPACT", rules=["M-06", "E-14"],
                   evidence=ev + ["Earlier month already limited to the lower of GSTR-2B and books; no further ITC"],
                   owner_key=owner, note=note)


def _postprocess(df: pd.DataFrame) -> pd.DataFrame:
    """Mark earlier exceptions resolved by a later amendment of the same case (carry-forward identity, FR-11)."""
    for cid, grp in df.groupby("Case ID"):
        amends = grp[grp["_match"] == "AMENDMENT_RESOLVED"]
        if amends.empty:
            continue
        when = amends["_period"].min()
        idx = grp[(grp["_period"] < when) & (grp["Status"] == "Open")].index
        df.loc[idx, "Status"] = f"Resolved by amendment in {period_label(when)}"
    return df


def outcome(r: dict) -> str:
    """One headline finding per row, used to score against answer keys."""
    m, i = r["_match"], r["_itc"]
    if i in ("NOT_AVAILABLE", "TIME_BARRED"):
        return "ITC_NOT_AVAILABLE"
    if m == "DUPLICATE":
        return "DUPLICATE"
    if m == "CROSS_PERIOD":
        return "CROSS_PERIOD"
    if m.startswith("AMENDMENT"):
        return "AMENDMENT_RESOLVED" if m == "AMENDMENT_RESOLVED" else "MISMATCH_VALUE"
    if i == "BLOCKED" and m != "BOOKS_ONLY":
        return "BLOCKED"
    if m == "BOOKS_ONLY":
        if i in ("NO_ITC_COMPOSITION", "NO_ITC_NO_INVOICE"):
            return "BOOKS_ONLY_INELIGIBLE"
        if i == "RCM_NOT_BOOKED":
            return "RCM_NOT_BOOKED"
        if r.get("_rcm_books_only"):
            return "RCM_BOOKS_ONLY"
        return "BOOKS_ONLY"
    if m == "TWOB_ONLY":
        return "PRIOR_PERIOD" if i == "PRIOR_PERIOD" else "TWOB_ONLY"
    if i in ("RCM",) and m == "MATCHED":
        return "MATCHED_RCM"
    if m in ("MATCHED_DOCNO", "MATCHED_CANDIDATE"):
        return "MATCHED_DOCNO"
    if m == "MATCHED" and r["Doc type"] == "Bill of entry":
        return "MATCHED_IMPORT"
    return m


def _run_id(p1, p2, org: Organisation, decisions: dict) -> str:
    """Same inputs, settings, decisions and rule version give the same run ID (reproducibility)."""
    h = hashlib.sha1(RULE_VERSION.encode())
    for p in (p1, p2):
        h.update(Path(p).read_bytes() if not hasattr(p, "getvalue") else p.getvalue())
    h.update(repr(sorted(org.settings.__dict__.items())).encode() + repr(sorted(decisions.items())).encode())
    return h.hexdigest()[:10].upper()


class InputError(ValueError):
    """An input file could not be read, so a reconciliation would be meaningless."""


def run(gstr2b_path, pr_path, org: Organisation | None = None, *, vendor_master=None, ledger_master=None,
        decisions: dict | None = None, gstr2b_name: str | None = None, pr_name: str | None = None) -> Result:
    org = org or Organisation(org_id="adhoc", name="Ad-hoc run", gstin="")
    s = org.settings
    decisions = decisions or {}
    twob, rep_2b = read_gstr2b(gstr2b_path, gstr2b_name)
    books, rep_pr = read_purchase_register(pr_path, pr_name)
    if not books and rep_pr.issues:
        raise InputError(f"The purchase register could not be read ({rep_pr.file}): " + "; ".join(rep_pr.issues)
                         + ". Check the header names against the purchase register template.")
    if not twob and rep_2b.issues:
        raise InputError(f"The GSTR-2B file could not be read ({rep_2b.file}): " + "; ".join(rep_2b.issues))
    vendors = read_vendor_master(vendor_master if vendor_master is not None else org.path(org.vendor_master))
    ledgers = read_ledger_master(ledger_master if ledger_master is not None else org.path(org.ledger_master))
    ctx = _Ctx(s, vendors, ledgers, decisions, {d.gstin for d in twob if d.gstin}, len({d.period for d in twob}))

    rows: list[dict] = []
    for link in match_documents(twob, books, s, decisions):
        if link.rule == "M-06":
            rows.append(_decide_amendment(link, ctx))
        elif link.twob and link.book:
            rows.extend(_decide_pair(link, ctx))
        elif link.twob:
            rows.append(_decide_2b_only(link.twob, link, ctx))
        else:
            rows.append(_decide_books_only(link.book, link, ctx))
    for r in rows:
        r["Outcome"] = outcome(r)
    df = pd.DataFrame(rows).sort_values(["_period", "Supplier", "Doc no. (GSTR-2B)", "Doc no. (books)"], kind="stable").reset_index(drop=True)
    df = _postprocess(df)
    periods = sorted(df["_period"].unique())
    from .summaries import build_tables
    blocked, actions, carry, summary, reviews = build_tables(df, periods)
    return Result(org=org, detail=df, blocked=blocked, actions=actions, carry=carry, summary=summary, reviews=reviews,
                  ingest=[rep_2b, rep_pr], run_id=_run_id(gstr2b_path, pr_path, org, decisions), run_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
                  periods=periods)
