"""Controlled vocabulary for match results and ITC decisions.

Matching and ITC are separate outputs (PRD principle): a document can be 'Matched' and
still 'Blocked u/s 17(5)'. ITC labels say 'screened', never 'eligible' outright.
"""

MATCH = {
    "MATCHED": "Matched",
    "MATCHED_TOLERANCE": "Matched within tolerance",
    "MATCHED_DOCNO": "Matched — document no. normalised",
    "MATCHED_CANDIDATE": "Probable match — review (value-assisted)",
    "MATCHED_DATE": "Matched — date difference",
    "CROSS_PERIOD": "Matched across periods",
    "AMENDMENT_RESOLVED": "Amendment — now agrees with books",
    "AMENDMENT_MISMATCH": "Amendment — still differs from books",
    "MISMATCH_VALUE": "Mismatch — value",
    "MISMATCH_RATE": "Mismatch — rate",
    "MISMATCH_TAX_HEAD": "Mismatch — tax head",
    "MISMATCH_GSTIN": "Mismatch — GSTIN (same PAN)",
    "MISMATCH_RCM": "Mismatch — RCM flag",
    "TWOB_ONLY": "In GSTR-2B only",
    "BOOKS_ONLY": "In books only",
    "DUPLICATE": "Duplicate in books",
}

ITC = {
    "ELIGIBLE": "Screened eligible",
    "ELIGIBLE_LOWER": "Screened eligible — lower of 2B and books",
    "IMPORT": "Screened eligible — IGST per bill of entry",
    "PRIOR_PERIOD": "Earlier-period document — claim if not already claimed",
    "CREDIT_NOTE": "Credit note — reduce ITC",
    "RCM": "RCM — pay tax in cash, then ITC",
    "RCM_FLAG": "RCM — books booked it as forward charge",
    "RCM_NOT_BOOKED": "RCM liability not booked",
    "HELD_NOT_IN_2B": "Held — not yet in GSTR-2B",
    "HELD_NOT_BOOKED": "Held — not booked / receipt not confirmed",
    "HELD_TIMING": "Held — claim in the later month",
    "HELD_REVIEW": "Held — pending reviewer decision",
    "HELD_TAX_HEAD": "Held — wrong tax head, supplier to amend",
    "BLOCKED": "Blocked u/s 17(5)",
    "PROBABLE_BLOCKED": "Probable blocked — review",
    "CONFLICT": "Books vs rule conflict — review",
    "NOT_AVAILABLE": "Not available per GSTR-2B",
    "TIME_BARRED": "Time-barred u/s 16(4)",
    "NO_ITC_COMPOSITION": "No ITC — composition supplier",
    "NO_ITC_NO_INVOICE": "No ITC — no tax invoice (provision)",
    "NO_ITC_DUPLICATE": "No ITC — duplicate voucher",
    "NO_IMPACT": "No further ITC impact (amendment)",
    "RECLAIM": "Reclaim — excess credit-note reversal (4(D)(1))",
}

# Outcome codes used to score against answer keys: the single most important finding per row.
OUTCOMES = {
    "MATCHED", "MATCHED_TOLERANCE", "MATCHED_DOCNO", "MATCHED_DATE", "MATCHED_RCM", "MATCHED_IMPORT",
    "CROSS_PERIOD", "AMENDMENT_RESOLVED", "MISMATCH_VALUE", "MISMATCH_RATE", "MISMATCH_TAX_HEAD",
    "MISMATCH_GSTIN", "MISMATCH_RCM", "BLOCKED", "ITC_NOT_AVAILABLE", "TWOB_ONLY", "PRIOR_PERIOD",
    "BOOKS_ONLY", "BOOKS_ONLY_INELIGIBLE", "DUPLICATE", "RCM_BOOKS_ONLY", "RCM_NOT_BOOKED",
}
