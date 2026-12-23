"""GSTIQ interactive demo.  Run:  streamlit run app/streamlit_app.py"""
from __future__ import annotations

import sys
import tempfile
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gstiq import RULE_VERSION, __version__  # noqa: E402
from gstiq.config import Organisation, Settings  # noqa: E402
from gstiq.evaluation import score  # noqa: E402
from gstiq.normalize import gstin_valid  # noqa: E402
from gstiq.pipeline import InputError, run  # noqa: E402
from gstiq.report import detail_view, write_workbook  # noqa: E402

SAMPLES = ROOT / "data" / "samples"
st.set_page_config(page_title="GSTIQ — Intelligent GST Reconciliation", page_icon="📊", layout="wide")
st.markdown("<style>[data-testid='stMetricValue']{font-size:1.6rem;}"
            "[data-testid='stMetricLabel'] p{white-space:normal;}"
            "[data-testid='stMetricDelta']{font-size:0.8rem;}</style>", unsafe_allow_html=True)
st.markdown("""<style>
div[data-testid="stMetricValue"] {font-size: 1.45rem;}
.small {color:#5b6573;font-size:0.86rem}
.badge {display:inline-block;padding:2px 10px;border-radius:12px;background:#E2EFDA;color:#1e5b1e;font-weight:600;font-size:0.85rem}
</style>""", unsafe_allow_html=True)


def inr(x: float) -> str:
    """Indian digit grouping: 12,34,567."""
    x = float(x or 0)
    n = f"{abs(x):.0f}"
    if len(n) > 3:
        last3, rest = n[-3:], n[:-3]
        rest = ",".join([rest[max(0, i - 2):i] for i in range(len(rest), 0, -2)][::-1])
        n = rest + "," + last3
    return ("-₹" if x < 0 else "₹") + n


# ------------------------------------------------------------------ organisation workspace (FR-13)
if "orgs" not in st.session_state:
    st.session_state.orgs = {}


def workspace(org_id: str) -> dict:
    return st.session_state.orgs.setdefault(org_id, {"decisions": {}, "audit": [], "result": None})


samples = {Organisation.load(p).name: p for p in sorted(SAMPLES.glob("*/org.json")) for p in [p.parent]}

with st.sidebar:
    st.markdown("## GSTIQ")
    st.caption("Intelligent GST Reconciliation · GSTR-2B vs purchase register")
    _tpl = ROOT / "templates" / "purchase_register_template.xlsx"
    if _tpl.exists():
        st.download_button("Purchase register template (.xlsx)", _tpl.read_bytes(), file_name="purchase_register_template.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch",
                           help="One layout for GSTIQ and TDSIQ: fill it from your books, then upload it here.")
    choice = st.radio("Organisation", list(samples) + ["Your own files (upload)"], index=1 if len(samples) > 1 else 0)
    uploaded = choice.endswith("(upload)")
    if not uploaded:
        folder = samples[choice]
        org = Organisation.load(folder)
        inputs = dict(g=folder / "gstr2b.xlsx", p=folder / "purchase_register.xlsx", vm=None, lm=None, key=folder / "answer_key.xlsx")
        st.caption(f"GSTIN {org.gstin} · synthetic data")
    else:
        name = st.text_input("Organisation name", "My organisation")
        gstin = st.text_input("Organisation GSTIN", "").strip().upper()
        if gstin and not gstin_valid(gstin):
            st.warning("That GSTIN fails the format or check-digit test.")
        g_up = st.file_uploader("GSTR-2B (portal Excel)", type=["xlsx"])
        p_up = st.file_uploader("Purchase register (template layout)", type=["xlsx"])
        vm_up = st.file_uploader("Vendor master (optional)", type=["csv", "xlsx", "json"])
        lm_up = st.file_uploader("Ledger master (optional)", type=["csv", "xlsx", "json"])
        org = Organisation(org_id="upload-" + (gstin or name).lower().replace(" ", "-"), name=name, gstin=gstin)
        tmp = Path(tempfile.gettempdir()) / "gstiq_uploads" / org.org_id
        tmp.mkdir(parents=True, exist_ok=True)

        def save(f, fname):
            if f is None:
                return None
            p = tmp / fname
            p.write_bytes(f.getvalue())
            return p
        inputs = dict(g=save(g_up, "gstr2b.xlsx"), p=save(p_up, "purchase_register.xlsx"),
                      vm=save(vm_up, "vendor_master" + Path(vm_up.name).suffix if vm_up else ""),
                      lm=save(lm_up, "ledger_master" + Path(lm_up.name).suffix if lm_up else ""), key=None)
    with st.expander("Settings"):
        t1 = st.number_input("Tolerance — taxable value (₹)", 0.0, 100.0, float(org.settings.tolerance_taxable), 0.5)
        t2 = st.number_input("Tolerance — per tax head (₹)", 0.0, 100.0, float(org.settings.tolerance_tax), 0.5)
        org.settings = Settings(tolerance_taxable=t1, tolerance_tax=t2)
    ready = bool(inputs["g"] and inputs["p"])
    go = st.button("Run reconciliation", type="primary", width="stretch", disabled=not ready)
    st.markdown(f"<div class='small'>Engine {__version__} · rules {RULE_VERSION}</div>", unsafe_allow_html=True)

ws = workspace(org.org_id)


def do_run():
    ws["result"] = run(inputs["g"], inputs["p"], org, vendor_master=inputs["vm"], ledger_master=inputs["lm"],
                       decisions=ws["decisions"])
    ws["result"].audit = list(ws["audit"])
    ws["inputs"] = inputs


if go or (ws["result"] is None and not uploaded):
    with st.spinner("Reading, matching and screening…"):
        try:
            do_run()
        except InputError as e:
            ws["result"] = None
            st.error(str(e))
            st.stop()

res = ws["result"]
st.title("GSTIQ — Intelligent GST Reconciliation")
if res is None:
    st.info("Upload a GSTR-2B workbook and a purchase register in the sidebar, then run the reconciliation. "
            "Or pick one of the two synthetic organisations to see a full run.")
    st.stop()

periods = res.periods
st.markdown(f"**{res.org.name}** · {res.summary.iloc[0]['Month']} to {res.summary.iloc[-2]['Month']} · "
            f"run `{res.run_id}` · <span class='small'>{res.run_at}</span>", unsafe_allow_html=True)
for rep in res.ingest:
    for issue in rep.issues:
        st.error(issue)

tot = res.summary.iloc[-1]
c = st.columns(3)
c[0].metric("Documents", f"{int(tot['Documents'])}")
c[1].metric("ITC as per GSTR-2B", inr(tot["ITC as per GSTR-2B"]))
c[2].metric("ITC screened (net)", inr(tot["ITC screened (net)"]))
c = st.columns(3)
c[0].metric("Blocked u/s 17(5)", inr(tot["Blocked u/s 17(5)"]))
c[1].metric("Held / deferred", inr(tot["Held / deferred"]))
c[2].metric("Open actions", f"{int(tot['Open actions'])}")

key_path = (ws.get("inputs") or inputs).get("key")
if key_path and Path(key_path).exists():
    sc = score(res.detail, key_path)
    st.markdown(f"<span class='badge'>Answer key: {sc.correct}/{sc.expected} rows correct ({sc.accuracy:.1%})</span>",
                unsafe_allow_html=True)

xlsx = write_workbook(res)
st.download_button("Download reconciliation workbook (6 sheets)", xlsx, file_name=f"GSTIQ_{res.org.org_id}_{res.run_id}.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

tabs = st.tabs(["Overview", "Recon detail", "Blocked credit", "RCM", "Review queue", "Action tracker", "Carry forward",
                "Data quality", "Answer key"])

# ------------------------------------------------------------------ Overview
with tabs[0]:
    s = res.summary[res.summary["Month"] != "Total"].copy()
    order = list(s["Month"])
    long = s.melt(id_vars="Month", value_vars=["ITC as per GSTR-2B", "ITC as per books", "ITC screened (net)"], var_name="Measure", value_name="₹")
    left, right = st.columns([3, 2])
    with left:
        st.markdown("##### ITC by month: GSTR-2B, books and screened")
        st.altair_chart(alt.Chart(long).mark_bar().encode(
            x=alt.X("Month:N", sort=order, title=None), xOffset="Measure:N",
            y=alt.Y("₹:Q", title="₹", axis=alt.Axis(format="~s")),
            color=alt.Color("Measure:N", scale=alt.Scale(range=["#1F3864", "#8EA9DB", "#2E7D32"]), legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Month", "Measure", alt.Tooltip("₹:Q", format=",.0f")]).properties(height=320), width="stretch")
    with right:
        st.markdown("##### Where the difference sits")
        parts = pd.DataFrame({"Bucket": ["Blocked u/s 17(5)", "Not available", "Held / deferred", "Credit-note reversal"],
                              "₹": [tot["Blocked u/s 17(5)"], tot["Not available (4(D)(2))"], tot["Held / deferred"], tot["Credit-note reversal"]]})
        st.altair_chart(alt.Chart(parts).mark_bar(color="#C0504D").encode(
            y=alt.Y("Bucket:N", sort="-x", title=None), x=alt.X("₹:Q", axis=alt.Axis(format="~s")),
            tooltip=["Bucket", alt.Tooltip("₹:Q", format=",.0f")]).properties(height=320), width="stretch")
    st.markdown("##### Match results by month")
    mix = res.detail.groupby(["Month", "Match result"], sort=False).size().reset_index(name="Documents")
    st.altair_chart(alt.Chart(mix).mark_bar().encode(
        x=alt.X("Month:N", sort=order, title=None), y="Documents:Q",
        color=alt.Color("Match result:N", legend=alt.Legend(orient="right", title=None)),
        tooltip=["Month", "Match result", "Documents"]).properties(height=300), width="stretch")
    st.dataframe(res.summary, hide_index=True, width="stretch")

# ------------------------------------------------------------------ Detail
with tabs[1]:
    view = detail_view(res.detail)
    f1, f2, f3, f4 = st.columns(4)
    months = f1.multiselect("Month", order)
    mres = f2.multiselect("Match result", sorted(view["Match result"].unique()))
    itc = f3.multiselect("ITC decision", sorted(view["ITC decision"].unique()))
    q = f4.text_input("Search supplier / document")
    v = view
    if months:
        v = v[v["Month"].isin(months)]
    if mres:
        v = v[v["Match result"].isin(mres)]
    if itc:
        v = v[v["ITC decision"].isin(itc)]
    if q:
        m = v["Supplier"].str.contains(q, case=False) | v["Doc no. (GSTR-2B)"].str.contains(q, case=False) | v["Doc no. (books)"].str.contains(q, case=False)
        v = v[m]
    show_all = st.toggle("Show all columns", value=False)
    compact = ["Month", "Supplier", "Doc no. (GSTR-2B)", "Doc no. (books)", "Match result", "ITC decision", "ITC held",
               "ITC blocked", "ITC not available", "GSTR-3B table", "Owner", "Status", "Case ID"]
    v = v if show_all else v[compact]
    st.caption(f"{len(v)} of {len(view)} rows. Select a row to see its evidence.")
    ev = st.dataframe(v, hide_index=True, width="stretch", height=min(420, 40 + 35 * max(len(v), 1)), on_select="rerun", selection_mode="single-row",
                      column_config={"Evidence": st.column_config.TextColumn(width="large")})
    sel = ev.selection.rows if ev and hasattr(ev, "selection") else []
    if sel:
        r = view.loc[v.index[sel[0]]]
        with st.container(border=True):
            st.markdown(f"**{r['Supplier']}** · {r['Doc no. (GSTR-2B)'] or r['Doc no. (books)']} · {r['Month']} · case `{r['Case ID']}`")
            a, b = st.columns(2)
            a.markdown(f"**Match:** {r['Match result']} ({r['Match rule'] or '—'})  \n**ITC:** {r['ITC decision']}  \n**Rules:** {r['Rule IDs']}")
            b.markdown(f"**GSTR-3B:** {r['GSTR-3B table'] or '—'}  \n**Owner:** {r['Owner'] or '—'} · **Status:** {r['Status']}  \n**Action:** {r['Action'] or '—'}")
            for e in str(r["Evidence"]).split("; "):
                if e:
                    st.markdown(f"- {e}")
            st.caption(f"Source — GSTR-2B: {r['Source (GSTR-2B)'] or '—'} · Books: {r['Source (books)'] or '—'}")

# ------------------------------------------------------------------ Blocked
with tabs[2]:
    st.caption("GSTR-2B shows these as ITC Availability = Yes. Evidence comes from the books and the masters (rules BC-01 to BC-13).")
    st.dataframe(res.blocked, hide_index=True, width="stretch",
                 column_config={"Evidence": st.column_config.TextColumn(width="large")})

# ------------------------------------------------------------------ RCM
with tabs[3]:
    rc = res.detail[res.detail["RCM tax liability"] > 0]
    a, b = st.columns(2)
    a.metric("RCM taxable base", inr(rc["RCM taxable base"].sum()))
    b.metric("RCM tax payable in cash", inr(rc["RCM tax liability"].sum()))
    st.dataframe(rc[["Month", "Supplier", "Doc no. (GSTR-2B)", "Doc no. (books)", "GSTIN (books)", "RCM taxable base",
                     "RCM tax liability", "GSTR-3B table", "ITC decision", "Evidence", "Status"]],
                 hide_index=True, width="stretch", column_config={"Evidence": st.column_config.TextColumn(width="large")})

# ------------------------------------------------------------------ Review queue (FR-14)
with tabs[4]:
    st.caption("Suggested matches and 17(5) signals are never decided automatically. Record a decision, then re-run.")
    rq = res.reviews.copy()
    if rq.empty:
        st.success("Nothing waiting for review.")
    else:
        rq.insert(0, "Decision", "—")
        reviewer = st.text_input("Reviewer name", "Reviewer")
        edited = st.data_editor(rq, hide_index=True, width="stretch", key=f"rev-{org.org_id}-{res.run_id}",
                                column_config={"Decision": st.column_config.SelectboxColumn(
                                    options=["—", "Accept match", "Reject match", "Confirm blocked", "Clear signal"], required=True),
                                    "Review key": None},
                                disabled=[c for c in rq.columns if c != "Decision"])
        why = st.text_input("Reason (saved with each decision)", "")
        if st.button("Apply decisions and re-run", type="primary"):
            n = 0
            for _, r in edited.iterrows():
                d = {"Accept match": "accept", "Reject match": "reject", "Confirm blocked": "confirm", "Clear signal": "clear"}.get(r["Decision"])
                if d:
                    prior = ws["decisions"].get(r["Review key"], "none")
                    ws["decisions"][r["Review key"]] = d
                    ws["audit"].append(dict(when=datetime.now().strftime("%Y-%m-%d %H:%M"), who=reviewer, key=r["Review key"],
                                            prior=prior, decision=d, why=why or "—"))
                    n += 1
            if n:
                do_run()
                st.rerun()
    if ws["audit"]:
        st.markdown("##### Decision log")
        st.dataframe(pd.DataFrame(ws["audit"]), hide_index=True, width="stretch")

with tabs[5]:
    st.dataframe(res.actions, hide_index=True, width="stretch",
                 column_config={"Issue": st.column_config.TextColumn(width="large"), "Action": st.column_config.TextColumn(width="large")})
with tabs[6]:
    st.dataframe(res.carry, hide_index=True, width="stretch")

# ------------------------------------------------------------------ Data quality (FR-01)
with tabs[7]:
    for rep in res.ingest:
        st.markdown(f"**{rep.kind}** — {rep.summary()}")
        st.dataframe(pd.DataFrame(rep.sheets), hide_index=True, width="stretch", height=200)
        if rep.excluded_rows:
            st.markdown("Excluded rows")
            st.dataframe(pd.DataFrame(rep.excluded_rows), hide_index=True, width="stretch")

# ------------------------------------------------------------------ Answer key
with tabs[8]:
    if key_path and Path(key_path).exists():
        st.markdown(f"The synthetic sample ships with an answer key of {sc.expected} expected findings. "
                    f"The engine reproduces **{sc.correct}** of them.")
        if len(sc.misses):
            st.dataframe(sc.misses, hide_index=True, width="stretch")
        else:
            st.success("Every planted case is found.")
    else:
        st.info("Answer keys exist only for the synthetic samples.")

st.divider()
st.caption("Screening tool on synthetic data. Results are not a legal opinion on ITC entitlement; rules are versioned and must be "
           "checked against the law and notifications for the period.")
