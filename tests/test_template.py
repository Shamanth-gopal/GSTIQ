"""The purchase register template shared with TDSIQ reads cleanly in GSTIQ."""
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "templates"))
from build_template import HEADERS, build  # noqa: E402

from gstiq.normalize import gstin_valid  # noqa: E402
from gstiq.readers.purchase_register import read_purchase_register  # noqa: E402


def test_committed_template_has_the_common_headers():
    wb = load_workbook(ROOT / "templates" / "purchase_register_template.xlsx")
    assert wb.sheetnames == ["Instructions", "Purchase Register", "Example"]
    assert [c.value for c in wb["Purchase Register"][1]] == HEADERS
    assert wb["Purchase Register"].max_row == 1          # ships empty


def test_template_example_reads_into_documents(tmp_path):
    docs, rep = read_purchase_register(build(tmp_path / "t.xlsx", filled=True))
    assert not rep.issues
    by = {d.voucher_no: d for d in docs}
    assert len(docs) == 5
    assert len(by["PUR/26-27/0004"].lines) == 2                       # two GST rates, one invoice
    assert by["PUR/26-27/0004"].lines[0].tax.igst == 25000
    assert by["DN/26-27/0001"].kind == "CN" and by["DN/26-27/0001"].lines[0].taxable == 12000
    assert all(gstin_valid(d.gstin) for d in docs)
