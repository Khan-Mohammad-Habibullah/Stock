"""Probe of insider-trade sources (temporary; run on a throwaway branch)."""
import gzip, io, json, re, time, urllib.parse, urllib.request, http.cookiejar
from datetime import date, timedelta

UA_BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
UA_SEC = "HoldingsSignalBoard/1.0 (github.com/Khan-Mohammad-Habibullah/Stock)"
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

def get(url, ua=UA_BROWSER, accept=None, timeout=40):
    h = {"User-Agent": ua, "Accept-Encoding": "gzip"}
    if accept: h["Accept"] = accept
    with op.open(urllib.request.Request(url, headers=h), timeout=timeout) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip": b = gzip.decompress(b)
        return r.status, dict(r.headers), b

def show(tag, fn):
    print("\n=====", tag)
    try: fn()
    except Exception as e: print("FAILED:", type(e).__name__, str(e)[:300])

today = date.today(); y1 = today - timedelta(days=365)

def sec():
    st, h, b = get("https://www.sec.gov/files/company_tickers.json", ua=UA_SEC)
    t = json.loads(b); print("tickers", st, len(t))
    cik = next(v["cik_str"] for v in t.values() if v["ticker"] == "NVDA")
    st, h, b = get("https://data.sec.gov/submissions/CIK%010d.json" % cik, ua=UA_SEC)
    j = json.loads(b); r = j["filings"]["recent"]
    f4 = [(r["filingDate"][i], r["accessionNumber"][i], r["primaryDocument"][i]) for i in range(len(r["form"])) if r["form"][i] == "4" and r["filingDate"][i] >= y1.isoformat()]
    print("NVDA cik", cik, "form 4 in 1y", len(f4), f4[:2], "older files", len(j["filings"].get("files", [])))
    fd, acc, doc = f4[0]
    raw = doc.split("/")[-1]
    url = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-", ""), raw)
    st, h, b = get(url, ua=UA_SEC); x = b.decode("utf-8", "replace")
    print("xml", st, len(x)); 
    for tagn in ["rptOwnerName", "isDirector", "isOfficer", "officerTitle", "transactionCode", "transactionShares", "transactionPricePerShare", "transactionAcquiredDisposedCode", "sharesOwnedFollowingTransaction", "aff10b5One", "transactionDate"]:
        m = re.findall(r"<%s>\s*(?:<value>)?\s*([^<]*)" % tagn, x); print("  ", tagn, m[:4])

def fi():
    q = {"SearchFunctionType": "Insyn", "Utgivare": "", "PersonILedandeStällningNamn": "", "Transaktionsdatum.From": "", "Transaktionsdatum.To": "",
         "Publiceringsdatum.From": (today - timedelta(days=30)).isoformat(), "Publiceringsdatum.To": today.isoformat(), "button": "export"}
    url = "https://marknadssok.fi.se/Publiceringsklient/sv-SE/Search/Search?" + urllib.parse.urlencode(q)
    st, h, b = get(url)
    print("status", st, h.get("Content-Type"), h.get("Content-Disposition"), "bytes", len(b), "bom", b[:4])
    for enc in ("utf-16", "utf-8-sig", "cp1252"):
        try: t = b.decode(enc); break
        except Exception: continue
    lines = t.splitlines(); print("encoding", enc, "lines", len(lines)); [print("  ", l[:400]) for l in lines[:3]]

def yahoo():
    try: get("https://fc.yahoo.com", timeout=20)
    except Exception as e: print("fc.yahoo", type(e).__name__)
    st, h, b = get("https://query1.finance.yahoo.com/v1/test/getcrumb"); crumb = b.decode(); print("crumb", st, crumb[:12])
    for s in ["AAPL", "HEM.ST", "SAP.DE", "NOVO-B.CO", "EQNR.OL", "NOKIA.HE", "SHOP.TO"]:
        try:
            st, h, b = get("https://query2.finance.yahoo.com/v10/finance/quoteSummary/%s?modules=insiderTransactions,netSharePurchaseActivity&crumb=%s" % (s, urllib.parse.quote(crumb)))
            j = json.loads(b)["quoteSummary"]["result"][0]
            tx = (j.get("insiderTransactions") or {}).get("transactions", [])
            print("  ", s, "transactions", len(tx), (tx[0].get("filerName"), tx[0].get("transactionText"), tx[0].get("startDate", {}).get("fmt")) if tx else "", "net", (j.get("netSharePurchaseActivity") or {}).get("period"))
        except Exception as e: print("  ", s, "FAILED", type(e).__name__, str(e)[:120])
        time.sleep(0.5)

def nasdaq_nordic():
    for co in ["Novo Nordisk A/S", "Nokia Corporation", "Hemnet Group AB"]:
        q = {"type": "json", "showAttachments": "true", "showCnsSpecific": "true", "showCompany": "true", "countResultsOnly": "false", "freeText": "", "company": co,
             "cnscategory": "Managers' Transactions", "fromDate": y1.isoformat(), "toDate": today.isoformat(), "globalGroup": "exchangeNotice",
             "globalName": "NordicAllMarkets", "displayLanguage": "en", "language": "en", "timeZone": "CET", "dateMask": "yyyy-MM-dd HH:mm:ss", "limit": "5", "start": "0", "dir": "DESC"}
        st, h, b = get("https://api.news.eu.nasdaq.com/news/query.action?" + urllib.parse.urlencode(q))
        t = b.decode("utf-8", "replace"); t = t[t.find("{"):t.rfind("}") + 1]
        j = json.loads(t); items = (j.get("results") or {}).get("item", [])
        print("  ", co, st, "count", (j.get("count")), [(i.get("releaseTime"), i.get("headline"), i.get("company")) for i in items[:3]])

def oslo():
    for u in ["https://api3.oslo.oslobors.no/v1/newsreader/list?category=1102&fromDate=%s&toDate=%s" % ((today - timedelta(days=30)).isoformat(), today.isoformat()),
              "https://api3.oslo.oslobors.no/v1/newsreader/categories"]:
        st, h, b = get(u, accept="application/json"); t = b.decode("utf-8", "replace")
        print("  ", u[:80], st, len(t), t[:500].replace("\n", " "))

def bafin():
    q = {"meldepflichtigerName": "", "zeitraum": "1", "d-4000784-e": "1", "emittentButton": "Suche Emittent", "emittentName": "SAP", "zeitraumVon": "", "emittentIsin": "", "6578706f7274": "1", "zeitraumBis": ""}
    st, h, b = get("https://portal.mvp.bafin.de/database/DealingsInfo/sucheForm.do?" + urllib.parse.urlencode(q))
    print("status", st, h.get("Content-Type"), len(b)); t = b.decode("utf-8", "replace"); [print("  ", l[:300]) for l in t.splitlines()[:4]]

for tag, fn in [("SEC", sec), ("Finansinspektionen", fi), ("Yahoo", yahoo), ("Nasdaq Nordic news", nasdaq_nordic), ("Oslo NewsWeb", oslo), ("BaFin", bafin)]:
    show(tag, fn)
