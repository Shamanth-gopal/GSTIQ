**GSTIQ \| Working specification \| Version 0.1 \| 19 December 2026**

Status: Draft for review. This document defines product and processing behaviour; it is not a legal opinion or a substitute for verification against the law and notifications effective for the relevant tax period.

# 1. Product vision

GSTIQ is a reusable, multi-organisation GST reconciliation workbench. A user uploads a GST-portal GSTR-2B workbook and a Purchase Register in the agreed template, optionally supplies organisation-specific masters, and receives a traceable reconciliation workbook and management summary. The product is designed as a recruiter-demonstrable open-source prototype first, with a path to a secure multi-tenant service.

Core product principle: matching, GST treatment and ITC decision are separate outputs. A matched document is not automatically eligible for ITC.

# 2. Goals and non-goals

| **Goals**                                                                                               | **Non-goals for MVP**                                                                   |
|---------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------|
| Support multiple organisations with isolated configuration and data.                                    | Production-grade public SaaS with billing, complex roles and enterprise integrations.   |
| Ingest GST portal GSTR-2B Excel and the defined Purchase Register Excel format.                         | Direct GST portal login, filing or submission of GSTR-3B.                               |
| Match documents across months, amendments, credit/debit notes and split tax lines.                      | Autonomous legal conclusions or unreviewed ITC claims.                                  |
| Apply configurable GST screening, including Section 17(5), RCM, composition and 2B availability checks. | Replacing professional review, invoice evidence or statutory verification.              |
| Generate the agreed final reconciliation workbook and action/carry-forward outputs.                     | Using one organisation's master data to train or inform another organisation's results. |

# 3. Target users and user journeys

| **User**                     | **Primary journey**                                                                                                          |
|------------------------------|------------------------------------------------------------------------------------------------------------------------------|
| Finance / GST executive      | Create organisation → upload GSTR-2B and PR → review validation → run reconciliation → resolve exceptions → download output. |
| Finance manager / reviewer   | Review summary, blocked-credit evidence, RCM, timing items and open actions; approve or return decisions.                    |
| Recruiter / evaluator (demo) | Open public repository and hosted demo; use synthetic sample files; inspect outputs, rule explanations and test results.     |

# 4. Inputs and supported data

| **Input**                          | **MVP requirement**                                                                        | **Validation / handling**                                                                                                                             |
|------------------------------------|--------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------|
| GSTR-2B                            | GST portal downloaded Excel workbook, including relevant detail tabs and summary sections. | Discover tabs dynamically; parse B2B, B2BA, CDNR, CDNRA, ISD/ISDA, ECO/ECOA, import tabs and other available sections; preserve source sheet and row. |
| Purchase Register                  | User's agreed Excel layout supplied for this project.                                      | Map known headers; reject or request mapping for unknown mandatory columns; exclude totals/subtotal/blank rows.                                       |
| Organisation GSTINs                | Extract from GSTR-2B where available; user can confirm/edit organisation GSTIN master.     | Validate GSTIN structure and recipient GSTIN; do not assume a supplier GSTIN is an organisation GSTIN.                                                |
| Vendor master (optional)           | Excel/CSV/JSON/XML via mapping wizard.                                                     | GSTIN, PAN, vendor name, registration type, effective dates, state; source and effective date retained.                                               |
| Ledger / expense master (optional) | Excel/CSV/JSON/XML via mapping wizard.                                                     | Ledger code, description, category, ITC policy tag, effective date and evidence/source.                                                               |
| Other evidence (later phase)       | Asset register, payment ledger, BOE, GSTR-3B, cash ledger.                                 | Required for selected tests; absence results in pending/review status, not assumed compliance.                                                        |

# 5. Standard output contract

The user's sample workbook is the reference output. Exclude the 'GSTR-3B Table 4' worksheet as specifically requested. The MVP output therefore contains these six sheets:

| **Sheet**      | **Required content**                                                                                                                                                                                                                                                    |
|----------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Summary        | Month-wise GSTR-2B ITC, books ITC, GSTR-3B claim if supplied, blocked ITC, unavailable ITC, held/deferred, credit-note impact, RCM tax payable, document counts, open actions and ITC at stake.                                                                         |
| Recon Detail   | One row per document per month (with line-level detail where needed): source references, supplier/GSTIN, document identifiers, dates, taxable/tax values by head, differences, match rule, cross-period/amendment status, eligibility status, rule evidence and action. |
| Blocked Credit | Blocked/probable/conflict cases, Section 17(5) clause, BC rule ID, evidence, exception tested, blocked amount by tax head, books treatment and proposed correction.                                                                                                     |
| Action Tracker | Owner, period raised, case ID, supplier/document, issue, recommended action, amount at stake, target period and status.                                                                                                                                                 |
| Carry Forward  | Open items from prior periods, reason held, expected event/evidence, amount held and subsequent resolution status.                                                                                                                                                      |
| Legend         | Definitions, match hierarchy, statuses, tolerances, data limitations and rule version.                                                                                                                                                                                  |

# 6. Functional requirements

| **ID** | **Requirement**               | **Acceptance criteria**                                                                                                                                          |
|--------|-------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| FR-01  | File ingestion and validation | Read supported workbooks; report detected tabs, row counts, missing fields, excluded totals rows and parse errors.                                               |
| FR-02  | Canonical data model          | Convert source records into a common schema while preserving original values, source file, sheet, row and period.                                                |
| FR-03  | Document matching             | Apply deterministic one-to-one matching with exact, normalized, amount-assisted and controlled fuzzy/PAN fallback stages.                                        |
| FR-04  | Split lines                   | Aggregate tax-rate lines to document level for document matching while retaining line-level values for tax-rate and mixed-eligibility analysis.                  |
| FR-05  | Amendments                    | Read amendment tabs, link amended to original documents, retain both versions and designate the applicable active record without double counting.                |
| FR-06  | Cross-period matching         | Match across uploaded periods and label book month, 2B month, first-seen month and claim-period implications.                                                    |
| FR-07  | Duplicate control             | Detect duplicate documents without flagging legitimate split-rate lines; prevent a source record from being matched more than once.                              |
| FR-08  | GST intelligence              | Run ITC availability, Section 17(5), RCM, composition, time-limit and other configured checks independently of match result.                                     |
| FR-09  | RCM processing                | Identify RCM from source flags and configured transaction signals; separate taxable base, liability by tax head, payment verification and ITC decision.          |
| FR-10  | ITC screening                 | Classify potential eligible, blocked, unavailable, held and pending amounts by tax head and period; never label a screening result as a final legal entitlement. |
| FR-11  | Carry-forward                 | Persist unresolved case identity across periods and update when later 2B/amendment/book data resolves it.                                                        |
| FR-12  | Reporting                     | Populate the six-sheet standard output; include row-level traceability and reproducible calculations.                                                            |
| FR-13  | Organisation isolation        | Keep masters, uploads, resolutions and history logically isolated per organisation; no cross-tenant retrieval.                                                   |
| FR-14  | Human review                  | Allow reviewers to accept/reject suggested matches and eligibility candidates; preserve who/when/why and prior decision.                                         |
| FR-15  | Regression testing            | Run permanent tests for the 16 previously identified QA defects and all rulebook worked examples.                                                                |

# 7. Matching and tolerance policy

| **Stage**         | **Rule**                                                                             | **Treatment**                                                                                                               |
|-------------------|--------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|
| M-01              | Exact: supplier GSTIN + document number + document type.                             | Auto-match when unique.                                                                                                     |
| M-02              | Normalized document number: case, spaces, separators and leading-zero normalization. | Auto-match only when unique and corroborated.                                                                               |
| M-03              | Value-assisted: GSTIN + date + taxable/tax values where document number differs.     | Candidate; require strong uniqueness and configurable confidence.                                                           |
| M-04              | PAN fallback: same PAN with different GSTIN, plus document/date/value corroboration. | Link as GSTIN exception; never silently overwrite GSTIN.                                                                    |
| M-05              | Controlled fuzzy invoice number.                                                     | Candidate for review; no auto-match solely on edit distance.                                                                |
| M-06              | Cross-period and amendment linking.                                                  | Match identity across periods; separately flag timing/amendment.                                                            |
| Default tolerance | Initial configurable default: ₹1 taxable value and ₹1 per individual tax head.       | Show actual differences; tolerance affects classification only, not source values. Reviewer can configure per organisation. |

# 8. Non-functional, privacy and security requirements

| **Area**         | **Requirement**                                                                                                                               |
|------------------|-----------------------------------------------------------------------------------------------------------------------------------------------|
| Privacy          | Use synthetic/anonymised data in the public demo. Never commit real company GST returns, purchase registers, vendor masters or personal data. |
| Secrets          | API keys and credentials stored only in deployment secrets; .env excluded from Git.                                                           |
| Tenant isolation | Every stored object is scoped to an organisation ID; enforce access checks in backend, not only UI.                                           |
| Auditability     | Record source lineage, rule version, run ID, match rationale, changes and reviewer actions.                                                   |
| Reproducibility  | Same input files, configuration and rule version should produce the same deterministic results.                                               |
| Explainability   | Every exception must show the evidence and rule that caused it.                                                                               |
| Availability     | MVP demo may use ephemeral storage; production mode must use durable database/object storage and backup policy.                               |

# 9. MVP acceptance gates

- All 16 previously reported QA defects are represented as automated regression tests and pass.

- All BC-01 to BC-13 scenarios and worked examples from the blocked-credit rulebook are represented in tests.

- Totals rows and blank rows are excluded; source row counts and excluded rows are disclosed.

- Amendments are linked to original documents and not double-counted.

- Cross-period matches are labelled, not shown as ordinary same-month matches.

- RCM taxable base and RCM tax liability are separate measures.

- Rate differences are explicitly labelled as rate mismatches when the effective rates differ.

- Blocked or probable-blocked ITC cannot be presented as eligible solely because GSTR-2B says 'Yes'.

- The final workbook has six sheets and excludes 'GSTR-3B Table 4'.

- Every output row is traceable to source file, sheet and row.

# 10. Open decisions / assumptions

| **Topic**          | **MVP assumption to validate**                                                                                                     |
|--------------------|------------------------------------------------------------------------------------------------------------------------------------|
| Output template    | Use the supplied sample layout, six sheets only; preserve column order where practical.                                            |
| Tolerance          | Default ₹1 taxable and ₹1 per tax head; organisation-configurable.                                                                 |
| Historical storage | Demo uses session or local persistence; production needs database-backed organisation history.                                     |
| Legal rules        | Rules are versioned by effective date and must be reviewed against official law/circulars before production use.                   |
| Composition status | Use explicit vendor master / reliable source evidence; absence from 2B alone is a detection signal, not conclusive classification. |
| ITC status         | Use 'potentially eligible' or 'screened eligible' pending other statutory conditions and evidence.                                 |
