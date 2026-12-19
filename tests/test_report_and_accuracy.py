import io

import pytest
from openpyxl import load_workbook

from conftest import RETAIL, TECH, run_org
from gstiq.evaluation import score
from gstiq.report import SHEETS, write_workbook


@pytest.mark.parametrize("folder", [RETAIL, TECH], ids=["retail", "tech"])
def test_engine_reproduces_every_planted_case(folder):
    sc = score(run_org(folder).detail, folder / "answer_key.xlsx")
    assert sc.accuracy == 1.0, sc.misses.to_string()


def test_workbook_has_exactly_six_sheets_and_no_table4(tech):
    wb = load_workbook(io.BytesIO(write_workbook(tech)))
    assert wb.sheetnames == SHEETS
    assert "GSTR-3B Table 4" not in wb.sheetnames


def test_every_detail_row_is_traceable(tech, retail):
    for res in (tech, retail):
        d = res.detail
        assert ((d["Source (GSTR-2B)"] != "") | (d["Source (books)"] != "")).all()
        assert d["Source (books)"].str.contains("purchase_register.xlsx").sum() > 0


def test_runs_are_reproducible():
    a, b = run_org(TECH), run_org(TECH)
    assert a.run_id == b.run_id
    cols = ["Case ID", "Match result", "ITC decision", "ITC held", "ITC blocked"]
    assert a.detail[cols].equals(b.detail[cols])


def test_tolerance_is_configurable():
    from gstiq.config import Organisation
    org = Organisation.load(TECH)
    org.settings.tolerance_taxable = 0.0
    org.settings.tolerance_tax = 0.0
    from gstiq.pipeline import run
    res = run(TECH / "gstr2b.xlsx", TECH / "purchase_register.xlsx", org)
    r = res.detail[res.detail["Doc no. (GSTR-2B)"] == "POS/0488"].iloc[0]
    assert r["Match result"] == "Mismatch — value"
