# GSTIQ rulebook

Rule version **2026.12-r2**. Every output row lists the rule IDs that produced it, so any decision can be traced back to this page.

> Screening rules, not legal advice. Check them against the CGST Act, the rules and the notifications in force for the tax period before relying on them.

GSTIQ produces two separate outputs for each document:

- **Match result:** did the supplier's GSTR-2B record find its purchase register entry, and on what terms?
- **ITC decision:** how much ITC can be claimed this month, in which GSTR-3B table, and who has to act?

A document can be *Matched* and still *Blocked u/s 17(5)*.

---

## 1. Inputs

| Input | Read how | Notes |
|---|---|---|
| GSTR-2B (portal Excel) | Tabs found by name: `B2B`, `B2BA`, `B2B-CDNR`, `B2B-CDNRA`, `ECO`, `ECOA`, `ISD`, `ISDA`, `IMPG`, `IMPGSEZ`, each optionally prefixed with the month (`Apr-26 B2B`). Columns are read from the two-row portal headers by name. | Rate lines of one invoice are merged into one document. "No records" tabs are noted, not counted as errors. |
| Purchase register | The [common template](purchase-register-template.md) shared with TDSIQ, or any register: header row found by name; columns mapped from known aliases (`Supplier Invoice No`, `Bill No`, …). | Totals, subtotals and blank rows are excluded and listed. A Debit Note voucher with negative values is a supplier credit note. The month comes from the **voucher date**. Rows without a GSTIN (imports, unregistered suppliers) are kept. |
| Vendor master (optional) | CSV / XLSX / JSON | GSTIN, composition flag, same-line-of-business flag. |
| Ledger master (optional) | CSV / XLSX / JSON | Ledger, category, ITC policy (`eligible` / `blocked`), 17(5) clause, exception evidence. |

## 2. Matching

Each stage only sees documents not yet matched, and every source document is used at most once. Tolerance (default ₹1 on the taxable value and ₹1 per tax head) affects classification only; the actual difference is always shown.

| ID | Stage | Key | Treatment |
|---|---|---|---|
| M-01 | Exact | Supplier GSTIN + document number as written | Auto-match |
| M-02 | Normalised | GSTIN + number with separators, case and leading zeros removed (`SLT/26-27/0466` = `SLT2627466`, `ORN/0045` = `ORN/45`) | Auto-match when unique and the date or value agrees |
| M-04 | PAN fallback | Same PAN (GSTIN characters 3–12), different GSTIN, same normalised number and value | Linked as *Mismatch — GSTIN*; the GSTIN is never overwritten |
| M-03 / M-05 | Value-assisted, controlled fuzzy | Same GSTIN, document date within 3 days, values within tolerance, number within 2 character edits | **Candidate only.** ITC is held until a reviewer accepts or rejects it |
| M-06 | Amendment | B2BA / CDNRA linked to the books entry of the original document | Both versions kept; only the difference matters; no double count |

After matching:

- **Cross-period:** when the GSTR-2B month and the books month differ, the document gets one row per month. The earlier row is *Held — claim in the later month*; the ITC is decided in the later month.
- **Duplicates:** the same supplier and normalised number on more than one voucher. The first voucher is matched; later ones are *Duplicate in books*. Rate lines of one invoice split across vouchers (same date, different rates) are merged, not flagged.
- **More than one candidate at any stage:** no match; the document is left unmatched with a note.

### Match results

| Result | Meaning |
|---|---|
| Matched | Values, rate, tax head, date and number all agree |
| Matched within tolerance | Difference above zero but within tolerance |
| Matched — document no. normalised | M-02 match |
| Probable match — review | M-03 / M-05 candidate |
| Matched — date difference | Everything agrees except the document date (often the books carry the goods receipt date) |
| Matched across periods | GSTR-2B and books fall in different months |
| Mismatch — value / rate / tax head / GSTIN / RCM flag | Matched document with that difference |
| Amendment — now agrees / still differs | B2BA / CDNRA compared with the books |
| In GSTR-2B only / In books only / Duplicate in books | Unmatched |

## 3. ITC eligibility (E-rules)

All rules run on every document, matched or not. When several apply, the most restrictive wins, in this order: not available → time-barred → blocked → review → wrong tax head → RCM → credit note → import → candidate → lower of 2B and books.

| ID | Rule | Outcome | GSTR-3B |
|---|---|---|---|
| E-01 | Document must be in GSTR-2B (Sec 16(2)(aa), Rule 36(4)) | Books only: held until it appears | — |
| E-02 | GSTR-2B says ITC Availability = No (Sec 16(2)(ba)) | Not available; if the books took ITC, Books must reverse it | 4(D)(2) |
| E-03 | Time limit (Sec 16(4)): 30 November after the end of the document's financial year, tested against the claim month's return due date | Time-barred, even when the portal says Yes | 4(D)(2) |
| E-04 | Blocked credit (Sec 17(5)) — BC-rules below | Reported in 4(A) and reversed | 4(A)(5) and 4(B)(1) |
| E-05 | Composition supplier (vendor master) | No ITC; Books reverse. Without a vendor master, a books-only supplier whose GSTIN appears in none of three or more uploaded GSTR-2B months is sent to a reviewer as a possible composition supplier (a signal, never a conclusion) | — |
| E-06 | Place of supply: CGST+SGST of another state | Usually arrives as E-02 | 4(D)(2) |
| E-07 | Value or rate mismatch | Claim the lower of GSTR-2B and books, by tax head; the rest is held | 4(A)(5) |
| E-08 | Wrong tax head (IGST charged as CGST+SGST or the reverse) | Hold all until the supplier amends | — |
| E-09 | Duplicate voucher | No second claim; Books reverse | — |
| E-10 | In GSTR-2B but not booked / not received (Sec 16(2)(b)) | Held until booked | — |
| E-11 | Payment within 180 days (Rule 37) | Not tested without a payment ledger — stated in the Legend | — |
| E-12 | Supplier tax payment (Rule 37A) | Not tested without supplier filing status | — |
| E-13 | Credit and debit notes | Credit note reduces ITC at the higher of GSTR-2B and books; debit note claimed | 4(B)(2) / 4(A)(5) |
| E-14 | Amendments | The ITC is re-decided on the amended values and only the difference is booked in the amendment month: extra ITC in 4(A)(5), a further reversal in 4(B)(2), or an excess credit-note reversal reclaimed in 4(A)(5) and 4(D)(1). The GSTR-2B total moves by amended − original, so it ties to the portal summary | 4(A)(5) / 4(B)(2) / 4(D)(1) |
| E-15 | Timing across months; earlier-year documents reported late | ITC in the later month; earlier-year documents claimed only if not claimed before | 4(A)(5) |
| E-16 | Imports (IMPG / IMPGSEZ) | IGST as per the bill of entry; books aligned to it | 4(A)(1) |
| E-17 | Common credit (Rules 42 / 43) | Not tested without the turnover split | 4(B)(1) |

Screened amounts are labelled *screened eligible*, never *eligible*: the remaining Section 16 conditions need their own evidence.

## 4. Blocked credit — Section 17(5) (BC-rules)

GSTR-2B never flags blocked credit: the portal shows these documents as ITC Availability = Yes. The evidence comes from the books and the masters. **A keyword or ledger signal alone never blocks; it sends the document to review.**

| ID | Check | Evidence | Outcome |
|---|---|---|---|
| BC-01 | Books flag | ITC Eligibility says ineligible / 17(5) / blocked | Blocked |
| BC-02 | Ledger | Ledger master policy `blocked`, or ledger name in a blocked category | Signal |
| BC-03 | HSN / SAC | 8703, 9954, 9963 (food lines), 9966, 9993, 9995 | Signal |
| BC-04 | Supplier and description | Caterer, club, cabs, gifts, interiors, motor workshop… | Signal |
| BC-05 | Exception | Exception evidence in the ledger master, or same line of business in the vendor master | Not blocked; the exception is named |
| BC-06 | Signal without a books flag | One or more of BC-02 to BC-04 | *Probable blocked — review*; ITC held |
| BC-07 | Conflict | Books say eligible, two or more signal sources disagree | *Books vs rule conflict — review*; ITC held |
| BC-08 | Mixed invoice | Some lines flagged, some not | Only the flagged lines are blocked |
| BC-09 | Construction / capital | Construction or leasehold-improvement signal | Review; needs the asset register for the plant-and-machinery exception |
| BC-10 | Personal consumption | Clause (g) | Blocked when flagged |
| BC-11 | Gifts, free samples, losses | Clause (h) | Blocked when flagged |
| BC-12 | Reverse charge on a blocked supply | RCM and blocked | Tax still payable in cash; only the ITC is blocked |
| BC-13 | Books flag is the only evidence | BC-01 hit, no other signal | Kept blocked (conservative); clause to confirm |

A reviewer can **confirm** or **clear** any signal in the review queue. The decision, the reviewer, the time and the reason are logged and printed in the Legend sheet.

## 5. Reverse charge (R-rules)

| ID | Rule |
|---|---|
| R-01 | RCM recognised from the GSTR-2B flag (*Supply attract reverse charge*) or the books flag |
| R-02 | Supplier without a GSTIN (import of services, unregistered person) never reaches GSTR-2B; the books entry is the only record; a self-invoice is needed |
| R-03 | Import of services booked with no IGST: the missing liability is computed (taxable value × rate) and flagged |
| R-04 | GSTR-2B and books disagree on the RCM flag: books booked forward charge (and took ITC) on an RCM supply, or the reverse |
| R-05 | Taxable base and tax liability are reported separately, by tax head |
| R-06 | ITC on RCM is claimed after the tax is paid in cash: 4(A)(2) for import of services, 4(A)(3) for everything else; 17(5) still applies (BC-12) |

Categories recognised from the ledger and supplier: import of services, advocate legal services, non-employee director services, GTA, security services by a non-body-corporate, renting of property by an unregistered person, sponsorship.

## 6. Owners

| Owner | Means |
|---|---|
| Vendor | The supplier must file, amend or issue a credit note |
| Books | The accounts team must correct or add an entry |
| Reviewer | A human decision is needed (candidate match, 17(5) signal) |
| Tax | The tax team must check an earlier return |
