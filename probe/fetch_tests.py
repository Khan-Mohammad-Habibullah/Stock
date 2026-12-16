"""Throwaway probe (16 Dec 2026): data for three offline tests. Commits its output to the probe-tests branch only."""
import datetime, gzip, json, os, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, "scripts")
import board_lib as BL
import setups_data as SD

UA = BL.UA
OUT = "probe"
log = lambda *a: print(*a, flush=True)
STEPS = set((os.environ.get("STEPS") or "av,long,fi,finra").split(","))


import http.cookiejar
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def get(url, data=None, headers=None, timeout=60):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "sv-SE,sv;q=0.9,en;q=0.8"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with _op.open(req, timeout=timeout) as r:
        return r.status, dict(r.headers), r.read()


# ---- 0. Alpha Vantage key and earnings (25 requests a day on a free key: accumulate across runs)
key = (os.environ.get("AV_KEY") or "").strip()
log("ALPHAVANTAGE_KEY present:", bool(key))
U = SD.universe()
log("universe", {k: len(v) for k, v in U.items()})
json.dump(U, open(os.path.join(OUT, "universe.json"), "w"))
if key and "av" in STEPS:
    path = os.path.join(OUT, "av_earnings.json")
    have = json.load(open(path)) if os.path.exists(path) else {}
    n_req = 0
    for d in U["USA"]:
        t = d["sym"].split(":")[1].replace(".", "-")
        if t in have and have[t].get("quarterlyEarnings"):
            continue
        try:
            st, hd, b = get("https://www.alphavantage.co/query?function=EARNINGS&symbol=%s&apikey=%s" % (t, key))
            j = json.loads(b)
        except Exception as e:
            log("AV", t, "error", str(e)[:120]); continue
        n_req += 1
        if "quarterlyEarnings" in j:
            have[t] = dict(quarterlyEarnings=j["quarterlyEarnings"])
            log("AV", t, len(j["quarterlyEarnings"]), "quarters; first", j["quarterlyEarnings"][-1].get("fiscalDateEnding"), "keys", list(j["quarterlyEarnings"][0].keys()))
        else:
            log("AV", t, "no data:", json.dumps(j)[:200])
            if "Information" in j or "Note" in j:
                break
        time.sleep(13)
    json.dump(have, open(path, "w"))
    log("AV: %d requests this run, %d of %d US stocks stored" % (n_req, len(have), len(U["USA"])))

# ---- 1. long history: daily bars from Jan 2004 (one year to warm up the averages before 2005)
if "long" in STEPS:
    t0 = time.time()
    years = (time.time() - datetime.datetime(2004, 1, 1).timestamp()) / (365.25 * 86400)
    bars, err = SD.fetch_all(U, years=years)
    firsts = sorted(datetime.datetime.utcfromtimestamp(v["bars"][0][0]).year for v in bars.values())
    log("long bars: %d stocks, %d errors, %.0f s; first year counts: %s" % (len(bars), len(err), time.time() - t0,
        {y: firsts.count(y) for y in sorted(set(firsts))}))
    SD.dump(os.path.join(OUT, "study_long.json.gz"), U, bars, err)
    log("study_long.json.gz", os.path.getsize(os.path.join(OUT, "study_long.json.gz")) // 1024, "KB")

# ---- 2a. Finansinspektionen's short-position register
if "fi" in STEPS:
    try:
        st, hd, page = get("https://www.fi.se/sv/vara-register/fis-marknadsregister/blankning/register/", headers={"Accept": "text/html"})
        page = page.decode("utf-8", "replace")
        open(os.path.join(OUT, "fi_page.html"), "w").write(page)
        links = sorted(set(re.findall(r'href="([^"]+)"', page)))
        log("FI page", st, len(page), "links with Get/xls/ods/csv:", [l for l in links if re.search(r"Get|xls|ods|csv|Fil|fil", l)][:40])
    except Exception as e:
        log("FI page error", e)
        links = []
    cands = ["https://www.fi.se/BlankningsRegister/GetHistFile?_=%d" % (time.time() * 1000), "https://www.fi.se/BlankningsRegister/GetAktuellFile?_=%d" % (time.time() * 1000),
             "https://www.fi.se/BlankningsRegister/GetBlankningsregisterAggregat?_=%d" % (time.time() * 1000)]
    lei = re.findall(r"Emittent\?id=([A-Z0-9]+)", page)[:2]
    cands += ["https://www.fi.se/sv/vara-register/fis-marknadsregister/blankning/register/Emittent?id=" + x for x in lei]
    cands += [] if True else ["https://www.fi.se/sv/vara-register/blankningsregistret/GetHistFile/", "https://www.fi.se/sv/vara-register/blankningsregistret/GetAktuellFile/",
              "https://www.fi.se/sv/vara-register/blankningsregistret/GetBlankningsregisterAggregat/",
              "https://www.fi.se/en/our-registers/net-short-positions/GetHistFile/", "https://www.fi.se/en/our-registers/net-short-positions/GetAktuellFile/",
              "https://www.fi.se/en/our-registers/net-short-positions/GetBlankningsregisterAggregat/"]
    seen = set()
    for u in cands:
        u = u if u.startswith("http") else "https://www.fi.se" + u
        if u in seen:
            continue
        seen.add(u)
        try:
            st, hd, b = get(u, headers={"X-Requested-With": "XMLHttpRequest", "Referer": "https://www.fi.se/sv/vara-register/fis-marknadsregister/blankning/register/"})
            name = re.sub(r"[^A-Za-z0-9]+", "_", u.split("fi.se/")[1].split("?_=")[0])[:80]
            ct = hd.get("Content-Type", "")
            ext = ".ods" if "opendocument" in ct else ".xlsx" if "spreadsheetml" in ct else ".html" if "html" in ct else ".bin"
            open(os.path.join(OUT, "fi_" + name + ext), "wb").write(b)
            log("FI", u, st, ct, len(b), hd.get("Content-Disposition"))
        except Exception as e:
            log("FI", u, "error", str(e)[:120])

# ---- 2b. FINRA consolidated short interest (public API), the US study stocks
if "finra" in STEPS:
    res, errs = {}, {}
    for d in U["USA"]:
        t = d["sym"].split(":")[1]
        recs = None
        for code in dict.fromkeys([t, t.replace(".", "/"), t.replace(".", " ")]):
            body = {"limit": 5000, "compareFilters": [{"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": code}]}
            try:
                st, hd, b = get("https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest", json.dumps(body).encode(),
                                {"Content-Type": "application/json", "Accept": "application/json"})
                recs = json.loads(b) if b.strip() else []
            except urllib.error.HTTPError as e:
                errs[t] = "HTTP %s %s" % (e.code, e.read()[:200])
                recs = None
                break
            except Exception as e:
                errs[t] = str(e)[:200]
                recs = None
                break
            if recs:
                break
        if recs:
            res[t] = recs
        if len(res) == 1 and recs:
            log("FINRA first record", json.dumps(recs[0])[:600], "dates", min(r.get("settlementDate") for r in recs), max(r.get("settlementDate") for r in recs))
        time.sleep(0.3)
    log("FINRA: %d stocks with records, errors %d: %s" % (len(res), len(errs), list(errs.items())[:5]))
    with gzip.open(os.path.join(OUT, "finra_si.json.gz"), "wt") as f:
        json.dump(res, f)
