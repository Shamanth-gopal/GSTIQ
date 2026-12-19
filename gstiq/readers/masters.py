"""Optional organisation masters (vendor, ledger). CSV, XLSX or JSON."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def _load(path) -> pd.DataFrame:
    p = Path(path) if not hasattr(path, "read") else None
    name = (p.name if p else getattr(path, "name", "")).lower()
    if name.endswith((".xlsx", ".xls")):
        df = pd.read_excel(path)
    elif name.endswith(".json"):
        df = pd.read_json(path)
    else:
        df = pd.read_csv(path, dtype=str)
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df.fillna("")


def read_vendor_master(path) -> dict[str, dict]:
    """Keyed by GSTIN. Recognises a composition flag or a registration type containing 'composition'."""
    if path is None:
        return {}
    df = _load(path)
    out = {}
    for _, r in df.iterrows():
        g = str(r.get("gstin", "")).strip().upper()
        if not g:
            continue
        reg = str(r.get("registration_type", "")).lower()
        comp = str(r.get("composition_taxpayer", "")).strip().upper().startswith("Y") or "composition" in reg
        out[g] = dict(supplier=r.get("supplier", r.get("name", "")), composition=comp,
                      same_line_of_business=str(r.get("same_line_of_business", "")).upper().startswith("Y"))
    return out


def read_ledger_master(path) -> dict[str, dict]:
    """Keyed by ledger name (lower case): category, itc_policy (eligible / blocked / review), clause, exception evidence."""
    if path is None:
        return {}
    df = _load(path)
    out = {}
    for _, r in df.iterrows():
        led = str(r.get("ledger", "")).strip().lower()
        if led:
            out[led] = dict(category=r.get("category", ""), itc_policy=str(r.get("itc_policy", "")).lower(),
                            clause=r.get("clause", ""), exception_evidence=r.get("exception_evidence", ""))
    return out
