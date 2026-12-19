"""Command line: python -m gstiq run|evaluate ...

  python -m gstiq run data/samples/tech_apr_nov_2026 --out output.xlsx
  python -m gstiq run --gstr2b 2b.xlsx --pr pr.xlsx --vendor-master vm.csv --out output.xlsx
  python -m gstiq evaluate data/samples/tech_apr_nov_2026
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import Organisation
from .evaluation import score
from .pipeline import run
from .report import write_workbook


def _run_from_args(a):
    if a.org:
        org = Organisation.load(a.org)
        g, p = Path(a.org) / "gstr2b.xlsx", Path(a.org) / "purchase_register.xlsx"
    else:
        if not (a.gstr2b and a.pr):
            sys.exit("Give an organisation folder, or both --gstr2b and --pr")
        org, g, p = None, a.gstr2b, a.pr
    return run(g, p, org, vendor_master=a.vendor_master, ledger_master=a.ledger_master)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gstiq", description="GSTIQ — GSTR-2B vs purchase register reconciliation")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "evaluate"):
        sp = sub.add_parser(name)
        sp.add_argument("org", nargs="?", help="organisation folder with org.json, gstr2b.xlsx, purchase_register.xlsx")
        sp.add_argument("--gstr2b"), sp.add_argument("--pr")
        sp.add_argument("--vendor-master"), sp.add_argument("--ledger-master")
        if name == "run":
            sp.add_argument("--out", default="gstiq_reconciliation.xlsx")
    a = ap.parse_args(argv)
    res = _run_from_args(a)
    for rep in res.ingest:
        print(rep.summary())
    if a.cmd == "run":
        write_workbook(res, a.out)
        print(res.summary.tail(1).to_string(index=False))
        print(f"Written {a.out} (run {res.run_id})")
    else:
        key = Path(a.org) / "answer_key.xlsx"
        sc = score(res.detail, key)
        print(f"Accuracy {sc.correct}/{sc.expected} = {sc.accuracy:.1%}")
        if len(sc.misses):
            print(sc.misses.to_string(index=False))
        return 0 if sc.accuracy == 1 else 1


if __name__ == "__main__":
    sys.exit(main())
