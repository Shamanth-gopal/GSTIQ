# Architecture

GSTIQ is a small deterministic pipeline with a thin Streamlit front end. The engine has no Streamlit dependency and runs the same from the command line, the tests and the app.

```mermaid
flowchart LR
    subgraph Inputs
        A[GSTR-2B<br/>portal Excel]
        B[Purchase register]
        C[Vendor master<br/>optional]
        D[Ledger master<br/>optional]
    end
    A --> R1[readers/gstr2b.py<br/>tabs by name, headers by name]
    B --> R2[readers/purchase_register.py<br/>totals excluded, voucher-date month]
    C & D --> R3[readers/masters.py]
    R1 & R2 --> M[matching.py<br/>M-01 → M-02 → M-04 → M-03/05, M-06<br/>duplicates, split-rate merge]
    M --> P[pipeline.py<br/>compare · cross-period · amendments]
    R3 --> P
    P --> E[rules/<br/>eligibility · blocked_credit BC-01..13 · rcm]
    E --> S[summaries.py<br/>Summary · Blocked · Actions · Carry forward · Review queue]
    S --> X[report.py<br/>six-sheet workbook]
    S --> UI[app/streamlit_app.py]
    S --> V[evaluation.py<br/>score vs answer key]
```

## Modules

| Module | Responsibility |
|---|---|
| `gstiq/models.py` | Canonical `Document`, `Line`, `Tax`, `Source`. Credit notes held as positive amounts with `kind="CN"`. |
| `gstiq/normalize.py` | Document-number normalisation, PAN, GSTIN check digit, edit distance, periods, Section 16(4) dates. |
| `gstiq/readers/` | GSTR-2B and purchase register readers, masters, and an `IngestReport` of what was read, used and excluded. |
| `gstiq/matching.py` | One-to-one matching stages, duplicate detection, amendment links. Returns `Link`s, nothing else. |
| `gstiq/rules/` | `status.py` (vocabulary), `blocked_credit.py` (BC-rules), `rcm.py` (R-rules). Pure functions of documents and masters. |
| `gstiq/pipeline.py` | Turns links into rows: match result, ITC decision, amounts by head, GSTR-3B table, owner, action, evidence, source. |
| `gstiq/summaries.py` | Month summary, Blocked Credit, Action Tracker, Carry Forward, review queue. |
| `gstiq/report.py` | The six-sheet workbook (no GSTR-3B Table 4 sheet). |
| `gstiq/evaluation.py` | Scores a run against an answer key, per month and document. |
| `gstiq/config.py` | `Settings` (tolerances) and `Organisation` (isolated profile: GSTIN, masters, settings). |

## Design choices

- **Deterministic and explainable.** No model inference in the decision path. Every row carries rule IDs, evidence text and its source file, tab and row. The run ID is a hash of the inputs, settings, decisions and rule version, so the same inputs always give the same run ID and the same results.
- **Matching and eligibility are separate.** A match only says the supplier reported the document. Eligibility is a second, independent pass.
- **Conservative where the law is conservative.** Fuzzy matches and 17(5) keyword signals never decide anything on their own; they hold the ITC and go to a reviewer.
- **Organisation isolation.** Each organisation is a folder with its own `org.json`, masters and settings. The app keeps one workspace per organisation in the session; nothing is shared across organisations.
- **Readers are tolerant, rules are strict.** Column order, month prefixes, totals rows and header wording vary; the readers absorb that. The rules never guess.

## Extending

- New GSTR-2B section: add it to `SECTIONS` in `readers/gstr2b.py` and, if it needs its own treatment, a branch in `pipeline.py`.
- New 17(5) signal: add a `(clause, pattern)` to `SIGNALS` in `rules/blocked_credit.py` and a test in `tests/test_blocked_credit.py`.
- New check needing evidence (payment ledger for Rule 37, supplier filing status for Rule 37A): add a reader for the evidence, then a rule that returns a held amount and an owner. Without the evidence, the Legend states the check was not run.
