"""Reader for the purchase register (books) in the agreed template.

Headers are matched by name. Totals, subtotals and blank rows are excluded and disclosed.
Lines are aggregated to one document per voucher. A Debit Note voucher with negative values
is a supplier credit note (Tally convention) and is held as kind 'CN' with positive amounts.
"""
from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path

from openpyxl import load_workbook

from ..models import Document, Line, Source, Tax
from ..normalize import period_of, raw_doc, to_date, to_num
from .report import IngestReport

HEADERS = {
    "voucher_date": ["voucher date", "vch date", "posting date", "date"],
    "voucher_type": ["voucher type", "vch type"],
    "voucher_no": ["voucher no", "voucher number", "vch no"],
    "party": ["party name", "supplier name", "supplier", "vendor name", "party", "particulars"],
    "gstin": ["party gstin", "supplier gstin", "gstin/uin", "gstin"],
    "doc_no": ["supplier invoice no", "supplier invoice number", "invoice no", "bill no", "document no"],
    "doc_date": ["supplier invoice date", "invoice date", "bill date", "document date"],
    "pos": ["place of supply", "pos"],
    "ledger": ["purchase ledger", "ledger", "expense ledger"],
    "taxable": ["taxable value", "taxable amount", "assessable value"],
    "rate": ["gst rate %", "gst rate", "rate %", "rate"],
    "igst": ["igst", "integrated tax"],
    "cgst": ["cgst", "central tax"],
    "sgst": ["sgst", "sgst/utgst", "state/ut tax", "utgst"],
    "cess": ["cess"],
    "total": ["gross total", "invoice value", "total"],
    "rcm": ["reverse charge", "rcm"],
    "eligibility": ["itc eligibility", "eligibility", "itc type"],
    "hsn": ["hsn/sac", "hsn", "sac"],
    "description": ["narration", "description", "item description"],
}
MANDATORY = ["voucher_date", "voucher_no", "party", "doc_no", "taxable"]


def _norm(v) -> str:
    """Lower case, single spaces, full stops dropped ('Voucher No.' = 'voucher no')."""
    return re.sub(r"\s+", " ", str(v or "").replace(".", " ").strip().lower()).strip()


def _map_header(cells) -> dict[str, int]:
    found: dict[str, int] = {}
    names = [_norm(c) for c in cells]
    for field, aliases in HEADERS.items():
        for alias in aliases:
            if alias in names and field not in found:
                found[field] = names.index(alias)
                break
    return found


def read_purchase_register(path: str | Path, display_name: str | None = None) -> tuple[list[Document], IngestReport]:
    path = Path(path)
    fname = display_name or path.name
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    for name in wb.sheetnames:
        if "purchase" in name.lower() or "register" in name.lower():
            ws = wb[name]
            break
    rep = IngestReport(file=fname, kind="Purchase register")

    hr, cols = None, {}
    for r in range(1, 21):
        c = _map_header([x.value for x in ws[r]])
        if len(c) >= 6:
            hr, cols = r, c
            break
    if hr is None:
        rep.issues.append("Header row not found in the first 20 rows.")
        return [], rep
    missing = [m for m in MANDATORY if m not in cols] + ([] if {"igst", "cgst", "sgst"} & set(cols) else ["igst/cgst/sgst"])
    if missing:
        rep.issues.append("Mandatory columns missing: " + ", ".join(missing))
        return [], rep

    docs: "OrderedDict[str, Document]" = OrderedDict()
    used = 0
    for rn in range(hr + 1, ws.max_row + 1):
        row = [c.value for c in ws[rn]]
        get = lambda f: row[cols[f]] if f in cols and cols[f] < len(row) else None
        if not any(v not in (None, "") for v in row):
            continue
        head = " ".join(str(v) for v in row[:4] if v is not None).strip().lower()
        if head.startswith(("total", "grand total", "sub total", "subtotal")):
            rep.excluded.append(dict(sheet=ws.title, row=rn, reason="totals row"))
            continue
        vno, doc_no = str(get("voucher_no") or "").strip(), raw_doc(get("doc_no"))
        if not vno or not doc_no:
            rep.excluded.append(dict(sheet=ws.title, row=rn, reason="no voucher or supplier invoice number"))
            continue
        vdate = to_date(get("voucher_date"))
        if vdate is None:
            rep.excluded.append(dict(sheet=ws.title, row=rn, reason="voucher date unreadable"))
            continue
        taxable = to_num(get("taxable"))
        tax = Tax(to_num(get("igst")), to_num(get("cgst")), to_num(get("sgst")), to_num(get("cess")))
        vtype = str(get("voucher_type") or "Purchase").strip()
        negative = taxable < 0 or tax.total < 0
        if negative:
            taxable, tax = abs(taxable), Tax(abs(tax.igst), abs(tax.cgst), abs(tax.sgst), abs(tax.cess))
        line = Line(rate=to_num(get("rate")), taxable=taxable, tax=tax, source=Source(fname, ws.title, rn),
                    hsn=str(get("hsn") or ""), description=str(get("description") or ""),
                    eligibility=str(get("eligibility") or ""), ledger=str(get("ledger") or ""))
        if vno not in docs:
            kind = "CN" if (negative or "credit note" in vtype.lower()) else "INV"
            docs[vno] = Document(
                side="BOOKS", period=period_of(vdate), kind=kind, gstin=str(get("gstin") or "").strip().upper(),
                supplier=str(get("party") or "").strip(), doc_no=doc_no, doc_date=to_date(get("doc_date")),
                rcm=str(get("rcm") or "").strip().upper().startswith("Y"), section=vtype, voucher_no=vno,
                voucher_date=vdate, pos=str(get("pos") or ""), eligibility=str(get("eligibility") or ""),
                ledger=str(get("ledger") or ""))
        docs[vno].lines.append(line)
        used += 1
    rep.sheets.append(dict(sheet=ws.title, section="Purchase Register", period="", rows_used=used))
    rep.documents = len(docs)
    return list(docs.values()), rep
