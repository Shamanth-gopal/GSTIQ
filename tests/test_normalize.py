from datetime import date

from gstiq.normalize import canon_doc, edit_distance, gstin_valid, itc_deadline, label_to_period, pan, return_due


def test_canon_doc_strips_separators_case_and_leading_zeros():
    assert canon_doc("SLT/26-27/0466") == canon_doc("SLT2627466") == "SLT2627466"
    assert canon_doc("ORN/0045") == canon_doc("orn/45")
    assert canon_doc("CF/0722") == canon_doc("CF/722")
    assert canon_doc("BPS-1203") != canon_doc("BPS-1230")


def test_edit_distance_counts_transposition_as_one():
    assert edit_distance("BPS1203", "BPS1230") == 1
    assert edit_distance("HLS26270681", "HLS26270618") == 1


def test_pan_and_gstin_check_digit():
    assert pan("29AAKCD5678F1Z5") == "AAKCD5678F"
    assert gstin_valid("29AAKCD5678F1Z5")
    assert not gstin_valid("29AAKCD5678F1Z6")


def test_periods_and_time_limit():
    assert label_to_period("Apr-26") == label_to_period("Apr-2026") == "2026-04"
    assert itc_deadline(date(2026, 3, 5)) == date(2026, 11, 30)
    assert itc_deadline(date(2025, 4, 1)) == date(2026, 11, 30)
    assert return_due("2026-10") == date(2026, 11, 20)
    assert return_due("2026-11") == date(2026, 12, 20)
