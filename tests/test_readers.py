from openpyxl import Workbook

from conftest import RETAIL, TECH
from gstiq.readers import read_gstr2b, read_purchase_register


def test_gstr2b_reads_every_section_including_imports_and_amendments():
    docs, rep = read_gstr2b(TECH / "gstr2b.xlsx")
    sections = {d.section for d in docs}
    assert {"B2B", "B2BA", "B2B-CDNR", "B2B-CDNRA", "IMPG"} <= sections
    boe = [d for d in docs if d.kind == "BOE"]
    assert len(boe) == 2 and all(d.gstin == "" and d.tax.igst > 0 for d in boe)
    b2ba = next(d for d in docs if d.section == "B2BA")
    assert b2ba.original_doc == "SDC/INV/08901" and b2ba.original_date is not None


def test_gstr2b_multirate_lines_become_one_document():
    docs, _ = read_gstr2b(RETAIL / "gstr2b.xlsx")
    d = next(x for x in docs if x.doc_no == "DHM/2506/31")
    assert len(d.lines) == 2 and d.rates == (12.0, 18.0)


def test_purchase_register_excludes_and_discloses_totals_row():
    docs, rep = read_purchase_register(TECH / "purchase_register.xlsx")
    assert [e["reason"] for e in rep.excluded_rows] == ["totals row"]
    assert rep.documents == len(docs) == 117


def test_purchase_register_keeps_rows_without_gstin():
    docs, _ = read_purchase_register(TECH / "purchase_register.xlsx")
    no_gstin = {d.supplier for d in docs if not d.gstin}
    assert "Lumen Analytics Inc (USA)" in no_gstin and "Formosa Compute Co Ltd (Taiwan)" in no_gstin
    assert "K Venkatesh (Landlord, unregistered)" in no_gstin


def test_debit_note_voucher_with_negative_values_is_a_supplier_credit_note():
    docs, _ = read_purchase_register(RETAIL / "purchase_register.xlsx")
    cn = next(d for d in docs if d.doc_no == "SLT-CN-0004")
    assert cn.kind == "CN" and cn.taxable > 0 and cn.tax.total > 0


def test_purchase_register_headers_mapped_by_name_not_position(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.append(["Supplier Invoice No", "Taxable Value", "Party Name", "Voucher No", "Voucher Date", "CGST", "SGST", "IGST",
               "Party GSTIN", "Supplier Invoice Date", "GST Rate %"])
    ws.append(["A/1", 1000, "X Ltd", "V1", "01-05-2026", 90, 90, 0, "29AAGCN5566R1ZF", "01-05-2026", 18])
    ws.append(["Total", 1000, None, None, None, 90, 90, 0, None, None, None])
    p = tmp_path / "pr.xlsx"
    wb.save(p)
    docs, rep = read_purchase_register(p)
    assert len(docs) == 1 and docs[0].doc_no == "A/1" and docs[0].tax.cgst == 90 and docs[0].period == "2026-05"
    assert len(rep.excluded_rows) == 1


def test_purchase_register_reports_missing_mandatory_columns(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.append(["Party Name", "Taxable Value", "CGST", "SGST", "IGST", "GST Rate %"])
    p = tmp_path / "bad.xlsx"
    wb.save(p)
    docs, rep = read_purchase_register(p)
    assert docs == [] and rep.issues
