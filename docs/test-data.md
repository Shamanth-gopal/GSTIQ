# Synthetic test data and answer keys

All data in this repository is made up. Company names, GSTINs (valid check digits, fictional entities), invoice numbers and amounts are generated. **Never commit real GST returns, registers or vendor data.**

## Sample organisations

| Folder | Organisation | Period | GSTR-2B docs | Book vouchers | Planted findings |
|---|---|---|---|---|---|
| `data/samples/retail_fy2025_26` | Dummy Retail Pvt Ltd (Karnataka) | Apr 2025 – Mar 2026 | 157 | 156 | 165 |
| `data/samples/tech_apr_nov_2026` | Dummy Tech Solutions Pvt Ltd (Karnataka, IT services) | Apr – Nov 2026 | 114 | 117 | 126 |

Each folder is an organisation workspace: `org.json`, `gstr2b.xlsx` (all months in one workbook, tabs prefixed `Mon-YY`), `purchase_register.xlsx`, `vendor_master.csv`, optional `ledger_master.csv`, and `answer_key.xlsx`.

Rates follow GST 2.0: invoices before 22 September 2025 may carry 12% and 28%; from that date only 5%, 18% and 40% apply. The retail set plants transition errors around that date.

## What is planted

| Area | Cases |
|---|---|
| Matching | Exact; document-number formats and leading zeros; typo in the books; wrong GSTIN (state code, entity code); date difference; rounding within ₹1; multi-rate invoices |
| Timing | Supplier reports a month late; books a month late; earlier-year invoices reported late (claimable and time-barred under Sec 16(4)); year-end items |
| Amendments | B2BA correcting an over-reported value; CDNRA correcting a credit note |
| Differences | Value (discount not passed), rate (including GST 2.0 transition errors), tax head (IGST vs CGST+SGST) |
| Books errors | Duplicates within and across months; composition supplier; GST on a provision with no invoice; ITC claimed where GSTR-2B says not available |
| Blocked credit | Catering, club membership, car repair, gifts, office fit-out, CSR, group health insurance, cab hire |
| Imports | Bill of entry matched; bill of entry value above the books (freight and insurance) |
| Reverse charge | GTA; registered law firm; individual advocate; director sitting fees; unregistered landlord; import of services booked correctly and with the IGST missing; security agency booked as forward charge |

## Answer keys

`answer_key.xlsx` has one row per document per month: the expected status, what was planted, the expected action and the status at the end of the period. `python -m gstiq evaluate <folder>` and `tests/test_report_and_accuracy.py` score the engine against it.

## Regenerating

```bash
cd tools/synthetic_data
python build_dataset.py cases_retail_fy2025_26 ../../data/samples/retail_fy2025_26
python build_dataset.py cases_tech_apr_nov_2026 ../../data/samples/tech_apr_nov_2026
```

Cases are declared in `cases_*.py`: each case lists its GSTR-2B events, its books entries and the expected status for every month it touches. Add a case there to grow the test set.
