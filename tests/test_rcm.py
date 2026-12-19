from conftest import doc, rows
from gstiq.rules.rcm import classify_rcm


def test_import_of_services_without_igst_is_flagged_with_the_missing_liability(tech):
    r = rows(tech, "LA-2026-0702").iloc[0]
    assert r["ITC decision"] == "RCM liability not booked" and r["RCM tax liability"] == 115200
    assert r["GSTR-3B table"] == "3.1(d) and 4(A)(2)"


def test_books_only_rcm_from_unregistered_landlord_is_intra_state(tech):
    r = rows(tech, "KV/RENT/AUG26").iloc[0]
    assert r["CGST (books)"] == r["SGST (books)"] == 16200 and r["GSTR-3B table"] == "3.1(d) and 4(A)(3)"


def test_supplier_rcm_but_books_forward_charge(tech):
    r = rows(tech, "SSS/26/0381").iloc[0]
    assert r["Match result"] == "Mismatch — RCM flag" and r["ITC decision"] == "RCM — books booked it as forward charge"


def test_categories():
    info = classify_rcm(None, doc(gstin="", ledger="Director Sitting Fees", rcm=True))
    assert info.is_rcm and "Director" in info.category and info.itc_table == "4(A)(3)"
    imp = classify_rcm(None, doc(gstin="", ledger="Software Subscriptions (Import of Services)", rcm=True, intra=False))
    assert imp.itc_table == "4(A)(2)"
