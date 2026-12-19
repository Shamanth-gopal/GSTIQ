from datetime import date

from conftest import doc
from gstiq.config import Settings
from gstiq.matching import find_duplicates, match_documents, pair_key
from gstiq.models import Line, Source, Tax

S = Settings()


def by_rule(links):
    return {l.rule: l for l in links if l.twob and l.book}


def test_m01_exact_then_m02_normalised():
    g1, g2 = doc("2B", doc_no="A/0001"), doc("2B", doc_no="ORN45", gstin="07AACCO8899F1ZV", intra=False)
    b1, b2 = doc(doc_no="A/0001", voucher_no="V1"), doc(doc_no="ORN/0045", gstin="07AACCO8899F1ZV", intra=False, voucher_no="V2")
    r = by_rule(match_documents([g1, g2], [b1, b2], S))
    assert r["M-01"].book is b1 and r["M-02"].book is b2


def test_m02_needs_corroboration():
    g = doc("2B", doc_no="ORN45", doc_date=date(2026, 5, 1), taxable=50000)
    b = doc(doc_no="ORN/0045", doc_date=date(2026, 5, 20), taxable=10000)
    assert not by_rule(match_documents([g], [b], S))


def test_m04_pan_fallback_links_as_gstin_exception():
    g = doc("2B", gstin="29AAQFG4455N1ZK")
    b = doc(gstin="29AAQFG4455N2ZJ")
    assert "M-04" in by_rule(match_documents([g], [b], S))


def test_m03_typo_is_a_review_candidate_and_can_be_rejected():
    g = doc("2B", doc_no="BPS-1203")
    b = doc(doc_no="BPS-1230")
    link = by_rule(match_documents([g], [b], S))["M-03"]
    assert link.confidence == "review"
    rejected = match_documents([g], [b], S, decisions={pair_key(g, b): "reject"})
    assert not by_rule(rejected)


def test_ambiguous_candidates_are_not_matched():
    g = doc("2B", doc_no="BPS-1203")
    b1, b2 = doc(doc_no="BPS-1230", voucher_no="V1"), doc(doc_no="BPS-1302", voucher_no="V2")
    links = match_documents([g], [b1, b2], S)
    assert not by_rule(links)


def test_one_to_one_matching():
    g = doc("2B", doc_no="X1")
    b1, b2 = doc(doc_no="X1", voucher_no="V1"), doc(doc_no="X1", voucher_no="V2", voucher_date=date(2026, 6, 2), period="2026-06")
    links = match_documents([g], [b1, b2], S)
    pairs = [l for l in links if l.twob and l.book]
    dups = [l for l in links if l.rule == "DUP"]
    assert len(pairs) == 1 and len(dups) == 1 and dups[0].book is b2


def test_split_rate_vouchers_are_merged_not_duplicates():
    a = doc(doc_no="M/1", voucher_no="V1", rate=12)
    b = doc(doc_no="M/1", voucher_no="V2", rate=18)
    primary, dups = find_duplicates([a, b])
    assert len(primary) == 1 and not dups and primary[0].rates == (12.0, 18.0)


def test_amendment_links_to_original_books_entry():
    orig = doc("2B", doc_no="CF/1", period="2026-04", taxable=88000)
    amend = doc("2B", doc_no="CF/1", period="2026-05", taxable=84000, section="B2BA", original_doc="CF/1")
    b = doc(doc_no="CF/1", taxable=84000, period="2026-04")
    links = match_documents([orig, amend], [b], S)
    am = [l for l in links if l.rule == "M-06"]
    assert len(am) == 1 and am[0].book is b
