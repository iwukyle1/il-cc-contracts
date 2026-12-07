#!/usr/bin/env python3
"""Refresh everything the Contract Finder shows. Run by .github/workflows/update.yml.

Jobs (each runs on its own; if one fails the others still run and the site keeps the last good data):
  ipeds       faculty (full- and part-time), salaries by rank, enrollment, tuition and finances (federal IPEDS)
  contracts   crawl every district website for posted bargaining agreements; note new/changed ones
  iccb        ICCB annual Salary Report: faculty pay range, president and top administrator pay, raises, benefits
  ipedshist   the IPEDS figures for each of the last few years (trends)
  ielrb       IELRB decisions, arbitration awards and posted final offers that name each college
  news        news headlines about each college's misuse of money in the last 5 years

Usage:  python scripts/update.py [--only ipeds,contracts,iccb,ipedshist,ielrb,news] [--districts 1704020,1733270]
                                 [--dry-run]
"""
import argparse, datetime as dt, sys, traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load, log, save
import contracts, iccb, ielrb, ipeds, news

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="ipeds,contracts,iccb,ipedshist,ielrb,news")
    ap.add_argument("--districts", default="", help="comma-separated district numbers (e.g. 524); only crawl these")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=12)
    a = ap.parse_args()
    meta = load("meta.json", {})
    meta["errors"] = []
    changes = meta.get("changes", [])
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    ids = {x.strip() for x in a.districts.split(",") if x.strip()} or None
    jobs = [
        ("ipeds", lambda: ipeds.update_ipeds(meta, a.dry_run)),
        ("contracts", lambda: contracts.update_contracts(meta, a.dry_run, only=ids, workers=a.workers)),
        ("iccb", lambda: iccb.update_iccb(meta, a.dry_run)),
        ("ipedshist", lambda: ipeds.update_ipeds_hist(meta, a.dry_run)),
        ("ielrb", lambda: ielrb.update_ielrb(meta, a.dry_run, college=True)),
        ("news", lambda: news.update_news(meta, a.dry_run, college=True)),
    ]
    for name, fn in jobs:
        if name not in only: continue
        log(f"== {name}")
        try:
            for line in fn() or []:
                log("  " + line)
                changes.insert(0, f"{dt.date.today()} {line}")
        except Exception as e:
            traceback.print_exc()
            meta["errors"].append(f"{name}: {e}")
    meta["updated"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta["changes"] = changes[:80]
    if not a.dry_run:
        save("meta.json", meta, pretty=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
