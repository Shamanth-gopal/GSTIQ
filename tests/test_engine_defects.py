"""Defects found in GSTIQ prototypes v0.1 and v0.3, kept as permanent regressions."""
import pandas as pd
from conftest import rows


def test_eng01_duplicates_survive_loading(retail, tech):
    assert set(rows(retail, "VE/25/0122")["Match result"]) == {"Matched", "Duplicate in books"}
    assert list(rows(retail, "UT/25-26/207")["Match result"]).count("Duplicate in books") == 1
    assert list(rows(tech, "PUS/0644")["Match result"]).count("Duplicate in books") == 1


def test_eng02_imports_read_from_impg(tech):
    r = rows(tech, "6105527").iloc[0]
    assert r["GSTR-2B section"] == "IMPG" and r["ITC decision"] == "Screened eligible — IGST per bill of entry"
    assert r["GSTR-3B table"] == "4(A)(1)"


def test_eng03_credit_notes_match_despite_sign(retail, tech):
    for res, d in ((retail, "SLT-CN-0004"), (tech, "HLS-CN-0031")):
        r = rows(res, d).iloc[0]
        assert r["Match result"] == "Matched" and r["ITC decision"] == "Credit note — reduce ITC"


def test_eng04_amendments_are_not_new_documents(tech):
    assert not (tech.detail["Match result"] == "In GSTR-2B only").loc[tech.detail["GSTR-2B section"].isin(["B2BA", "B2B-CDNRA"])].any()


def test_eng05_books_only_rows_keep_their_own_columns(tech):
    r = rows(tech, "SDC/INV/09422").iloc[0]
    assert r["Match result"] == "In books only"
    assert r["IGST (books)"] > 0 and pd.isna(r["IGST (2B)"])


def test_eng06_month_comes_from_voucher_date(tech):
    r = rows(tech, "ORN/0072")
    assert set(r["Month"]) == {"Jul-2026", "Aug-2026"}
    assert r[r["Month"] == "Aug-2026"].iloc[0]["Books month"] == "Aug-2026"


def test_eng07_leading_zeros_normalised(retail):
    r = rows(retail, "CF/722").iloc[0]
    assert r["Match rule"] == "M-02" and r["Doc no. (books)"] == "CF/0722"


def test_eng08_rows_without_gstin_are_kept(tech):
    for d in ("LA-2026-0411", "SR/2026/018", "KV/RENT/AUG26", "RI/SF/2026-01"):
        assert len(rows(tech, d)) == 1, d


def test_eng09_multirate_matched_as_one_document(retail):
    r = rows(retail, "DHM/2602/14")
    assert len(r) == 1 and r.iloc[0]["Match result"] == "Matched"


def test_eng10_carry_forward_counts_each_case_once(retail, tech):
    for res in (retail, tech):
        assert res.carry["Case ID"].is_unique
