"""BC-01 to BC-13 (docs/rules.md) and the worked examples from the rulebook."""
from conftest import doc, rows
from gstiq.models import Line, Source, Tax
from gstiq.rules.blocked_credit import blocked_tax, screen_blocked

LEDGERS = {"staff welfare": {"itc_policy": "blocked", "clause": "17(5)(b)(i) food and beverages", "exception_evidence": ""},
           "canteen (factories act)": {"itc_policy": "blocked", "clause": "17(5)(b)(i)", "exception_evidence": "Factories Act s.46 canteen"}}


def test_bc01_books_flag_blocks_even_when_gstr2b_says_available():
    g = doc("2B", supplier="Rajdhani Caterers")
    b = doc(supplier="Rajdhani Caterers", eligibility="Ineligible - 17(5)")
    s = screen_blocked(b, g)
    assert s.is_blocked and "BC-01" in s.rules and g.itc_available


def test_bc02_ledger_master_policy_is_a_signal():
    s = screen_blocked(doc(ledger="Staff Welfare"), None, LEDGERS)
    assert "BC-02" in s.rules and s.status == "PROBABLE_BLOCKED"


def test_bc03_hsn_sac_signal():
    b = doc(lines=[Line(18, 10000, Tax(0, 900, 900), Source("t", "s", 1), hsn="996331")])
    s = screen_blocked(b)
    assert "BC-03" in s.rules and "food" in s.clause


def test_bc04_supplier_keyword_alone_never_blocks():
    s = screen_blocked(doc(supplier="City Fitness Club"))
    assert s.status == "PROBABLE_BLOCKED" and "BC-04" in s.rules and not s.is_blocked


def test_bc05_exception_with_evidence_is_not_blocked():
    s = screen_blocked(doc(ledger="Canteen (Factories Act)", supplier="Plant Canteen Caterers"), None, LEDGERS)
    assert s.status == "EXCEPTION" and "BC-05" in s.rules and "Factories Act" in s.exception


def test_bc06_signal_without_books_flag_is_probable():
    s = screen_blocked(doc(supplier="Metro Fleet Cabs", eligibility=""))
    assert s.status == "PROBABLE_BLOCKED" and "BC-06" in s.rules


def test_bc07_books_eligible_vs_two_signals_is_a_conflict():
    s = screen_blocked(doc(supplier="Rajdhani Caterers", ledger="Staff Welfare", eligibility="Input Services"))
    assert s.status == "CONFLICT" and "BC-07" in s.rules


def test_bc08_mixed_invoice_blocks_only_the_flagged_lines():
    room = Line(5, 10000, Tax(0, 250, 250), Source("t", "s", 1), eligibility="Input Services", ledger="Travel & Stay")
    food = Line(5, 4000, Tax(0, 100, 100), Source("t", "s", 2), eligibility="Ineligible - 17(5)", ledger="Staff Welfare")
    b = doc(supplier="Coorg Resort", lines=[room, food])
    s = screen_blocked(b)
    assert s.is_blocked and "BC-08" in s.rules
    assert blocked_tax(s, b.tax).total == 200


def test_bc09_construction_signal_needs_asset_register():
    s = screen_blocked(doc(ledger="Leasehold Improvements (Capital)", supplier="Urban Interiors & Works", eligibility="Capital Goods"))
    assert "BC-09" in s.rules and s.needs_review


def test_bc10_personal_consumption():
    s = screen_blocked(doc(ledger="Director personal expenses", eligibility="Ineligible - 17(5)"))
    assert s.is_blocked and "BC-10" in s.rules


def test_bc11_gifts():
    s = screen_blocked(doc(supplier="Festive Gifts & Hampers", eligibility="Ineligible - 17(5)"))
    assert s.is_blocked and "BC-11" in s.rules


def test_bc12_rcm_on_blocked_service_keeps_the_liability():
    s = screen_blocked(doc(supplier="Metro Fleet Cabs", rcm=True, eligibility="Ineligible - 17(5)"))
    assert s.is_blocked and "BC-12" in s.rules


def test_bc13_books_flag_without_other_evidence_stays_blocked():
    s = screen_blocked(doc(supplier="Vidya School Supplies", ledger="Purchase - Goods", eligibility="Ineligible - 17(5)"))
    assert s.is_blocked and "BC-13" in s.rules


def test_reviewer_can_confirm_or_clear_a_signal():
    b = doc(supplier="City Fitness Club")
    assert screen_blocked(b, review="confirm").is_blocked
    assert screen_blocked(b, review="clear").status == "NOT_BLOCKED"


def test_plain_purchase_has_no_signal():
    assert screen_blocked(doc(supplier="Helix Laptops & Systems", ledger="IT Equipment (Capital)")).status == "NOT_BLOCKED"


# Worked examples (rulebook) on the sample data: all are ITC Availability = Yes in GSTR-2B.
def test_worked_examples_retail(retail):
    for d, clause in [("RC/25/044", "(b)(i)"), ("BMPL/SRV/0544", "(a)/(ab)"), ("PCB/MEM/0402", "(b)(ii)"),
                      ("FGH/25/1190", "(h)"), ("UIW/25/078", "(c)/(d)"), ("RC/26/021", "(b)(i)")]:
        r = rows(retail, d).iloc[0]
        assert r["ITC decision"] == "Blocked u/s 17(5)", d
        assert r["_g"].itc_available, d
        b = retail.blocked[retail.blocked["Doc no."] == d].iloc[0]
        assert clause in b["Section 17(5) clause"], (d, b["Section 17(5) clause"])
    csr = retail.blocked[retail.blocked["Doc no."] == "VSS/26/0042"].iloc[0]
    assert "BC-13" in csr["Rule IDs"]


def test_worked_examples_tech_amounts(tech):
    expected = {"SLGI/GMC/26/0193": 226800.0, "RC/26/066": 4400.0, "MFC/26/0907": 25560.0, "FGH/26/1504": 33300.0,
                "UIW/26/0211": 261000.0, "HLS/26-27/0802": 100800.0}
    got = dict(zip(tech.blocked["Doc no."], tech.blocked["Total"]))
    assert got == expected
    assert tech.summary.iloc[-1]["Blocked u/s 17(5)"] == sum(expected.values())
