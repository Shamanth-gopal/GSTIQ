"""Register formats found in the stress review (Dec 2026): ISO dates, Tally headers, unreadable files."""
import datetime as dt
from collections import Counter

import openpyxl
import pytest

from gstiq.config import Organisation
from gstiq.normalize import to_date
from gstiq.pipeline import InputError, run
from stress_generator import GstScenario


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    return GstScenario(51, plants=[]).write(tmp_path_factory.mktemp("fmt"))


def _variant(base, fn):
    wb = openpyxl.load_workbook(base / "purchase_register.xlsx")
    ws = wb.active
    fn(ws, [c.value for c in ws[4]])
    p = base / f"v{id(fn)}.xlsx"
    wb.save(p)
    return Counter(run(base / "gstr2b.xlsx", p, Organisation.load(base)).detail.Outcome)


def test_to_date_iso_is_year_first_and_others_day_first():
    assert to_date("2026-04-05") == dt.date(2026, 4, 5)
    assert to_date("2026-04-05 00:00:00") == dt.date(2026, 4, 5)
    assert to_date("2026/04/05") == dt.date(2026, 4, 5)
    assert to_date("05-04-2026") == dt.date(2026, 4, 5)
    assert to_date("05/04/2026") == dt.date(2026, 4, 5)


def test_iso_text_dates_keep_every_invoice_in_its_month(base):
    def iso(ws, head):
        for col in ("Voucher Date", "Supplier Invoice Date"):
            j = head.index(col) + 1
            for r in range(5, ws.max_row):
                v = ws.cell(row=r, column=j).value
                if v:
                    ws.cell(row=r, column=j, value=dt.datetime.strptime(v, "%d-%m-%Y").strftime("%Y-%m-%d"))
    assert set(_variant(base, iso)) == {"MATCHED"}


def test_tally_headers(base):
    names = {"Voucher Date": "Date", "Party Name": "Particulars", "Voucher No": "Voucher No.", "Supplier Invoice No": "Supplier Invoice No."}

    def tally(ws, head):
        for c in ws[4]:
            c.value = names.get(c.value, c.value)
    assert set(_variant(base, tally)) == {"MATCHED"}


def test_unreadable_register_stops_the_run(base):
    def broken(ws, head):
        ws.cell(row=4, column=head.index("Taxable Value") + 1, value="Something else")
    with pytest.raises(InputError, match="purchase register could not be read"):
        _variant(base, broken)
