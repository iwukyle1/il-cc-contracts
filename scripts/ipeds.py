"""Faculty, pay, enrollment, tuition and finance figures for Illinois's public community colleges.

Sources (federal IPEDS data, which every college must report each year):
  * Urban Institute Education Data API (a clean copy of IPEDS): student-faculty ratio, full-time faculty
    salaries by rank, enrollment, tuition, finance.
  * NCES IPEDS "Employees by Assigned Position" file: full-time and part-time (adjunct) instructional staff.

Each figure is checked for the newest year available, so new years flow in on their own when published.
College figures are added up to the 39 community college districts (City Colleges of Chicago has 7 colleges,
Illinois Eastern has 4).
"""
import csv, datetime as dt, io, time, zipfile
import requests

from common import UA, get, load, log, save, today

API = "https://educationdata.urban.org/api/v1/college-university/ipeds/"
NCES = "https://nces.ed.gov/ipeds/datacenter/data/"
RANKS = {1: "Professor", 2: "Associate professor", 3: "Assistant professor", 4: "Instructor", 5: "Lecturer", 6: "No academic rank"}

# what the site shows, in this order (district values)
KEYS = ["hc", "fte", "sfr", "ftfac", "ptfac", "ptpct", "fteper", "sal", "sal1", "sal2", "sal3", "sal4", "sal5", "sal6",
        "empft", "emppt", "nonins", "tuifee", "credhr", "instrfte", "totfte", "instrpct", "salben", "state", "local",
        "tuitrev", "netpos", "netpospct"]

def api(ep, unitid, tries=4):
    url = f"{API}{ep}{'&' if '?' in ep else '?'}unitid={unitid}"
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=60)
            if r.status_code == 200: return r.json().get("results", [])
            if r.status_code == 404: return []
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"Education Data API did not answer: {url}")

def newest_year(ep_fmt, probe, start=None):
    """Newest year an endpoint has data for (probing one college)."""
    y = start or dt.date.today().year
    for yr in range(y, y - 5, -1):
        if api(ep_fmt.format(y=yr), probe): return yr
    raise RuntimeError(f"no recent year found for {ep_fmt}")

def eap_counts(ids):
    """{unitid: (instructional FT, instructional PT, all employees FT, all employees PT), year}"""
    y = dt.date.today().year
    for yr in range(y, y - 5, -1):
        r = requests.get(f"{NCES}EAP{yr}.zip", headers=UA, timeout=120)
        if r.status_code != 200 or r.content[:2] != b"PK": continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        rv = [n for n in names if "_rv" in n.lower()]          # NCES's revised file, when there is one
        name = (rv or names)[0]
        out = {}
        for row in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="latin-1")):
            u = (row.get("UNITID") or "").strip()
            if u not in ids: continue
            cat = (row.get("EAPCAT") or "").strip()
            if cat not in ("21000", "10000"): continue
            n = lambda k: int(float(row.get(k) or 0) or 0) if (row.get(k) or "").strip() else 0
            o = out.setdefault(u, [0, 0, 0, 0])
            if cat == "21000": o[0], o[1] = n("EAPFT"), n("EAPPT")
            else: o[2], o[3] = n("EAPFT"), n("EAPPT")
        if out: return out, yr
    raise RuntimeError("no IPEDS Employees by Assigned Position file found on nces.ed.gov")

def college_figures(u, yrs):
    v = {}
    sfr = api(f"student-faculty-ratio/{yrs['enr']}/", u)
    v["sfr"] = (sfr[0] or {}).get("student_faculty_ratio") if sfr else None
    fte = api(f"enrollment-full-time-equivalent/{yrs['enr']}/undergraduate/", u)
    v["fte"] = fte[0].get("est_fte") if fte else None
    hc = api(f"enrollment-headcount/{yrs['enr']}/undergraduate/?race=99&sex=99", u)
    hc = [h for h in hc if h.get("ftpt") == 99 and h.get("degree_seeking") == 99 and h.get("class_level") == 99]
    v["hc"] = hc[0].get("headcount") if hc else None
    v["ranks"] = {}
    for s in api(f"salaries-instructional-staff/{yrs['sal']}/?sex=99&contract_length=99", u):
        c, o = s.get("instruc_staff_count"), s.get("salary_outlays")
        if c and c > 0 and o and o > 0: v["ranks"][s["academic_rank"]] = [c, o]
    non = [x for x in api(f"salaries-noninstructional-staff/{yrs['sal']}/", u) if x.get("staff_category") == 99]
    v["nonins"] = non[0].get("noninstruc_staff_count") if non else None
    t = [x for x in api(f"academic-year-tuition/{yrs['tui']}/", u) if x.get("tuition_type") == 2]   # in-district
    v["tuifee"] = t[0].get("tuition_fees_ft") if t else None
    v["credhr"] = t[0].get("credit_hour_charge_pt") if t else None
    f = api(f"finance/{yrs['fin']}/", u)
    f = f[0] if f else {}
    pos = lambda k: f.get(k) if isinstance(f.get(k), (int, float)) and f.get(k) != -1 and f.get(k) != -2 else None
    v["fin"] = {k: pos(k) for k in ("exp_instruc_total", "exp_total_current", "exp_total_salaries", "exp_total_benefits",
                                     "rev_appropriations_state", "rev_appropriations_local", "rev_tuition_fees_gross",
                                     "net_position_end", "est_fte")}
    for k in ("sfr", "fte", "hc", "nonins", "tuifee", "credhr"):
        if isinstance(v[k], (int, float)) and v[k] < 0: v[k] = None
    return v

def add(*xs):
    xs = [x for x in xs if isinstance(x, (int, float))]
    return sum(xs) if xs else None

def district_values(cols, eap):
    """Combine the colleges of one district."""
    g = lambda k: [c.get(k) for c in cols]
    hc, fte = add(*g("hc")), add(*g("fte"))
    w = [(c.get("sfr"), c.get("fte")) for c in cols if c.get("sfr") and c.get("fte")]
    sfr = round(sum(a * b for a, b in w) / sum(b for _, b in w), 1) if w else None
    ft = add(*[e[0] for e in eap]); pt = add(*[e[1] for e in eap])
    eft = add(*[e[2] for e in eap]); ept = add(*[e[3] for e in eap])
    ranks = {}
    for c in cols:
        for r, (n, o) in c["ranks"].items():
            a = ranks.setdefault(int(r), [0, 0]); a[0] += n; a[1] += o
    avg = lambda r: round(ranks[r][1] / ranks[r][0]) if r in ranks and ranks[r][0] else None
    fin = lambda k: add(*[c["fin"].get(k) for c in cols])
    ffte = fin("est_fte") or fte
    instr, tot = fin("exp_instruc_total"), fin("exp_total_current")
    netpos = fin("net_position_end")
    tf = next((c["tuifee"] for c in cols if c.get("tuifee")), None)
    ch = next((c["credhr"] for c in cols if c.get("credhr")), None)
    per = lambda x: round(x / ffte) if x and ffte else None
    return [hc, fte, sfr, ft, pt, round(100 * pt / (ft + pt), 1) if ft is not None and pt is not None and ft + pt else None,
            round(fte / ft, 1) if fte and ft else None, avg(99), avg(1), avg(2), avg(3), avg(4), avg(5), avg(6),
            eft, ept, add(*g("nonins")), tf, ch, per(instr), per(tot),
            round(100 * instr / tot, 1) if instr and tot else None,
            round(100 * (add(fin("exp_total_salaries"), fin("exp_total_benefits")) or 0) / tot, 1) if tot else None,
            fin("rev_appropriations_state"), fin("rev_appropriations_local"), fin("rev_tuition_fees_gross"),
            netpos, round(100 * netpos / tot, 1) if netpos is not None and tot else None]

def update_ipeds(meta, dry=False):
    dist = load("districts.json", {})
    ids = {u for d in dist.values() for u in d["col"]}
    probe = "147378"
    yrs = {"enr": newest_year("student-faculty-ratio/{y}/", probe),
           "sal": newest_year("salaries-instructional-staff/{y}/?sex=99&contract_length=99", probe),
           "tui": newest_year("academic-year-tuition/{y}/", probe),
           "fin": newest_year("finance/{y}/", probe)}
    eap, yrs["eap"] = eap_counts(ids)
    old = load("ipeds.json", {})
    if old.get("yrs") == yrs and old.get("checked", "") >= today()[:7]:
        return []                                       # nothing new this month
    log(f"  IPEDS years: {yrs}")
    cols = {u: college_figures(u, yrs) for u in sorted(ids)}
    d, cd = {}, {}
    for g, v in dist.items():
        cl = [cols[u] for u in v["col"]]
        d[g] = district_values(cl, [eap.get(u, [None] * 4) for u in v["col"]])
        v["e"] = d[g][0]
        if len(v["col"]) > 1:
            for u, c in zip(v["col"], cl):
                cd[u] = district_values([c], [eap.get(u, [None] * 4)])
    if sum(1 for x in d.values() if x[0]) < 30:
        raise RuntimeError("IPEDS: fewer than 30 districts have enrollment; keeping the old data")
    if not dry:
        save("ipeds.json", {"yrs": yrs, "k": KEYS, "d": d, "col": cd, "checked": today()})
        save("districts.json", dist)
    meta["ipeds_years"] = yrs
    return [f"IPEDS figures updated (enrollment {yrs['enr']}, salaries {yrs['sal']}, staff {yrs['eap']}, "
            f"tuition {yrs['tui']}, finance {yrs['fin']}) for {len(d)} districts"]


# ----------------------------------------------------------------- history (trends)
def eap_year(ids, yr):
    """Faculty counts for one past fall, from NCES's Employees by Assigned Position file ({} if not found)."""
    try:
        r = requests.get(f"{NCES}EAP{yr}.zip", headers=UA, timeout=180)
        if r.status_code != 200 or r.content[:2] != b"PK": return {}
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        name = ([n for n in names if "_rv" in n.lower()] or names)[0]
        out = {}
        for row in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="latin-1")):
            u = (row.get("UNITID") or "").strip()
            if u not in ids: continue
            cat = (row.get("EAPCAT") or "").strip()
            if cat not in ("21000", "10000"): continue
            n = lambda k: int(float(row.get(k) or 0) or 0) if (row.get(k) or "").strip() else 0
            o = out.setdefault(u, [0, 0, 0, 0])
            if cat == "21000": o[0], o[1] = n("EAPFT"), n("EAPPT")
            else: o[2], o[3] = n("EAPFT"), n("EAPPT")
        return out
    except Exception as e:
        log(f"  EAP{yr}: {e}")
        return {}

def update_ipeds_hist(meta, dry=False, back=6, minutes=40):
    """The same IPEDS figures for each of the last few years, so the site can show trends
    (enrollment, adjunct share, tuition, state/local/tuition revenue, salaries). Each year is fetched once."""
    cur = load("ipeds.json", {})
    yrs0 = cur.get("yrs")
    if not yrs0: return []
    dist = load("districts.json", {})
    ids = {u for d in dist.values() for u in d["col"]}
    H = load("ipeds_hist.json", {"k": KEYS, "y": {}, "yrs": {}})
    out = []
    stop = time.time() + minutes * 60                     # leave time for the other jobs; the rest waits for next week
    for b in range(1, back + 1):
        if time.time() > stop:
            log("  IPEDS history: time budget used; the remaining years will be added next run"); break
        yrs = {k: v - b for k, v in yrs0.items()}
        lab = str(yrs["enr"])
        if lab in H["y"]: continue
        try:
            eap = eap_year(ids, yrs["eap"])
            cols = {u: college_figures(u, yrs) for u in sorted(ids)}
            d = {g: district_values([cols[u] for u in v["col"]], [eap.get(u, [None] * 4) for u in v["col"]])
                 for g, v in dist.items()}
            if sum(1 for x in d.values() if x[0]) < 30:
                log(f"  IPEDS history {lab}: too few districts with data; skipped"); continue
            H["y"][lab] = d; H["yrs"][lab] = yrs
            out.append(f"IPEDS history: added {lab} (finance {yrs['fin']}, salaries {yrs['sal']})")
            if not dry: save("ipeds_hist.json", H)        # save as we go; each year takes a while
        except Exception as e:
            log(f"  IPEDS history {lab}: {e}")
    return out
