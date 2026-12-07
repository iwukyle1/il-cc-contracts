"""Illinois Community College Board (ICCB) annual Salary Report, read for every college district.

The report (a PDF each spring) has, by district: full-time faculty salary range and average (Table 2),
part-time and overload rates (Table 5), salaries of the president and other top administrators (Table 16),
fringe benefits (Table 17), and the average raise for administrators, faculty, other professionals and
classified staff (Table 19). Each year's report is read once and kept in data/iccb.json; the extracted
text is kept in data/text/iccb/ so the reading can be checked.
"""
import datetime as dt, io, re

import requests

from common import DATA, UA, load, log, save

TABLES = {"t2": r"Table 2\b", "t3": r"Table 3\b", "t5": r"Table 5\b", "t7": r"Table 7\b", "t14": r"Table 14\b",
          "t16": r"Table 16\b", "t17": r"Table 17\b", "t19": r"Table 19\b", "t21": r"Table 21\b"}

def find_report(fy):
    yy = fy % 100
    cands = [f"https://www.iccb.org/wp-content/pdfs/reports/salaryrpt{yy:02d}.pdf"]
    for y in (fy, fy - 1):
        for m in range(12, 0, -1):
            cands.append(f"https://www.iccb.org/wp-content/uploads/{y}/{m:02d}/salaryrpt{yy:02d}.pdf")
    for u in cands:
        try:
            r = requests.get(u, headers=UA, timeout=60, stream=True)
            ok = r.status_code == 200 and r.raw.read(5) == b"%PDF-"
            r.close()
            if ok: return u
        except requests.RequestException:
            pass
    return None

NUM = r"\$?-?[\d,]+(?:\.\d+)?%?|—|-{1,2}|N/?A|n/a"

def _row(line):
    m = re.match(r"\s*(5\d\d)\s+([A-Z][A-Za-z .,'&/\-]+?)\*?\s+((?:(?:%s)\s*)+)$" % NUM, line)
    if not m: return None, None
    vals = []
    for t in re.findall(NUM, m.group(3)):
        t = t.replace("$", "").replace(",", "").replace("%", "")
        try: vals.append(float(t))
        except ValueError: vals.append(None)
    return m.group(1), vals

HEAD = re.compile(r"\bTable (\d+)\b")

def parse(pages):
    """Split the report into tables by their headings ("Table 16 ...") and read the district rows of each."""
    want = {int(k[1:]): k for k in TABLES}
    res, cur = {}, None
    for txt in pages:
        for line in txt.splitlines():
            h = HEAD.search(line)
            if h and not re.match(r"\s*5\d\d\s", line):
                n = int(h.group(1)); cur = want.get(n) if n in want else (None if n < 30 else cur)
                continue
            if not cur: continue
            g, v = _row(line)
            if g: res.setdefault(cur, {}).setdefault(g, v)
    return res

def update_iccb(meta, dry=False, years=5):
    from pypdf import PdfReader
    S = load("iccb.json", {"y": {}, "src": {}})
    today = dt.date.today()
    newest = today.year + (1 if today.month >= 7 else 0)
    out = []
    (DATA / "text" / "iccb").mkdir(parents=True, exist_ok=True)
    for fy in range(newest, newest - years - 1, -1):
        if str(fy) in S["y"]: continue
        u = find_report(fy)
        if not u:
            log(f"  ICCB salary report FY{fy}: not found"); continue
        try:
            b = requests.get(u, headers=UA, timeout=180).content
            pages = [(p.extract_text(extraction_mode="layout") or "") for p in PdfReader(io.BytesIO(b)).pages]
        except TypeError:
            pages = [(p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages]
        except Exception as e:
            log(f"  ICCB FY{fy}: {e}"); continue
        (DATA / "text" / "iccb" / f"salaryrpt{fy % 100:02d}.txt").write_text(
            "\n\f\n".join(pages), encoding="utf-8")
        t = parse(pages)
        n = len(t.get("t2", {}))
        S["y"][str(fy)] = t; S["src"][str(fy)] = u
        out.append(f"ICCB salary report FY{fy}: {n} districts in Table 2, {len(t.get('t16', {}))} in Table 16, "
                   f"{len(t.get('t19', {}))} in Table 19")
    if out and not dry:
        save("iccb.json", S)
    return out
