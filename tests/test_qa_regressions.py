"""The 16 QA defects found when reviewing the first agent output (PRD FR-15).

Each test names the defect and checks the equivalent planted case in the synthetic samples.
"""
from datetime import date

import pytest

from conftest import RETAIL, TECH, doc, rows, run_org
from gstiq.config import Settings
from gstiq.matching import pair_key
from gstiq.pipeline import _Ctx, _decide_2b_only
from gstiq.matching import Link


def one(result, d, month=None):
    r = rows(result, d, month)
    assert len(r) == 1, f"{d}: expected one row, got {len(r)}"
    return r.iloc[0]


def test_qa01_blocked_catering_not_passed_as_matched(retail, tech):
    assert one(retail, "RC/25/044")["ITC decision"] == "Blocked u/s 17(5)"
    assert one(tech, "RC/26/066")["ITC decision"] == "Blocked u/s 17(5)"


def test_qa02_second_blocked_catering_case(retail):
    r = one(retail, "RC/26/021")
    assert r["ITC decision"] == "Blocked u/s 17(5)" and r["GSTR-3B table"].endswith("4(B)(1)")


def test_qa03_itc_not_available_in_2b_but_claimed_in_books(retail, tech):
    for res, d in ((retail, "HMR/2025/2871"), (tech, "HMR/2026/3390")):
        r = one(res, d)
        assert r["ITC decision"] == "Not available per GSTR-2B" and r["GSTR-3B table"] == "4(D)(2)"
        assert r["Owner"] == "Books" and r["Status"] == "Open"


def test_qa04_wrong_state_code_gstin_linked_not_split(retail):
    r = one(retail, "VE/25/0139")
    assert r["Match rule"] == "M-04" and r["Match result"].startswith("Mismatch — GSTIN") and r["GSTIN (books)"].startswith("27")


def test_qa05_wrong_entity_code_gstin_linked_not_split(retail, tech):
    assert one(retail, "GH/0388")["Match rule"] == "M-04"
    assert one(tech, "GH/0702")["Match rule"] == "M-04"


def test_qa06_typo_is_linked_as_a_review_candidate():
    res = run_org(RETAIL)
    r = one(res, "BPS-0284")
    assert r["Doc no. (books)"] == "BPS-0248" and r["Match rule"] == "M-03"
    assert r["ITC decision"] == "Held — pending reviewer decision" and r["Owner"] == "Reviewer"
    key = res.reviews.iloc[0]["Review key"]
    accepted = run_org(RETAIL, decisions={key: "accept"})
    assert one(accepted, "BPS-0284")["ITC decision"].startswith("Screened eligible")


def test_qa07_b2ba_read_and_resolves_the_earlier_mismatch(retail):
    apr = one(retail, "CF/0318", "Apr-2025")
    may = one(retail, "CF/0318", "May-2025")
    assert apr["Match result"] == "Mismatch — value" and apr["Status"] == "Resolved by amendment in May-2025"
    assert may["Match result"].startswith("Amendment — now agrees") and may["GSTR-2B section"] == "B2BA"
    assert may["ITC screened IGST"] == 0  # no double count


@pytest.mark.parametrize("res_name,d", [("retail", "SC/2506/0055"), ("tech", "POS/0488")])
def test_qa08_09_rounding_within_tolerance(res_name, d, request):
    r = one(request.getfixturevalue(res_name), d)
    assert r["Match result"] == "Matched within tolerance" and r["Status"] == "Closed"


def test_qa10_composition_supplier_gets_no_itc(retail, tech):
    for res, d in ((retail, "AS/25/0061"), (tech, "ASP/26/0391")):
        r = one(res, d)
        assert r["ITC decision"] == "No ITC — composition supplier" and r["Owner"] == "Books"


def test_qa11_time_barred_invoice_in_4d2(retail, tech):
    assert one(retail, "KP-3204")["GSTR-3B table"] == "4(D)(2)"
    assert one(tech, "ATL/2603/104411")["GSTR-3B table"] == "4(D)(2)"
    # the engine checks Sec 16(4) itself, even if the portal had said 'Yes'
    g = doc("2B", period="2026-11", doc_date=date(2026, 3, 5), doc_no="T/1")
    r = _decide_2b_only(g, Link(g, None), _Ctx(Settings(), {}, {}, {}))
    assert r["_itc"] == "TIME_BARRED"
    g2 = doc("2B", period="2026-10", doc_date=date(2026, 2, 17), doc_no="T/2")
    assert _decide_2b_only(g2, Link(g2, None), _Ctx(Settings(), {}, {}, {}))["_itc"] == "PRIOR_PERIOD"


def test_qa12_totals_row_never_read_as_a_voucher(retail, tech):
    for res in (retail, tech):
        pr = res.ingest[1]
        assert [e["reason"] for e in pr.excluded_rows] == ["totals row"]
        assert not res.detail["Supplier"].isna().any()


def test_qa13_rcm_base_and_liability_are_separate(tech):
    r = one(tech, "KA/26/0077")
    assert r["RCM taxable base"] == 220000 and r["RCM tax liability"] == 39600
    tot = tech.summary.iloc[-1]
    assert tot["RCM taxable base"] != tot["RCM tax payable in cash"]


def test_qa14_cross_month_matches_are_labelled(retail):
    jul = one(retail, "ORN/0011", "Jul-2025")
    aug = one(retail, "ORN/0011", "Aug-2025")
    assert jul["Match result"].startswith("Matched across periods") and jul["ITC decision"].startswith("Held — claim in the later")
    assert aug["Match result"].startswith("Matched across periods") and aug["ITC screened IGST"] > 0


def test_qa15_rate_mismatch_labelled_explicitly(retail, tech):
    for res, d in ((retail, "BPS-0347"), (retail, "KP-3788"), (tech, "UT/26-27/144")):
        r = one(res, d)
        assert r["Match result"] == "Mismatch — rate", d
        assert "Rate:" in r["Evidence"]


def test_qa16_itc_figure_is_computed_and_ties_out(retail, tech):
    for res in (retail, tech):
        d, s = res.detail, res.summary
        body = s[s["Month"] != "Total"]
        assert abs(body["ITC screened (net)"].sum() - s.iloc[-1]["ITC screened (net)"]) < 0.01
        claim = sum(x.total for x in d["_claim"]) - d["ITC blocked"].sum() - d["Credit-note reversal"].sum()
        assert abs(claim - s.iloc[-1]["ITC screened (net)"]) < 0.01
        # blocked ITC is never part of the screened figure
        assert s.iloc[-1]["ITC screened (net)"] < s.iloc[-1]["ITC as per GSTR-2B"]
