"""Stress tests on randomly generated organisations.

``stress_generator.py`` writes a GSTR-2B workbook in the portal layout, a purchase register and masters,
with clean invoices plus 21 planted case types (tolerance, number format, date, value, rate, tax head,
GSTIN, 2B-only, books-only, cross-period, duplicate, ITC not available, time-barred, blocked, credit note,
RCM, RCM mismatch, composition, import, multi-rate, fuzzy candidate). The expected outcome of every
document is known by construction; GSTIQ must produce exactly those outcomes, month by month.
"""
from collections import Counter

import pytest

from gstiq.config import Organisation
from gstiq.normalize import canon_doc
from gstiq.pipeline import run
from stress_generator import GstScenario


def _check(tmp_path, seed, messy=False, **kw):
    sc = GstScenario(seed, **kw)
    f = sc.write(tmp_path / f"s{seed}", messy=messy)
    res = run(f / "gstr2b.xlsx", f / "purchase_register.xlsx", Organisation.load(f))
    det = res.detail
    det["_doc"] = [canon_doc(a or b) for a, b in zip(det["Doc no. (GSTR-2B)"], det["Doc no. (books)"])]
    det["_mon"] = [f"{m[:3]}-{m[-2:]}" for m in det["Month"]]
    got = {k: Counter(v) for k, v in det.groupby(["_mon", "_doc"])["Outcome"]}
    exp = {(m, canon_doc(n)): Counter(c) for (m, n), c in sc.expected.items()}
    return exp, got, res


@pytest.mark.parametrize("seed,messy", [(1, False), (2, False), (11, False), (31, True)])
def test_random_organisation(tmp_path, seed, messy):
    exp, got, res = _check(tmp_path, seed, messy)
    wrong = {k: (dict(v), dict(got.get(k, {}))) for k, v in exp.items() if got.get(k) != v}
    assert not wrong
    assert set(got) == set(exp)


def test_itc_amounts(tmp_path):
    _, _, res = _check(tmp_path, 12)
    d = res.detail
    claim = d[["ITC screened IGST", "ITC screened CGST", "ITC screened SGST"]].fillna(0).sum(axis=1)
    tax2b = d[["IGST (2B)", "CGST (2B)", "SGST (2B)"]].fillna(0).sum(axis=1)
    taxbk = d[["IGST (books)", "CGST (books)", "SGST (books)"]].fillna(0).sum(axis=1)
    clean = (d.Outcome == "MATCHED") & (d["Doc type"] == "Invoice")
    assert (claim[clean] - tax2b[clean]).abs().max() < 0.01
    diff = d.Outcome.isin(["MISMATCH_VALUE", "MISMATCH_RATE"])
    assert (claim[diff] - [min(a, b) for a, b in zip(tax2b[diff], taxbk[diff])]).abs().max() < 0.01
    held = d.Outcome.isin(["ITC_NOT_AVAILABLE", "TWOB_ONLY", "BOOKS_ONLY", "BOOKS_ONLY_INELIGIBLE", "DUPLICATE", "MISMATCH_TAX_HEAD"])
    assert claim[held].abs().max() < 0.01
    blocked = d.Outcome == "BLOCKED"
    assert (d.loc[blocked, "ITC blocked"] - claim[blocked]).abs().max() < 0.01   # reported in 4(A), reversed in 4(B)(1)


def test_volume(tmp_path):
    exp, got, _ = _check(tmp_path, 41, n_suppliers=120, clean_per_month=100)
    assert sum(sum(c.values()) for c in exp.values()) > 600
    assert all(got.get(k) == v for k, v in exp.items())
