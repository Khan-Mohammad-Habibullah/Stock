"""Probe 2 (temporary): sources that give the Form 4 transaction type."""
import gzip, html, json, re, urllib.parse, urllib.request
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
def get(url, h=None):
    hh = {"User-Agent": UA, "Accept-Encoding": "gzip", "Accept-Language": "en-US,en;q=0.9"}; hh.update(h or {})
    with urllib.request.urlopen(urllib.request.Request(url, headers=hh), timeout=40) as r:
        b = r.read(); return r.status, (gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b)
def show(tag, fn):
    print("\n=====", tag)
    try: fn()
    except Exception as e: print("FAILED", type(e).__name__, str(e)[:300])
def openinsider():
    for s in ("UBER", "BMNR"):
        q = "s=%s&fd=365&xp=1&xs=1&xa=1&xd=1&xg=1&xf=1&xm=1&xx=1&xc=1&xw=1&excludeDerivRelated=0&sortcol=0&cnt=500&page=1" % s
        st, b = get("http://openinsider.com/screener?" + q); t = b.decode("utf-8", "replace")
        m = re.search(r'<table[^>]*class="tinytable"[^>]*>(.*?)</table>', t, re.S)
        if not m: print(s, st, "no table", len(t), t[:300].replace("\n", " ")); continue
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S)
        cell = lambda c: html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
        hdr = [cell(c) for c in re.findall(r"<th[^>]*>(.*?)</th>", rows[0], re.S)]
        print(s, st, "rows", len(rows) - 1, "header", hdr)
        types = {}
        for r in rows[1:]:
            cs = [cell(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
            if len(cs) > 7: types[cs[6]] = types.get(cs[6], 0) + 1
        print("   trade types", types)
        for r in rows[1:6]: print("   ", [cell(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)][:13])
def nasdaq():
    for s in ("UBER", "BMNR"):
        st, b = get("https://api.nasdaq.com/api/company/%s/insider-trades?limit=50&type=ALL&sortColumn=lastDate&sortOrder=DESC" % s,
                    {"Accept": "application/json, text/plain, */*", "Origin": "https://www.nasdaq.com", "Referer": "https://www.nasdaq.com/"})
        j = json.loads(b); d = (j.get("data") or {})
        rows = ((d.get("transactionTable") or {}).get("table") or {}).get("rows") or []
        print(s, st, "rows", len(rows), "keys", list(rows[0].keys()) if rows else None)
        types = {}
        for r in rows: types[r.get("transactionType")] = types.get(r.get("transactionType"), 0) + 1
        print("   types", types); [print("   ", r) for r in rows[:3]]
def secform4():
    st, b = get("https://www.secform4.com/insider-trading/1543151.htm"); t = b.decode("utf-8", "replace")
    print(st, len(t), re.findall(r"<th[^>]*>(.*?)</th>", t)[:14])
for tag, fn in (("OpenInsider", openinsider), ("Nasdaq", nasdaq), ("secform4", secform4)): show(tag, fn)
