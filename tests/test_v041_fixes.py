"""0.4.1: GSTR-2B totals tie to the portal summary; amendments re-decide ITC; composition signal."""
import pytest
from openpyxl import load_workbook

from conftest import RETAIL, TECH, rows, run_org
from gstiq.normalize import label_to_period, period_label


def portal_totals(path):
    """Per month: ITC Available Part A − Part B, plus ITC not available, read from the GSTR-2B summary tabs."""
    wb = load_workbook(path, data_only=True)
    out = {}
    for name in wb.sheetnames:
        if not name.endswith(("ITC Available", "ITC not available")):
            continue
        month = period_label(label_to_period(name.split()[0]))
        part, total = None, 0.0
        for r in wb[name].iter_rows(min_row=5, values_only=True):
            if r[0] and str(r[0]).startswith("Part"):
                part = str(r[0])[5]
                continue
            if r[0] in ("I", "II", "III", "IV"):
                amt = sum(float(x or 0) for x in r[3:7])
                total += -amt if (part == "B" and name.endswith("Available")) else amt
        out[month] = out.get(month, 0.0) + total
    return out


@pytest.mark.parametrize("folder", [RETAIL, TECH], ids=["retail", "tech"])
def test_gstr2b_total_ties_to_portal_summary_every_month(folder):
    res = run_org(folder)
    portal = portal_totals(folder / "gstr2b.xlsx")
    body = res.summary[res.summary["Month"] != "Total"]
    for _, r in body.iterrows():
        assert abs(r["ITC as per GSTR-2B"] - portal[r["Month"]]) < 0.01, r["Month"]


def test_credit_note_amendment_reclaims_excess_reversal(retail, tech):
    r = rows(retail, "KP-CN-0019", "Dec-2025").iloc[0]
    assert r["ITC decision"].startswith("Reclaim") and r["GSTR-3B table"] == "4(A)(5) and 4(D)(1)"
    assert r["ITC screened CGST"] + r["ITC screened SGST"] == 50
    t = rows(tech, "SNF-CN-0009", "Oct-2026").iloc[0]
    assert t["ITC screened IGST"] == 1080 and t["GSTR-3B table"] == "4(A)(5) and 4(D)(1)"   # Sep reversed 4,320; correct 3,240


def test_invoice_amendment_has_no_double_claim(retail):
    may = rows(retail, "CF/0318", "May-2025").iloc[0]
    assert may["ITC decision"] == "No further ITC impact (amendment)" and "₹-200.00" in may["Evidence"]


def test_composition_signal_without_vendor_master():
    from gstiq.pipeline import run
    from gstiq.config import Organisation
    org = Organisation(org_id="t", name="t", gstin="")
    res = run(RETAIL / "gstr2b.xlsx", RETAIL / "purchase_register.xlsx", org)   # no vendor master
    r = rows(res, "AS/25/0061").iloc[0]
    assert r["Owner"] == "Reviewer" and "possible composition supplier" in r["Evidence"]
    # suppliers that do appear in GSTR-2B are never flagged
    others = res.detail[(res.detail["Match result"] == "In books only") & (res.detail["Doc no. (books)"] != "AS/25/0061")]
    assert not others["Evidence"].str.contains("possible composition").any()
