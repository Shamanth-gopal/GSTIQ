# Changelog

## 0.4.0 — modular engine and demo
Rebuilt as a package (`gstiq/`) with a Streamlit demo, CLI, rulebook and 70+ tests. Scores 100% on both synthetic answer keys (291 planted findings).

Fixes the defects found in the 0.1 and 0.3 prototypes:
- Duplicate vouchers were deleted while loading; now kept and flagged.
- IMPG (imports) was not read; now matched on bill of entry number, claimed in 4(A)(1).
- Credit notes failed to match (sign, and Debit Note voucher type); now held as positive `CN` documents.
- Rows without a GSTIN (imports, unregistered suppliers) were dropped; now kept and screened for RCM.
- B2BA / CDNRA rows were treated as new documents, and the original month's mismatch disappeared; now linked, both kept, earlier row marked "Resolved by amendment".
- Books-only rows wrote book tax into the GSTR-2B columns; columns now separate.
- Month came from the invoice date; now from the voucher date, and cross-period matches are labelled.
- Leading zeros were not normalised; typo and wrong-GSTIN cases were not linked; multi-rate invoices were matched line by line.
- 17(5) screening skipped unmatched documents; RCM liability was never computed.
- Carry Forward double counted linked pairs.

New: separate match result and ITC decision; reviewer queue with audit log; organisation profiles; ledger and vendor masters; Section 16(4) check; six-sheet workbook with source traceability; reproducible run IDs.

## 0.3 — prototype
Amendment supersession, rate-mismatch check, candidate hints for typos. Regressed credit-note matching and dropped rows without a GSTIN.

## 0.1 — prototype
Single-script exact matcher with a six-sheet output.
