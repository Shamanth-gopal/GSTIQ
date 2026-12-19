"""Build the Summary, Blocked Credit, Action Tracker, Carry Forward and review-queue tables."""
from __future__ import annotations

import pandas as pd

from .models import Tax
from .normalize import next_period, period_label

BOOK_TREATMENT = "Charge the GST to expense / asset cost; no ITC ledger entry"


def _t(x) -> Tax:
    return x if isinstance(x, Tax) else Tax()


def build_tables(df: pd.DataFrame, periods: list[str]):
    target = period_label(next_period(periods[-1])) if periods else ""

    # Blocked Credit (blocked, probable, conflict)
    b_rows = []
    for _, r in df[df["_itc"].isin(["BLOCKED", "PROBABLE_BLOCKED", "CONFLICT"])].iterrows():
        scr = r.get("_blocked_screen")
        amt = _t(r["_blocked"]) if r["_itc"] == "BLOCKED" else _t(r["_held"])
        b_rows.append({
            "Month": r["Month"], "Case ID": r["Case ID"], "Supplier": r["Supplier"],
            "Doc no.": r["Doc no. (GSTR-2B)"] or r["Doc no. (books)"], "Status": r["ITC decision"],
            "Section 17(5) clause": getattr(scr, "clause", "") if scr is not None and not isinstance(scr, float) else "",
            "Rule IDs": ", ".join(x for x in r["Rule IDs"].split(", ") if x.startswith("BC")),
            "Evidence": "; ".join(getattr(scr, "evidence", [])) if scr is not None and not isinstance(scr, float) else r["Evidence"],
            "Exception tested": getattr(scr, "exception", "") if scr is not None and not isinstance(scr, float) else "",
            "IGST": amt.igst, "CGST": amt.cgst, "SGST": amt.sgst, "Cess": amt.cess, "Total": amt.total,
            "Books treatment": BOOK_TREATMENT if r["_itc"] == "BLOCKED" else "Hold the ITC until the reviewer decides",
            "Source": r["Source (books)"] or r["Source (GSTR-2B)"],
        })
    blocked = pd.DataFrame(b_rows)

    # Action Tracker
    open_rows = df[df["Status"] == "Open"]
    a_rows = []
    for _, r in open_rows.iterrows():
        stake = r["ITC held"] or r["ITC blocked"] or r["ITC not available"] or r["RCM tax liability"] or \
            abs(r["Tax difference 2B − books"] or 0) or (r["CGST (books)"] or 0) + (r["SGST (books)"] or 0) + (r["IGST (books)"] or 0)
        a_rows.append({"Owner": r["Owner"], "Month raised": r["Month"], "Case ID": r["Case ID"], "Supplier": r["Supplier"],
                       "Doc no.": r["Doc no. (GSTR-2B)"] or r["Doc no. (books)"],
                       "Issue": f"{r['Match result']} · {r['ITC decision']}", "Action": r["Action"],
                       "ITC at stake (₹)": round(float(stake), 2), "Target month": target, "Status": "Open"})
    actions = pd.DataFrame(a_rows)
    if not actions.empty:
        order = {"Vendor": 0, "Books": 1, "Reviewer": 2, "Tax": 3}
        actions = actions.sort_values(["Owner", "ITC at stake (₹)"], key=lambda s: s.map(order) if s.name == "Owner" else -s).reset_index(drop=True)

    # Carry Forward: everything held, with how (or whether) it was resolved later
    c_rows = []
    held = df[df["ITC held"] > 0.004]
    for cid, grp in held.groupby("Case ID", sort=False):
        r = grp.iloc[-1]
        later = df[(df["Case ID"] == cid) & (df["_period"] > r["_period"])]
        st = r["Status"]
        resolution = st if st.startswith("Resolved") else ("Open" if st == "Open" else "Closed")
        look = {"Vendor": "Supplier's GSTR-1 / amendment in the next GSTR-2B", "Books": "Invoice booked / books corrected",
                "Reviewer": "Reviewer decision"}.get(r["Owner"], "Later GSTR-2B and books")
        c_rows.append({"Case ID": cid, "Supplier": r["Supplier"], "Doc no.": r["Doc no. (GSTR-2B)"] or r["Doc no. (books)"],
                       "Held since": grp.iloc[0]["Month"], "Why held": r["ITC decision"], "Look for": look,
                       "ITC held (₹)": round(float(grp["ITC held"].iloc[-1]), 2), "Resolution": resolution})
    carry = pd.DataFrame(c_rows)
    if not carry.empty:
        carry = carry.sort_values(["Resolution", "Held since"]).reset_index(drop=True)

    # Summary by month
    s_rows = []
    for p in periods:
        m = df[df["_period"] == p]
        two_b = sum(r["_g"].tax.total * r["_sign"] for _, r in m.iterrows()
                    if r["_g"] is not None and not isinstance(r["_g"], float) and r["_g"].period == p and not r["_g"].is_amendment)
        two_b += sum(_t(x).total for x in m.get("_amend_diff", pd.Series(dtype=object)) if isinstance(x, Tax))
        books = sum(r["_b"].tax.total * r["_sign"] for _, r in m.iterrows()
                    if r["_b"] is not None and not isinstance(r["_b"], float) and r["_b"].period == p)
        claim = sum(_t(x).total for x in m["_claim"])
        rev = sum(_t(x).total for x in m["_reverse"])
        blk = m["ITC blocked"].sum()
        op = m[m["Status"] == "Open"]
        s_rows.append({
            "Month": period_label(p), "ITC as per GSTR-2B": round(two_b, 2), "ITC as per books": round(books, 2),
            "ITC screened (net)": round(claim - blk - rev, 2), "Blocked u/s 17(5)": round(blk, 2),
            "Not available (4(D)(2))": round(m["ITC not available"].sum(), 2), "Held / deferred": round(m["ITC held"].sum(), 2),
            "Credit-note reversal": round(rev, 2), "RCM taxable base": round(m["RCM taxable base"].sum(), 2),
            "RCM tax payable in cash": round(m["RCM tax liability"].sum(), 2), "Documents": len(m),
            "Open actions": len(op), "ITC at stake in open actions": round(float(op["ITC held"].sum() + op["ITC blocked"].sum() + op["ITC not available"].sum()), 2),
        })
    summary = pd.DataFrame(s_rows)
    if not summary.empty:
        tot = summary.drop(columns=["Month"]).sum(numeric_only=True).round(2)
        summary = pd.concat([summary, pd.DataFrame([{"Month": "Total", **tot.to_dict()}])], ignore_index=True)
        summary[["Documents", "Open actions"]] = summary[["Documents", "Open actions"]].astype(int)

    # Review queue (FR-14)
    r_rows = []
    for _, r in df[df.get("_review_key").notna()].iterrows() if "_review_key" in df else []:
        kind = "Suggested match" if not str(r["_review_key"]).startswith("BLK|") else "Section 17(5) signal"
        r_rows.append({"Review key": r["_review_key"], "Type": kind, "Month": r["Month"], "Case ID": r["Case ID"],
                       "Supplier": r["Supplier"], "Doc no. (GSTR-2B)": r["Doc no. (GSTR-2B)"], "Doc no. (books)": r["Doc no. (books)"],
                       "Suggestion": "Accept the match" if kind == "Suggested match" else r["ITC decision"],
                       "Evidence": r["Evidence"], "ITC at stake (₹)": round(float(r["ITC held"]), 2)})
    reviews = pd.DataFrame(r_rows)
    return blocked, actions, carry, summary, reviews
