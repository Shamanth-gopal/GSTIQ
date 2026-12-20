# Changelog

## 0.4.2 — common purchase register template
- New `templates/purchase_register_template.xlsx`, shared with TDSIQ: one layout carrying the GST and TDS fields, with Instructions and a worked Example (contract, professional fees, rent, a two-rate interstate invoice and a supplier credit note). Downloadable from the app's sidebar; guide in `docs/purchase-register-template.md`.
- 2 new tests check the template's headers and that its example reads cleanly (80 in all).

## 0.4.1 — tie-out and amendment fixes (rules 2026.12-r2)
Found by verifying a user run on the FY 2025-26 data:
- "ITC as per GSTR-2B" left out amendment differences, so it did not tie to the portal summary (₹150 off for FY 2025-26). Amendment rows now carry their difference against the original, and a test checks every month against the portal's ITC Available and ITC not available tabs.
- A CDNRA that reduced a credit note did not reclaim the excess reversed in the earlier month. Amendments now re-decide the ITC on the amended values and book only the difference (reclaim in 4(A)(5) and 4(D)(1), extra ITC, or a further reversal).
- New E-05 signal: with no vendor master, a books-only supplier absent from every uploaded GSTR-2B month goes to a reviewer as a possible composition supplier instead of being chased for GSTR-1.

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
