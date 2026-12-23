<div align="center">

# GSTIQ — Intelligent GST Reconciliation

**Reconciles the GST portal's GSTR-2B with the purchase register, then screens every document for ITC: availability, Section 17(5) blocked credit, reverse charge, composition and the Section 16(4) time limit.**

![tests](https://img.shields.io/badge/tests-80%20passing-2E7D32) ![accuracy](https://img.shields.io/badge/answer%20keys-291%2F291-2E7D32) ![python](https://img.shields.io/badge/python-3.10%2B-1F3864) ![streamlit](https://img.shields.io/badge/demo-Streamlit-1F3864) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

[Live demo](#run-the-demo) · [Rulebook](docs/rules.md) · [Architecture](docs/architecture.md) · [Test data](docs/test-data.md) · [Requirements](docs/product-requirements.md) · [Register template](docs/purchase-register-template.md)

</div>

![GSTIQ overview](docs/screenshots/overview.png)

## Why this exists

Every month, finance teams in India match the GSTR-2B statement against their books before filing GSTR-3B. The matching is tedious, but the expensive mistakes are elsewhere:

- **A match is not an entitlement.** GSTR-2B says "ITC available" for staff catering, club fees, gifts and office fit-outs. Section 17(5) blocks all of them, and the portal will never tell you.
- **Reverse charge hides outside GSTR-2B.** Imported software, an individual advocate or an unregistered landlord never appear in GSTR-2B. The tax is still payable in cash.
- **Timing and amendments break naive matching.** Suppliers report a month late, amend values in a later month, split rate lines and issue credit notes your books record as negative debit notes.

GSTIQ treats matching and ITC as two separate decisions. Every decision names the rule that produced it, the evidence behind it, and the exact source row in both files.

## What it does

| | |
|---|---|
| **Reads the real formats** | GSTR-2B portal Excel (B2B, B2BA, CDNR, CDNRA, ECO, ISD, IMPG — one month or many), and a purchase register with headers matched by name. Totals and blank rows are excluded and disclosed. |
| **Matches documents** | Exact → normalised number → PAN fallback → value-assisted candidate, plus amendments. One-to-one, across months, with duplicates detected and split-rate vouchers merged. |
| **Screens ITC** | GSTR-2B availability, Section 16(4) time limit, Section 17(5) (13 rules, BC-01 to BC-13), composition suppliers, wrong tax head, rate and value differences, credit notes, imports. |
| **Handles reverse charge** | RCM from flags and from signals (import of services, unregistered suppliers), taxable base and liability by head kept separate, missing RCM liability computed. |
| **Keeps a human in the loop** | Fuzzy matches and 17(5) keyword signals never decide on their own. A review queue records who decided what, when and why. |
| **Produces the workbook** | Six sheets — Summary, Recon Detail, Blocked Credit, Action Tracker, Carry Forward, Legend — with owners (Vendor, Books, Reviewer, Tax), amounts at stake and GSTR-3B table references. |

## Results on the synthetic test sets

Two fictional companies, 22 months of data, 291 planted findings with answer keys:

| Organisation | Period | Documents | Planted findings | Found |
|---|---|---|---|---|
| Dummy Retail Pvt Ltd | Apr 2025 – Mar 2026 (spans the GST 2.0 rate change) | 157 GSTR-2B / 156 books | 165 | **165** |
| Dummy Tech Solutions Pvt Ltd (IT services) | Apr – Nov 2026 | 114 GSTR-2B / 117 books | 126 | **126** |

The test suite also pins down every defect found while reviewing earlier prototypes and a first AI-agent attempt: 16 QA regressions, 10 engine regressions, and BC-01 to BC-13 with worked examples. See [CHANGELOG](CHANGELOG.md).

| Evidence for every decision | Blocked credit with clause and rule |
|---|---|
| ![evidence](docs/screenshots/evidence.png) | ![blocked](docs/screenshots/blocked_credit.png) |
| **Reverse charge: base and liability separate** | **Reviewer decisions with an audit trail** |
| ![rcm](docs/screenshots/rcm.png) | ![review](docs/screenshots/review_queue.png) |

## Purchase register template

GSTIQ and [TDSIQ](https://github.com/Shamanth-gopal/TDSIQ) share **one purchase register layout**, so the same export from your books can be reconciled by either tool. Download it from the demo's sidebar or use [`templates/purchase_register_template.xlsx`](templates/purchase_register_template.xlsx). It has an Instructions sheet, an empty Purchase Register sheet with dropdowns, and a worked Example. The column-by-column guide is in [docs/purchase-register-template.md](docs/purchase-register-template.md).

## Run the demo

```bash
git clone https://github.com/Shamanth-gopal/GSTIQ.git
cd gstiq
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Pick one of the two synthetic organisations, or upload your own GSTR-2B and purchase register (in the template layout). To host it for free, deploy the repository on [Streamlit Community Cloud](https://streamlit.io/cloud) with `app/streamlit_app.py` as the entry point.

### Command line

```bash
python -m gstiq run data/samples/tech_apr_nov_2026 --out reconciliation.xlsx
python -m gstiq run --gstr2b my_2b.xlsx --pr my_register.xlsx --vendor-master vendors.csv --out reconciliation.xlsx
python -m gstiq evaluate data/samples/retail_fy2025_26      # score against the answer key
```

### Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## How it works

```mermaid
flowchart LR
    A[GSTR-2B] --> R[Readers]
    B[Purchase register] --> R
    C[Vendor / ledger masters] --> E
    R --> M[Matching<br/>M-01…M-06]
    M --> E[Rules<br/>E · BC · R]
    E --> O[Six-sheet workbook<br/>+ Streamlit app]
```

- **Ties to the portal:** each month's GSTR-2B total equals the portal's own ITC Available and ITC not available summaries, amendments included — checked by a test.
- **[Rulebook](docs/rules.md):** every match stage, ITC rule, blocked-credit rule and RCM rule, with the GSTR-3B table it feeds.
- **[Architecture](docs/architecture.md):** modules, design choices and how to extend it.
- **[Product requirements](docs/product-requirements.md):** the specification this build follows.

## Project structure

```
gstiq/                 engine (no UI dependency)
  readers/             GSTR-2B, purchase register, masters, ingest report
  rules/               status vocabulary, Section 17(5), reverse charge
  matching.py          M-01 … M-06, duplicates, amendments
  pipeline.py          match result + ITC decision per document and month
  summaries.py         Summary, Blocked Credit, Actions, Carry Forward, review queue
  report.py            six-sheet workbook
  evaluation.py        scoring against answer keys
app/streamlit_app.py   interactive demo
data/samples/          two synthetic organisations with answer keys
templates/             common purchase register template (shared with TDSIQ)
tools/synthetic_data/  generator for the test sets
tests/                 90 tests, incl. random stress datasets
docs/                  rulebook, architecture, test data, requirements
```

## Limitations

GSTIQ is a screening tool, not a legal opinion. Rules are versioned (`2026.12-r1`) and must be checked against the law and notifications for the period. Payment within 180 days (Rule 37), supplier tax payment (Rule 37A) and Rules 42/43 apportionment need evidence the tool does not yet read; the output says so instead of assuming compliance. All data here is synthetic.

## Roadmap

- Payment ledger input for the Rule 37 180-day test
- GSTR-3B comparison (claimed vs screened)
- Invoice Management System (IMS) accept / reject / pending status
- Persistent organisation history and carry-forward across uploads
- REST API around the engine

## Author

**Shamanth Gopal**, Chartered Accountant — about 7 years in direct and indirect tax, cross-border compliance and multi-entity reporting. I built GSTIQ to turn the reconciliation work I've done by hand into something testable and explainable.

[LinkedIn](https://www.linkedin.com/in/shamanth-gopal)
