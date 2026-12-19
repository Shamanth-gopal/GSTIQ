"""Reader for the GST portal GSTR-2B Excel download.

Tabs are discovered by name. A workbook can hold one month (tabs 'B2B', 'B2B-CDNR', ...)
or several months with a month prefix ('Apr-26 B2B'). Columns are mapped from the two-row
portal headers by name, not by position, so column order changes do not break the reader.
"""
from __future__ import annotations

import calendar
import re
from collections import OrderedDict
from pathlib import Path

from openpyxl import load_workbook

from ..models import Document, Line, Source, Tax
from ..normalize import label_to_period, raw_doc, to_date, to_num
from .report import IngestReport

SECTIONS = ("B2B", "B2BA", "B2B-CDNR", "B2B-CDNRA", "ECO", "ECOA", "ISD", "ISDA", "IMPG", "IMPGSEZ")
TAB_RE = re.compile(r"^(?:(?P<mon>[A-Za-z]{3})-(?P<yy>\d{2,4})\s+)?(?P<sec>" + "|".join(sorted(SECTIONS, key=len, reverse=True)) + r")$")


def _key(name) -> str:
    return re.sub(r"[^a-z0-9/%]", "", str(name or "").lower().replace("(₹)", ""))


FIELDS = [  # (field, predicate on normalised header)
    ("gstin", lambda k: k in ("gstinofsupplier", "gstinofisd")),
    ("supplier", lambda k: k.startswith("trade/legalname")),
    ("doc_no", lambda k: k in ("invoicenumber", "notenumber", "number", "isddocumentnumber")),
    ("doc_date", lambda k: k in ("invoicedate", "notedate", "date", "isddocumentdate")),
    ("note_type", lambda k: k in ("notetype", "documenttype")),
    ("value", lambda k: k in ("invoicevalue", "notevalue")),
    ("pos", lambda k: k == "placeofsupply"),
    ("rcm", lambda k: k == "supplyattractreversecharge"),
    ("rate", lambda k: k in ("rate%", "rate")),
    ("taxable", lambda k: k == "taxablevalue"),
    ("igst", lambda k: k == "integratedtax"),
    ("cgst", lambda k: k == "centraltax"),
    ("sgst", lambda k: k == "state/uttax"),
    ("cess", lambda k: k == "cess"),
    ("itc", lambda k: k in ("itcavailability", "eligibilityofitc")),
    ("reason", lambda k: k == "reason"),
    ("port", lambda k: k == "portcode"),
]


def _find_header(ws) -> int | None:
    for r in range(1, 15):
        vals = {_key(c.value) for c in ws[r]}
        if vals & {"gstinofsupplier", "icegatereferencedate", "eligibilityofitc", "invoicedetailsoriginal",
                   "creditnote/debitnotedetailsoriginal"}:
            return r
    return None


def _columns(ws, hr: int) -> dict[str, int]:
    top, sub = ws[hr], ws[hr + 1]
    cols: dict[str, int] = {}
    group = ""
    for i in range(max(len(top), len(sub))):
        t = top[i].value if i < len(top) else None
        s = sub[i].value if i < len(sub) else None
        if t is not None:
            group = str(t)
        name = _key(s if s is not None else t)
        original = "original" in group.lower() and s is not None
        for f, pred in FIELDS:
            if pred(name):
                key = ("orig_" + f) if original and f in ("doc_no", "doc_date") else f
                cols.setdefault(key, i)
                break
    return cols


def _period_from_readme(wb) -> str | None:
    for name in wb.sheetnames:
        if "read" in name.lower():
            ws = wb[name]
            vals = {}
            for row in ws.iter_rows(min_row=1, max_row=15, max_col=2, values_only=True):
                if row[0]:
                    vals[_key(row[0])] = str(row[1] or "")
            tp, fy = vals.get("taxperiod", ""), vals.get("financialyear", "")
            for i, m in enumerate(calendar.month_name):
                if i and m.lower() in tp.lower():
                    yr = re.search(r"\d{4}", tp)
                    if yr:
                        return f"{yr.group()}-{i:02d}"
                    if re.match(r"\d{4}", fy):
                        y0 = int(fy[:4])
                        return f"{y0 if i >= 4 else y0 + 1}-{i:02d}"
    return None


def read_gstr2b(path: str | Path, display_name: str | None = None) -> tuple[list[Document], IngestReport]:
    path = Path(path)
    fname = display_name or path.name
    wb = load_workbook(path, data_only=True)
    rep = IngestReport(file=fname, kind="GSTR-2B")
    default_period = _period_from_readme(wb)
    docs: "OrderedDict[tuple, Document]" = OrderedDict()

    for sheet in wb.sheetnames:
        m = TAB_RE.match(sheet.strip())
        if not m:
            continue
        sec = m.group("sec")
        period = label_to_period(f"{m.group('mon')}-{m.group('yy')}") if m.group("mon") else default_period
        if period is None:
            rep.issues.append(f"{sheet}: tax period not found (no month prefix and no Read me tax period); tab skipped")
            continue
        ws = wb[sheet]
        hr = _find_header(ws)
        if hr is None:
            rep.issues.append(f"{sheet}: header row not found; tab skipped")
            continue
        cols = _columns(ws, hr)
        used = 0
        for rn in range(hr + 2, ws.max_row + 1):
            row = [c.value for c in ws[rn]]
            get = lambda f: row[cols[f]] if f in cols and cols[f] < len(row) else None
            first = str(row[0] or "").strip().lower() if row else ""
            if not any(v not in (None, "") for v in row):
                continue
            if first == "no records":
                rep.excluded.append(dict(sheet=sheet, row=rn, reason="'No records' marker"))
                continue
            doc_no = raw_doc(get("doc_no"))
            if not doc_no:
                rep.excluded.append(dict(sheet=sheet, row=rn, reason="no document number"))
                continue
            kind = {"IMPG": "BOE", "IMPGSEZ": "BOE", "ISD": "ISD", "ISDA": "ISD"}.get(sec, "INV")
            if "CDNR" in sec:
                kind = "DN" if "debit" in str(get("note_type") or "").lower() else "CN"
            gstin = str(get("gstin") or "").strip().upper()
            supplier = str(get("supplier") or ("Import of goods (ICEGATE)" if kind == "BOE" else "")).strip()
            itc = str(get("itc") or "Yes").strip().lower()
            line = Line(rate=to_num(get("rate")) or (round(to_num(get("igst")) / to_num(get("taxable")) * 100, 2) if to_num(get("taxable")) else 0.0),
                        taxable=to_num(get("taxable")),
                        tax=Tax(to_num(get("igst")), to_num(get("cgst")), to_num(get("sgst")), to_num(get("cess"))),
                        source=Source(fname, sheet, rn))
            key = (period, sec, gstin, doc_no, raw_doc(get("orig_doc_no")))
            if key not in docs:
                docs[key] = Document(
                    side="2B", period=period, kind=kind, gstin=gstin, supplier=supplier, doc_no=doc_no,
                    doc_date=to_date(get("doc_date")), rcm=str(get("rcm") or "").strip().upper().startswith("Y"),
                    section=sec, itc_available=not itc.startswith("n"), itc_reason=str(get("reason") or "").strip(),
                    pos=str(get("pos") or get("port") or "").strip(), original_doc=raw_doc(get("orig_doc_no")),
                    original_date=to_date(get("orig_doc_date")))
            docs[key].lines.append(line)
            used += 1
        rep.sheets.append(dict(sheet=sheet, section=sec, period=period, rows_used=used))
    if not rep.sheets:
        rep.issues.append("No GSTR-2B detail tabs found (expected B2B, B2BA, B2B-CDNR, ... optionally prefixed 'Mon-YY ').")
    rep.documents = len(docs)
    return list(docs.values()), rep
