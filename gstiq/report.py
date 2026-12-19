"""Write the six-sheet reconciliation workbook (PRD §5): Summary, Recon Detail, Blocked Credit,
Action Tracker, Carry Forward, Legend. No GSTR-3B Table 4 sheet."""
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import RULE_VERSION, __version__
from .normalize import period_label
from .rules.status import ITC, MATCH

SHEETS = ["Summary", "Recon Detail", "Blocked Credit", "Action Tracker", "Carry Forward", "Legend"]
DETAIL_COLUMNS = [
    "Month", "Case ID", "Supplier", "GSTIN (GSTR-2B)", "GSTIN (books)", "Doc no. (GSTR-2B)", "Doc no. (books)",
    "Doc date (GSTR-2B)", "Doc date (books)", "Doc type", "GSTR-2B section", "GSTR-2B month", "Voucher no.", "Voucher date",
    "Books month", "Taxable (2B)", "Taxable (books)", "IGST (2B)", "CGST (2B)", "SGST (2B)", "Cess (2B)",
    "IGST (books)", "CGST (books)", "SGST (books)", "Cess (books)", "Tax difference 2B − books", "Match result", "Match rule",
    "Cross-period / amendment note", "ITC decision", "Rule IDs", "Evidence", "ITC screened IGST", "ITC screened CGST",
    "ITC screened SGST", "ITC screened Cess", "GSTR-3B table", "ITC held", "ITC blocked", "ITC not available",
    "Credit-note reversal", "RCM taxable base", "RCM tax liability", "Action", "Owner", "Status", "Source (GSTR-2B)", "Source (books)",
]
NAVY, PALE = "1F3864", "D9E1F2"
FILL = {"Blocked": "F8CBAD", "Not available": "F8CBAD", "Time-barred": "F8CBAD", "No ITC": "F8CBAD", "RCM liability": "F8CBAD",
        "Held": "FFF2CC", "Probable": "FCE4D6", "Books vs": "FCE4D6", "Screened": "E2EFDA", "Credit": "EDEDED", "RCM": "DDEBF7",
        "Earlier": "FFF2CC", "No further": "EDEDED"}
thin = Side(style="thin", color="B4C6E7")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
MONEY = '#,##0.00;[Red]-#,##0.00;"-"'


def detail_view(detail: pd.DataFrame) -> pd.DataFrame:
    return detail[DETAIL_COLUMNS].copy()


def _table(ws, df: pd.DataFrame, start_row: int, widths: dict | None = None, wrap: set | None = None):
    wrap = wrap or set()
    for j, col in enumerate(df.columns, 1):
        c = ws.cell(start_row, j, col)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=NAVY)
        c.alignment, c.border = Alignment(horizontal="center", vertical="center", wrap_text=True), BOX
    ws.row_dimensions[start_row].height = 34
    for i, row in enumerate(df.itertuples(index=False), start_row + 1):
        for j, v in enumerate(row, 1):
            if isinstance(v, float) and pd.isna(v):
                v = None
            c = ws.cell(i, j, v)
            c.border = BOX
            if isinstance(v, float) and not isinstance(v, bool):
                c.number_format = MONEY
            elif isinstance(v, int) and not isinstance(v, bool):
                c.number_format = "0"
            if j == 1 and str(v) == "Total":
                for k in range(1, len(df.columns) + 1):
                    ws.cell(i, k).font = Font(bold=True)
                    ws.cell(i, k).fill = PatternFill("solid", fgColor=PALE)
            elif hasattr(v, "year"):
                c.number_format = "dd-mm-yyyy"
            if df.columns[j - 1] in wrap:
                c.alignment = Alignment(wrap_text=True, vertical="top")
    for j, col in enumerate(df.columns, 1):
        sample = [len(str(x)) for x in df[col].head(200) if x is not None and not (isinstance(x, float) and pd.isna(x))]
        w = (widths or {}).get(col) or min(46, max(10, len(str(col)) * 0.9, max(sample or [0]) + 2))
        ws.column_dimensions[get_column_letter(j)].width = w
    if len(df):
        ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{start_row + len(df)}"
    ws.freeze_panes = ws.cell(start_row + 1, 3 if len(df.columns) > 6 else 1)


def _banner(ws, title: str, sub: str):
    ws["A1"], ws["A2"] = title, sub
    ws["A1"].font = Font(bold=True, size=14, color=NAVY)
    ws["A2"].font = Font(italic=True, color="595959")


def write_workbook(result, path: str | Path | None = None) -> bytes:
    wb = Workbook()
    org, periods = result.org, result.periods
    span = f"{period_label(periods[0])} to {period_label(periods[-1])}" if periods else ""
    sub = f"{org.name} · GSTIN {org.gstin or '—'} · {span} · run {result.run_id} · rules {RULE_VERSION}"

    ws = wb.active
    ws.title = "Summary"
    _banner(ws, "GSTIQ — GSTR-2B reconciliation summary", sub)
    _table(ws, result.summary, 4)
    n = len(result.summary) + 6
    notes = ["ITC screened = 4(A) claim after the screening rules, net of blocked credit and credit notes. It is a screening "
             "result, not a final legal entitlement: other Section 16 conditions (payment within 180 days, receipt, supplier "
             "tax payment) still need evidence.",
             "Held amounts are not lost: they move to Carry Forward and are claimed when the condition is met."]
    for k, t in enumerate(notes):
        ws.cell(n + k, 1, t).alignment = Alignment(wrap_text=True, vertical="top")
        ws.merge_cells(start_row=n + k, start_column=1, end_row=n + k, end_column=13)
        ws.row_dimensions[n + k].height = 32

    ws = wb.create_sheet("Recon Detail")
    _banner(ws, "Reconciliation detail — one row per document per month", "Match result and ITC decision are separate. Source columns point to the file, tab and row.")
    view = detail_view(result.detail)
    _table(ws, view, 4, widths={"Evidence": 60, "Action": 44, "Match result": 30, "ITC decision": 34, "Supplier": 28,
                               "Source (GSTR-2B)": 40, "Source (books)": 40, "Cross-period / amendment note": 40},
           wrap={"Evidence", "Action", "Cross-period / amendment note"})
    col = DETAIL_COLUMNS.index("ITC decision") + 1
    for i in range(5, 5 + len(view)):
        v = str(ws.cell(i, col).value or "")
        f = next((c for k, c in FILL.items() if v.startswith(k)), None)
        if f:
            ws.cell(i, col).fill = PatternFill("solid", fgColor=f)

    ws = wb.create_sheet("Blocked Credit")
    _banner(ws, "Blocked credit — Section 17(5)", "GSTR-2B shows these as available; the books and masters are the evidence. Blocked ITC is reported in 4(A) and reversed in 4(B)(1).")
    _table(ws, result.blocked if len(result.blocked) else pd.DataFrame(columns=["Month", "Case ID", "Supplier", "Doc no.", "Status"]), 4,
           widths={"Evidence": 70, "Section 17(5) clause": 40, "Books treatment": 40}, wrap={"Evidence"})

    ws = wb.create_sheet("Action Tracker")
    _banner(ws, "Action tracker — open items", "Owner: Vendor (supplier must act), Books (accounts team), Reviewer (decision needed), Tax (tax team check).")
    _table(ws, result.actions if len(result.actions) else pd.DataFrame(columns=["Owner", "Month raised", "Case ID", "Issue", "Action"]), 4,
           widths={"Issue": 50, "Action": 60}, wrap={"Issue", "Action"})

    ws = wb.create_sheet("Carry Forward")
    _banner(ws, "Carry forward — held ITC and how it was resolved", "Open items are what to look for in the next GSTR-2B and books.")
    _table(ws, result.carry if len(result.carry) else pd.DataFrame(columns=["Case ID", "Supplier", "Doc no.", "Held since"]), 4)

    ws = wb.create_sheet("Legend")
    _banner(ws, "Legend, run details and limitations", sub)
    r = 4

    def section(title, rows):
        nonlocal r
        ws.cell(r, 1, title).font = Font(bold=True, size=12, color=NAVY)
        r += 1
        for a, b in rows:
            ws.cell(r, 1, a).font = Font(bold=True)
            c = ws.cell(r, 2, b)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            r += 1
        r += 1

    section("Run", [("Organisation", f"{org.name} ({org.org_id})"), ("GSTIN", org.gstin or "—"), ("Run ID", result.run_id),
                    ("Run at", result.run_at), ("Engine", f"GSTIQ {__version__}"), ("Rule version", RULE_VERSION),
                    ("Tolerance", f"₹{org.settings.tolerance_taxable:g} taxable value, ₹{org.settings.tolerance_tax:g} per tax head"),
                    *[(rep.kind, rep.summary()) for rep in result.ingest],
                    *[(f"Excluded — {rep.kind}", "; ".join(f"{e['sheet']} row {e['row']}: {e['reason']}" for e in rep.excluded if e["reason"] != "'No records' marker") or "none")
                      for rep in result.ingest]])
    section("Match hierarchy", [
        ("M-01 Exact", "Supplier GSTIN + document number as written. Auto-match."),
        ("M-02 Normalised", "Separators, case and leading zeros removed ('ORN/0045' = 'ORN/45'). Auto-match when unique and the date or value agrees."),
        ("M-04 PAN", "Same PAN, different GSTIN, same normalised number and value. Linked as a GSTIN exception; the GSTIN is never overwritten."),
        ("M-03 / M-05 Value-assisted", "Same GSTIN, date within the window, values within tolerance, number within 2 edits. Candidate only: ITC held until a reviewer accepts."),
        ("M-06 Amendment", "B2BA / CDNRA linked to the books entry of the original document; both versions kept, no double count."),
        ("Cross-period", "Any match where GSTR-2B and books fall in different months: one row per month, ITC decided in the later month."),
        ("Duplicates", "Same supplier and normalised number on more than one voucher. Rate lines of one invoice split across vouchers are merged, not flagged.")])
    section("Match results", [(v, k) for k, v in MATCH.items()])
    section("ITC decisions", [(v, k) for k, v in ITC.items()])
    section("Limitations", [
        ("Legal status", "Screening only. Rules are versioned and must be checked against the law and notifications for the period."),
        ("Not tested without evidence", "Payment within 180 days (Rule 37), supplier tax payment (Rule 37A), receipt of goods, Rules 42/43 apportionment."),
        ("Composition", "Taken from the vendor master only; absence from GSTR-2B is a signal, not proof."),
        ("17(5)", "A keyword or ledger signal alone never blocks; it sends the document to review.")])
    if result.audit:
        section("Reviewer decisions", [(f"{a['when']} · {a['who']}", f"{a['key']}: {a['prior']} → {a['decision']}. {a['why']}") for a in result.audit])
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 34, 110

    buf = io.BytesIO()
    wb.save(buf)
    data = buf.getvalue()
    if path:
        Path(path).write_bytes(data)
    return data
