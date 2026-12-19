import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gstiq.config import Organisation  # noqa: E402
from gstiq.models import Document, Line, Source, Tax  # noqa: E402
from gstiq.pipeline import run  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
RETAIL, TECH = SAMPLES / "retail_fy2025_26", SAMPLES / "tech_apr_nov_2026"


def run_org(folder, **kw):
    return run(folder / "gstr2b.xlsx", folder / "purchase_register.xlsx", Organisation.load(folder), **kw)


@pytest.fixture(scope="session")
def retail():
    return run_org(RETAIL)


@pytest.fixture(scope="session")
def tech():
    return run_org(TECH)


def rows(result, doc, month=None):
    d = result.detail
    m = (d["Doc no. (GSTR-2B)"] == doc) | (d["Doc no. (books)"] == doc)
    if month:
        m &= d["Month"] == month
    return d[m]


def doc(side="BOOKS", period="2026-05", kind="INV", gstin="29AAGCN5566R1ZF", supplier="Test Supplier", doc_no="INV/001",
        doc_date=date(2026, 5, 10), taxable=10000.0, rate=18.0, intra=True, rcm=False, eligibility="Input Services",
        ledger="Office Expenses", lines=None, **kw):
    tax = Tax(0, taxable * rate / 200, taxable * rate / 200) if intra else Tax(taxable * rate / 100)
    ls = lines or [Line(rate=rate, taxable=taxable, tax=tax, source=Source("test.xlsx", "S", 1), eligibility=eligibility, ledger=ledger)]
    return Document(side=side, period=period, kind=kind, gstin=gstin, supplier=supplier, doc_no=doc_no, doc_date=doc_date,
                    lines=ls, rcm=rcm, eligibility=eligibility, ledger=ledger, voucher_no=kw.pop("voucher_no", "PUR/1"),
                    voucher_date=kw.pop("voucher_date", doc_date), section=kw.pop("section", "B2B" if side == "2B" else "Purchase"), **kw)
