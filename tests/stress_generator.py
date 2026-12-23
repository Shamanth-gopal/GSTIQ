# Random GSTIQ datasets with known expected outcomes - used by tests/test_stress_random.py.
"""Random GSTIQ stress datasets: GSTR-2B (portal layout) + purchase register + masters, with planted cases
whose expected outcome is known by construction. No GSTIQ code is used to build the data."""
from __future__ import annotations

import datetime as dt
import json
import random
import string
from pathlib import Path

import pandas as pd
from openpyxl import Workbook

D = dt.date
CH = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
STATES = {"29": "Karnataka", "27": "Maharashtra", "33": "Tamil Nadu", "07": "Delhi", "24": "Gujarat", "36": "Telangana"}
HOME = "29"
MONTHS = [D(2026, m, 1) for m in range(4, 10)]           # Apr–Sep 2026
WORDS = ["Alpha", "Bravo", "Cobalt", "Delta", "Echo", "Fusion", "Granite", "Helios", "Indigo", "Jade", "Krypton", "Lumen",
         "Matrix", "Nova", "Orbit", "Prism", "Quartz", "Radiant", "Summit", "Titan", "Unity", "Vertex", "Wave", "Zenith"]
KINDS = ["Components", "Electricals", "Packaging", "Software", "Stationers", "Hardware", "Industrial Supplies", "Plastics"]


def gstin_check(s14: str) -> str:
    tot = 0
    for i, c in enumerate(s14):
        v = CH.index(c) * (2 if i % 2 else 1)
        tot += v // 36 + v % 36
    return CH[(36 - tot % 36) % 36]


def make_gstin(state: str, pan: str, entity_no: str = "1") -> str:
    s14 = f"{state}{pan}{entity_no}Z"
    return s14 + gstin_check(s14)


def mlabel(d: D) -> str:
    return d.strftime("%b-%y")


def eom(d: D) -> D:
    return (d.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)


class GstScenario:
    PLANTS = ["TOLERANCE", "DOCNO", "DATE", "VALUE", "RATE", "TAX_HEAD", "GSTIN", "TWOB_ONLY", "BOOKS_ONLY", "CROSS_PERIOD",
              "DUPLICATE", "NOT_AVAILABLE", "BLOCKED", "CREDIT_NOTE", "RCM", "MISMATCH_RCM", "TIME_BARRED", "COMPOSITION",
              "IMPORT", "MULTI_RATE", "CANDIDATE"]

    def __init__(self, seed: int, n_suppliers: int = 30, clean_per_month: int = 14, plants=PLANTS):
        self.R = random.Random(seed)
        self.seed = seed
        self.org_gstin = make_gstin(HOME, "AAKCS" + f"{seed % 9000 + 1000}" + "Q")
        self.suppliers = []
        for i in range(n_suppliers):
            ent = self.R.choice("CCFP")
            pan = "".join(self.R.choice(string.ascii_uppercase) for _ in range(3)) + ent + self.R.choice(string.ascii_uppercase) \
                + f"{self.R.randint(1000, 9999)}" + self.R.choice(string.ascii_uppercase)
            st = HOME if self.R.random() < 0.6 else self.R.choice([s for s in STATES if s != HOME])
            name = f"{self.R.choice(WORDS)} {self.R.choice(KINDS)} {'Pvt Ltd' if ent == 'C' else 'LLP' if ent == 'F' else 'Traders'} {i}"
            prefix = "".join(w[0] for w in name.split()[:2]).upper() + f"{i:02d}"
            self.suppliers.append(dict(name=name, pan=pan, state=st, gstin=make_gstin(st, pan), prefix=prefix, comp=False, n=0))
        self.twob = []    # dicts: month, section, gstin, name, no, date, lines[(rate, taxable)], rcm, itc, reason, kind
        self.books = []   # dicts: vdate, vtype, vno, name, gstin, no, idate, lines[(rate, taxable)], rcm, elig, ledger, head
        self.expected = {}  # (month_label, doc_no_2b_or_books) -> list of outcome codes
        self.vno = 0
        for m in MONTHS:
            for _ in range(clean_per_month):
                self._clean(m)
        for p in plants:
            getattr(self, "_p_" + p.lower())()

    # ------------------------------------------------------------------ helpers
    def _sup(self, inter=None):
        c = [s for s in self.suppliers if not s["comp"] and (inter is None or (s["state"] != HOME) == inter)]
        return self.R.choice(c)

    def _no(self, s):
        s["n"] += 1
        return f"{s['prefix']}/26-27/{s['n'] + self.R.randint(0, 3) * 100:04d}"

    def _vno(self):
        self.vno += 1
        return f"PUR/26-27/{self.vno:04d}"

    def _date_in(self, m):
        return m.replace(day=self.R.randint(1, 26))

    def _amt(self):
        return float(self.R.choice([self.R.randint(5, 95) * 1000, self.R.randint(100, 900) * 1000, self.R.randint(1000, 99999)]))

    def _expect(self, m, no, *codes):
        self.expected.setdefault((mlabel(m), no), []).extend(codes)

    def _doc(self, m, s=None, rate=None, inter=None, **kw):
        s = s or self._sup(inter)
        no = self._no(s)
        d = self._date_in(m)
        rate = rate or self.R.choice([5, 18, 18, 18, 40])
        g = dict(month=m, section="B2B", gstin=s["gstin"], name=s["name"], no=no, date=d, lines=[(rate, self._amt())],
                 rcm="N", itc="Yes", reason=None, kind="INV", supplier_state=s["state"])
        b = dict(vdate=d + dt.timedelta(days=self.R.randint(0, 3)) if d.day < 26 else d, vtype="Purchase", vno=self._vno(), name=s["name"],
                 gstin=s["gstin"], no=no, idate=d, lines=list(g["lines"]), rcm="N", elig="Inputs", ledger="Purchase - Components",
                 head=None, supplier_state=s["state"])
        g.update({k: v for k, v in kw.items() if k in g})
        return s, g, b

    def _clean(self, m):
        s, g, b = self._doc(m)
        self.twob.append(g)
        self.books.append(b)
        self._expect(m, g["no"], "MATCHED")

    # ------------------------------------------------------------------ planted cases
    def _pick_month(self):
        return self.R.choice(MONTHS[:-1])

    def _p_tolerance(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        r, t = b["lines"][0]; b["lines"] = [(r, t + 0.6)]
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED_TOLERANCE")

    def _p_docno(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        g["no"] = g["no"].replace("/0", "/", 1) if "/0" in g["no"] else g["no"]
        b["no"] = g["no"].replace("/26-27/", "/26-27/00")
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED_DOCNO")

    def _p_date(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        g["date"] = m.replace(day=10); b["idate"] = m.replace(day=14); b["vdate"] = m.replace(day=15)
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED_DATE")

    def _p_value(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        r, t = g["lines"][0]; g["lines"] = [(r, 100000.0)]; b["lines"] = [(r, 92000.0)]
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MISMATCH_VALUE")

    def _p_rate(self):
        m = self._pick_month(); s, g, b = self._doc(m, rate=18)
        b["lines"] = [(5, g["lines"][0][1])]
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MISMATCH_RATE")

    def _p_tax_head(self):
        m = self._pick_month(); s, g, b = self._doc(m, inter=True)
        b["force_intra"] = True
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MISMATCH_TAX_HEAD")

    def _p_gstin(self):
        m = self._pick_month(); s, g, b = self._doc(m, inter=False)
        b["gstin"] = make_gstin(HOME, s["pan"], "2")          # same PAN, different registration number
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MISMATCH_GSTIN")

    def _p_twob_only(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        self.twob.append(g); self._expect(m, g["no"], "TWOB_ONLY")

    def _p_books_only(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        self.books.append(b); self._expect(m, b["no"], "BOOKS_ONLY")

    def _p_cross_period(self):
        m = self.R.choice(MONTHS[:-2]); s, g, b = self._doc(m)
        nxt = MONTHS[MONTHS.index(m) + 1]
        g["month"] = nxt
        self.twob.append(g); self.books.append(b)
        self._expect(m, g["no"], "CROSS_PERIOD"); self._expect(nxt, g["no"], "CROSS_PERIOD")

    def _p_duplicate(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        b2 = dict(b); b2["vno"] = self._vno(); b2["vdate"] = min(eom(m), b["vdate"] + dt.timedelta(days=2))
        self.twob.append(g); self.books += [b, b2]; self._expect(m, g["no"], "MATCHED", "DUPLICATE")

    def _p_not_available(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        g["itc"] = "No"; g["reason"] = "POS and supplier state are same but recipient state is different"
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "ITC_NOT_AVAILABLE")

    def _p_blocked(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        b["elig"] = "Ineligible"
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "BLOCKED")

    def _p_credit_note(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        g.update(section="B2B-CDNR", kind="CN", no=g["no"].replace("/26-27/", "/CN/"))
        b.update(vtype="Debit Note", no=g["no"], lines=[(r, -t) for r, t in b["lines"]])
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED")

    def _p_rcm(self):
        m = self._pick_month(); s, g, b = self._doc(m, rate=5, inter=False)
        g["rcm"] = "Y"; b["rcm"] = "Y"; b["ledger"] = "Freight Inward - GTA"
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED_RCM")

    def _p_mismatch_rcm(self):
        m = self._pick_month(); s, g, b = self._doc(m, rate=5, inter=False)
        g["rcm"] = "Y"; b["ledger"] = "Freight Inward - GTA"
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MISMATCH_RCM")

    def _p_time_barred(self):
        m = MONTHS[0]; s, g, b = self._doc(m)
        g["date"] = D(2024, 10, 15); b["idate"] = D(2024, 10, 15); b["vdate"] = m.replace(day=12)
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "ITC_NOT_AVAILABLE")

    def _p_composition(self):
        s = next(x for x in self.suppliers if x["state"] == HOME and x["n"] == 0) if any(
            x["state"] == HOME and x["n"] == 0 for x in self.suppliers) else self._sup(False)
        s["comp"] = True
        m = self._pick_month(); _, g, b = self._doc(m, s=s, rate=5)
        self.books.append(b); self._expect(m, b["no"], "BOOKS_ONLY_INELIGIBLE")

    def _p_import(self):
        m = self._pick_month()
        no = f"{self.R.randint(1000000, 9999999)}"
        d = m.replace(day=12)
        val = float(self.R.randint(5, 40) * 100000)
        self.twob.append(dict(month=m, section="IMPG", gstin="", name="", no=no, date=d, lines=[(18, val)], rcm="N", itc="Yes",
                              reason=None, kind="BOE", supplier_state=None))
        self.books.append(dict(vdate=d, vtype="Purchase", vno=self._vno(), name="Overseas Machines GmbH (Germany)", gstin="", no=no,
                               idate=d, lines=[(18, val)], rcm="N", elig="Capital Goods", ledger="Plant & Machinery - Import",
                               head=None, supplier_state=None, force_igst=True))
        self._expect(m, no, "MATCHED_IMPORT")

    def _p_multi_rate(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        g["lines"] = [(5, 40000.0), (18, 60000.0)]; b["lines"] = list(g["lines"])
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED")

    def _p_candidate(self):
        m = self._pick_month(); s, g, b = self._doc(m)
        n = g["no"]
        b["no"] = n[:-2] + n[-1] + n[-2] if n[-1] != n[-2] else n[:-1] + ("7" if n[-1] != "7" else "8")
        self.twob.append(g); self.books.append(b); self._expect(m, g["no"], "MATCHED_DOCNO")

    # ------------------------------------------------------------------ tax split
    @staticmethod
    def split(rate, taxable, inter):
        tax = round(taxable * rate / 100, 2)
        return (tax, 0.0, 0.0) if inter else (0.0, round(tax / 2, 2), round(tax / 2, 2))

    # ------------------------------------------------------------------ writers
    def write(self, folder, messy=False):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self._write_2b(folder / "gstr2b.xlsx")
        self._write_books(folder / "purchase_register.xlsx", messy)
        pd.DataFrame([dict(supplier=s["name"], gstin=s["gstin"], state_code=s["state"], composition_taxpayer="Y" if s["comp"] else "N")
                      for s in self.suppliers]).to_csv(folder / "vendor_master.csv", index=False)
        pd.DataFrame([dict(ledger=l, category=c, itc_policy="eligible", clause="", exception_evidence="")
                      for l, c in [("Purchase - Components", "Inputs"), ("Freight Inward - GTA", "GTA - RCM"),
                                   ("Plant & Machinery - Import", "Capital goods")]]).to_csv(folder / "ledger_master.csv", index=False)
        (folder / "org.json").write_text(json.dumps(dict(org_id=f"gst{self.seed}", name=f"GST Stress {self.seed} (synthetic)",
                                                         gstin=self.org_gstin, vendor_master="vendor_master.csv",
                                                         ledger_master="ledger_master.csv",
                                                         settings={"tolerance_taxable": 1.0, "tolerance_tax": 1.0})))
        return folder

    def _write_2b(self, path):
        wb = Workbook()
        wb.remove(wb.active)
        b2b_h1 = ["GSTIN of supplier", "Trade/Legal name", "Invoice Details", None, None, None, "Place of supply",
                  "Supply Attract Reverse Charge", "Rate(%)", "Taxable Value (₹)", "Tax Amount", None, None, None,
                  "GSTR-1/IFF/GSTR-5 Period", "GSTR-1/IFF/GSTR-5 Filing Date", "ITC Availability", "Reason", "Applicable % of Tax Rate", "Source"]
        b2b_h2 = [None, None, "Invoice number", "Invoice type", "Invoice Date", "Invoice Value(₹)", None, None, None, None,
                  "Integrated Tax(₹)", "Central Tax(₹)", "State/UT Tax(₹)", "Cess(₹)", None, None, None, None, None, None]
        cn_h1 = ["GSTIN of supplier", "Trade/Legal name", "Credit note/Debit note details", None, None, None, None, "Place of supply",
                 "Supply Attract Reverse Charge", "Rate(%)", "Taxable Value (₹)", "Tax Amount", None, None, None,
                 "GSTR-1/IFF/GSTR-5 Period", "GSTR-1/IFF/GSTR-5 Filing Date", "ITC Availability", "Reason", "Applicable % of Tax Rate"]
        cn_h2 = [None, None, "Note number", "Note type", "Note Supply type", "Note date", "Note Value (₹)", None, None, None, None,
                 "Integrated Tax(₹)", "Central Tax(₹)", "State/UT Tax(₹)", "Cess(₹)", None, None, None, None, None]
        im_h1 = ["Icegate Reference Date", "Port Code", "Bill of Entry Details", None, None, "Amount of tax (₹)", None, "Amended (Yes)"]
        im_h2 = [None, None, "Number", "Date", "Taxable Value", "Integrated Tax(₹)", "Cess(₹)", None]
        for m in MONTHS:
            for sec, h1, h2 in (("B2B", b2b_h1, b2b_h2), ("B2B-CDNR", cn_h1, cn_h2), ("IMPG", im_h1, im_h2)):
                ws = wb.create_sheet(f"{mlabel(m)} {sec}")
                ws.append(["Goods and Services Tax - GSTR 2B"]); ws.append([sec]); ws.append([]); ws.append([])
                ws.append(h1); ws.append(h2)
                docs = [g for g in self.twob if g["month"] == m and g["section"] == sec]
                if not docs:
                    ws.append(["No records"])
                for g in docs:
                    inter = (g["supplier_state"] or HOME) != HOME
                    val = sum(t + sum(self.split(r, t, inter)) for r, t in g["lines"])
                    for r, t in g["lines"]:
                        ig, cg, sg = self.split(r, t, inter)
                        if sec == "B2B":
                            ws.append([g["gstin"], g["name"], g["no"], "Regular", g["date"].strftime("%d-%m-%Y"), round(val, 2),
                                       STATES[HOME], g["rcm"], r, t, ig, cg, sg, 0, f"{m:%b'%y}", eom(m).strftime("%d-%m-%Y"),
                                       g["itc"], g["reason"], None, None])
                        elif sec == "B2B-CDNR":
                            ws.append([g["gstin"], g["name"], g["no"], "Credit Note", "Regular", g["date"].strftime("%d-%m-%Y"),
                                       round(val, 2), STATES[HOME], g["rcm"], r, t, ig, cg, sg, 0, f"{m:%b'%y}",
                                       eom(m).strftime("%d-%m-%Y"), g["itc"], g["reason"], None])
                        else:
                            ws.append([g["date"].strftime("%d-%m-%Y"), "INBLR4", g["no"], g["date"].strftime("%d-%m-%Y"), t, ig or round(t * r / 100, 2), 0, "No"])
        wb.save(path)

    def _write_books(self, path, messy):
        cols = ["Voucher Date", "Voucher Type", "Voucher No", "Party Name", "Party GSTIN", "Supplier Invoice No", "Supplier Invoice Date",
                "Place of Supply", "Purchase Ledger", "Taxable Value", "GST Rate %", "IGST", "CGST", "SGST", "Cess", "Gross Total",
                "Reverse Charge", "ITC Eligibility"]
        rows = []
        for b in sorted(self.books, key=lambda x: (x["vdate"], x["vno"])):
            inter = b.get("force_igst") or ((b["supplier_state"] or HOME) != HOME and not b.get("force_intra"))
            for r, t in b["lines"]:
                ig, cg, sg = self.split(r, abs(t), inter)
                sg_ = -1 if t < 0 else 1
                rows.append([b["vdate"].strftime("%d-%m-%Y"), b["vtype"], b["vno"], b["name"], b["gstin"] or None, b["no"],
                             b["idate"].strftime("%d-%m-%Y"), STATES[HOME], b["ledger"], t, r, sg_ * ig, sg_ * cg, sg_ * sg, 0,
                             round(t + sg_ * (ig + cg + sg), 2), b["rcm"], b["elig"]])
        df = pd.DataFrame(rows, columns=cols)
        wb = Workbook()
        ws = wb.active
        ws.title = "Purchase Register"
        ws.append(["GST STRESS TEST PRIVATE LIMITED"])
        ws.append([f"GSTIN: {self.org_gstin} | Purchase Register (GST) for 01-04-2026 to 30-09-2026"])
        ws.append([])
        if messy:
            alias = {"Supplier Invoice No": "Bill No", "Party GSTIN": "GSTIN/UIN", "Voucher Date": "Date",
                     "Taxable Value": "Assessable Value", "Party Name": "Particulars"}
            ws.append(["Branch"] + [alias.get(c, c).upper() for c in cols])
            half = len(df) // 2
            for i, row in enumerate(df.itertuples(index=False)):
                vals = list(row)
                vals[9] = f"{vals[9]:,.2f}"                     # numbers as text with commas
                ws.append(["Bengaluru"] + vals)
                if i == half:
                    ws.append([])                              # blank row
                    ws.append([None, "Sub Total"] + [None] * len(cols))
            ws.append([None, "Grand Total"] + [None] * (len(cols) - 1))
        else:
            ws.append(cols)
            for row in df.itertuples(index=False):
                ws.append(list(row))
            ws.append(["Total"] + [None] * (len(cols) - 1))
        wb.save(path)
