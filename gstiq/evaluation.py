"""Score a run against an answer key (FR-15). Answer keys ship with the synthetic samples."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import pandas as pd
from openpyxl import load_workbook

from .normalize import canon_doc, label_to_period


def expected_outcome(status: str) -> str:
    s = status.strip()
    table = [
        ("Matched within tolerance", "MATCHED_TOLERANCE"), ("Probable match", "MATCHED_DOCNO"),
        ("Matched — date difference", "MATCHED_DATE"), ("Matched — RCM", "MATCHED_RCM"),
        ("Matched — blocked ITC", "BLOCKED"), ("Matched — ITC not available", "ITC_NOT_AVAILABLE"),
        ("Matched — import", "MATCHED_IMPORT"), ("Mismatch — RCM", "MISMATCH_RCM"),
        ("Mismatch — rate", "MISMATCH_RATE"), ("Mismatch — tax head", "MISMATCH_TAX_HEAD"),
        ("Mismatch — GSTIN", "MISMATCH_GSTIN"), ("Mismatch —", "MISMATCH_VALUE"),
        ("In books only — ITC not allowed", "BOOKS_ONLY_INELIGIBLE"), ("In books only — matches", "CROSS_PERIOD"),
        ("In books only", "BOOKS_ONLY"), ("In 2B only — matches", "CROSS_PERIOD"), ("In 2B only — booked in", "CROSS_PERIOD"),
        ("In 2B only — prior", "PRIOR_PERIOD"), ("In 2B only — ITC not available", "ITC_NOT_AVAILABLE"),
        ("In 2B only", "TWOB_ONLY"), ("Duplicate", "DUPLICATE"), ("Amendment", "AMENDMENT_RESOLVED"),
        ("RCM liability not booked", "RCM_NOT_BOOKED"), ("RCM —", "RCM_BOOKS_ONLY"), ("Matched", "MATCHED"),
    ]
    for prefix, code in table:
        if s.startswith(prefix):
            return code
    return "UNKNOWN"


@dataclass
class Score:
    expected: int
    correct: int
    misses: pd.DataFrame

    @property
    def accuracy(self) -> float:
        return self.correct / self.expected if self.expected else 0.0


def load_answer_key(path) -> pd.DataFrame:
    ws = load_workbook(path, data_only=True)["Expected Reconciliation"]
    rows = list(ws.iter_rows(min_row=3, values_only=True))
    df = pd.DataFrame(rows[1:], columns=rows[0]).dropna(subset=["Case ID"])
    status_col = next(c for c in df.columns if str(c).startswith("Expected status"))
    df["_period"] = df["Period"].map(label_to_period)
    df["_doc"] = df["Invoice / Note No (correct)"].map(canon_doc)
    final_col = next(c for c in df.columns if str(c).startswith("Status after"))
    df["_expected"] = [("CROSS_PERIOD" if expected_outcome(st) in ("BOOKS_ONLY", "TWOB_ONLY") and "across periods" in str(fin).lower()
                        else expected_outcome(st)) for st, fin in zip(df[status_col], df[final_col])]
    df["_status_text"] = df[status_col]
    return df


def score(detail: pd.DataFrame, answer_key_path) -> Score:
    """Compare outcomes per (month, normalised document number) as multisets, so duplicates and
    cross-period rows are counted once each."""
    key = load_answer_key(answer_key_path)
    det = detail.copy()
    det["_doc"] = [canon_doc(a or b) for a, b in zip(det["Doc no. (GSTR-2B)"], det["Doc no. (books)"])]
    got = {k: Counter(v) for k, v in det.groupby(["_period", "_doc"])["Outcome"]}
    correct, misses = 0, []
    for (p, d), grp in key.groupby(["_period", "_doc"]):
        exp = Counter(grp["_expected"])
        have = got.get((p, d), Counter())
        hit = sum((exp & have).values())
        correct += hit
        if hit < sum(exp.values()):
            for _, r in grp.iterrows():
                misses.append({"Month": r["Period"], "Case ID": r["Case ID"], "Document": r["Invoice / Note No (correct)"],
                               "Expected": r["_status_text"], "Expected code": r["_expected"],
                               "Engine": ", ".join(sorted(have.elements())) or "(no row)", "What's planted": r["What's planted"]})
    return Score(expected=len(key), correct=correct, misses=pd.DataFrame(misses))
