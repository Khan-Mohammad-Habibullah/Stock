#!/usr/bin/env python3
"""Insider trades of the holdings, for the holding detail panel (11 Dec 2026). Writes data/insiders.json.

Sources, by where the company reports its managers' transactions:
  * US companies (also those held through Xetra): OpenInsider's copy of the SEC Form 4 filings, with each trade's Form 4 code (12 Dec
    2026; Yahoo Finance as the fallback, which leaves about a third of the codes out); Canadian companies: Yahoo Finance (from SEDI);
  * Swedish companies: Finansinspektionen's insider register (Insynsregistret), the official list of managers' transactions;
  * German companies: BaFin's database of managers' transactions (directors' dealings);
  * Norwegian companies: Oslo Børs NewsWeb notices in the category "Managers' transaction" (titles only; the amounts are in the notice);
  * Danish and Finnish companies: Nasdaq Nordic company announcements in the category "Managers' Transactions" (titles only).
ETFs have no insiders. Window: the last 365 days. A purchase or sale here is an open-market trade by an insider (a manager, a board
member or a closely associated person); awards, option exercises, gifts, programme-linked allotments and the like are "other".
When a source fails for a stock, its previous entry is kept and marked with the day it was last fetched.

  python3 scripts/fetch_insiders.py --more      # the same for the 70 largest companies of each of the board's seven markets (the setup
                                                # study's stock list, scripts/setups_data.py), less the holdings -> data/insiders_more.json,
                                                # for "Look up any stock" (18 Dec 2026)
  python3 scripts/fetch_insiders.py --history   # the study stocks' open-market purchases and sales since 2021 (US: OpenInsider / SEC Form 4;
                                                # Sweden: Finansinspektionen's insider register) -> data/insider_history.json.gz, for tests of
                                                # insider buying against the setups (each trade with its filing / publication date, so a test
                                                # can use only what was public on a setup day). Later runs refetch the last 120 days and merge.
"""
import argparse
import csv
import datetime as dt
import gzip
import html
import http.cookiejar
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board_lib as BL  # noqa: E402

UA = BL.UA
WINDOW = 365
MAX_TX = 100       # most recent trades kept per stock (the summary counts all of the year's)
MAX_NOTICES = 40
_cj = http.cookiejar.CookieJar()
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_cj))


def get(url, accept=None, timeout=45, tries=3):
    h = {"User-Agent": UA, "Accept-Encoding": "gzip"}
    if accept:
        h["Accept"] = accept
    for k in range(tries):
        try:
            with _op.open(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return b
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 405) or k == tries - 1:
                raise
        except Exception:
            if k == tries - 1:
                raise
        time.sleep(3 * (k + 1))


def num(s):
    """'1.234,56 EUR' / '1234,5' / '12.5' -> float"""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = re.sub(r"[^\d,.\-]", "", str(s))
    if not t:
        return None
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


_LETTERS = str.maketrans({"ø": "o", "æ": "ae", "å": "a", "ä": "a", "ö": "o", "ü": "u", "ß": "ss"})


def norm(s):
    # letters without accents, as TradingView writes Nordic names ('Orsted', 'Wartsila' for 'Ørsted', 'Wärtsilä'; 18 Dec 2026)
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").lower().translate(_LETTERS)).encode("ascii", "ignore").decode()
    s = s.replace("&", " and ")
    s = re.sub(r"\(publ\)|\bab\b|\basa\b|\ba/s\b|\boyj\b|\bplc\b|\bse\b|\bag\b|\bltd\b|\blimited\b|\binc\b|\bcorp(oration)?\b|\bgroup\b|\bholding\b|\bser\.?\s*[a-d]\b"
               r"|\baktiengesellschaft\b|\bkgaa\b|\band\s+co\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def clean_name(name, market):
    """A TradingView company name as the registers write it: 'Lifco AB Class B' -> 'Lifco AB', 'Siemens AG' -> 'Siemens' (BaFin's search
    matches on part of the name, and its issuers are often 'Aktiengesellschaft'), 'Henkel AG & Co. KGaA' -> 'Henkel'."""
    s = re.sub(r"\s*\(publ\)", "", (name or "").strip(), flags=re.I)
    s = re.sub(r"\s+(Class|Series|Ser\.?|Serie)\s+[A-Z0-9]+$", "", s, flags=re.I)
    if market == "Germany":
        for _ in range(3):
            s = re.sub(r"\s+(Aktiengesellschaft|AG|SE|KGaA|GmbH|N\.V\.|S\.A\.|plc|& Co\.?|AG & Co\.? KGaA|SE & Co\.? KGaA|AG & Co\.? OHG)$", "", s)
    return s.strip() or name


def base_name(name):
    """'BioGaia B' -> 'BioGaia', 'Nibe Industrier B' -> 'Nibe Industrier'"""
    return re.sub(r"\s+(A|B|C|D|Pref|ser\.?\s*[A-D])$", "", name.strip())


def summary(tx, today):
    """Open-market purchases and sales over the last 3, 6 and 12 months. Values are summed in the currency most of these trades are in
    (a trade in another currency counts in the number of trades and shares but not in the value; other_cur says how many)."""
    curs = {}
    for t in tx:
        if t["type"] in ("purchase", "sale") and t.get("cur"):
            curs[t["cur"]] = curs.get(t["cur"], 0) + 1
    cur = max(curs, key=curs.get) if curs else None
    out = {"cur": cur}
    for m in (3, 6, 12):
        cut = (today - dt.timedelta(days=round(m * 30.44))).isoformat()
        s = dict(p_n=0, p_sh=0.0, p_val=0.0, s_n=0, s_sh=0.0, s_val=0.0, other_cur=0)
        pw, sw = set(), set()
        for t in tx:
            if t["d"] < cut or t["type"] not in ("purchase", "sale"):
                continue
            k = "p" if t["type"] == "purchase" else "s"
            s[k + "_n"] += 1
            s[k + "_sh"] += t.get("shares") or 0
            if cur and t.get("cur") and t["cur"] != cur:
                s["other_cur"] += 1
            else:
                s[k + "_val"] += t.get("value") or 0
            (pw if k == "p" else sw).add(t["who"])
        s.update(p_who=len(pw), s_who=len(sw), p_sh=round(s["p_sh"]), s_sh=round(s["s_sh"]), p_val=round(s["p_val"]), s_val=round(s["s_val"]))
        out[str(m)] = s
    return out


# ---------------------------------------------------------------- Yahoo (US, Canada)
_crumb = None


def yahoo_crumb():
    global _crumb
    if _crumb is None:
        try:
            get("https://fc.yahoo.com", timeout=20, tries=1)
        except Exception:
            pass
        _crumb = get("https://query1.finance.yahoo.com/v1/test/getcrumb").decode().strip()
    return _crumb


Y_BUY = re.compile(r"^(Purchase|Acquisition in the public market|Buy|Bought)", re.I)
Y_SELL = re.compile(r"^(Sale|Disposition in the public market|Sold)", re.I)


def yahoo_tx(yt, cur, since):
    url = "https://query2.finance.yahoo.com/v10/finance/quoteSummary/%s?modules=insiderTransactions&crumb=%s" % (urllib.parse.quote(yt), urllib.parse.quote(yahoo_crumb()))
    j = json.loads(get(url))["quoteSummary"]["result"][0]
    out = []
    allt = (j.get("insiderTransactions") or {}).get("transactions", [])
    first = min(((t.get("startDate") or {}).get("raw") for t in allt if (t.get("startDate") or {}).get("raw")), default=None)
    cf = dt.datetime.fromtimestamp(first, dt.timezone.utc).date().isoformat() if first and len(allt) >= 90 else None
    yahoo_tx.covers_from = cf if cf and cf > since else None     # the feed's ~100 filings start inside the window: earlier months are missing
    for t in allt:
        ts = (t.get("startDate") or {}).get("raw")
        if not ts:
            continue
        d = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
        if d < since:
            continue
        text = (t.get("transactionText") or "").strip()
        sh = (t.get("shares") or {}).get("raw")
        val = (t.get("value") or {}).get("raw")
        m = re.search(r"at price ([\d.,]+)", text)
        px = num(m.group(1)) if m else (val / sh if val and sh else None)
        typ = "purchase" if Y_BUY.match(text) else "sale" if Y_SELL.match(text) else "other"
        if not text:
            text = "Other (no description in the filing feed)"
        out.append(dict(d=d, who=t.get("filerName") or "", role=t.get("filerRelation") or "", type=typ, text=text,
                        shares=round(sh) if sh else None, price=round(px, 4) if px else None,
                        value=round(val if val else (sh * px if sh and px else 0)) or None, cur=cur,
                        indirect=(t.get("ownership") == "I")))
    return out


def yahoo_us_listing(name):
    """A US-listed share of a company held through another exchange (e.g. Micron on Xetra), from Yahoo's search."""
    q = urllib.parse.urlencode({"q": name, "quotesCount": 6, "newsCount": 0})
    j = json.loads(get("https://query2.finance.yahoo.com/v1/finance/search?" + q))
    for x in j.get("quotes", []):
        if x.get("quoteType") == "EQUITY" and x.get("exchange") in ("NMS", "NYQ", "NGM", "NCM", "ASE", "NAS", "NYS") and "." not in x.get("symbol", "."):
            return x["symbol"], x.get("longname") or x.get("shortname")
    return None, None


# ---------------------------------------------------------------- OpenInsider (US): the Form 4 filings with their transaction codes
OI_CODE = {"P": ("purchase", "Purchase"), "S": ("sale", "Sale"), "A": ("other", "Grant or award"), "D": ("other", "Disposal to the company"),
           "G": ("other", "Gift"), "F": ("other", "Shares withheld for tax"), "M": ("other", "Option exercise or vesting of share units"),
           "X": ("other", "Option exercise"), "C": ("other", "Conversion of a derivative"), "W": ("other", "Inheritance"),
           "I": ("other", "Discretionary transaction"), "J": ("other", "Other acquisition or disposal")}
OI_TITLE = [(r"\bCOB\b", "Chair of the board"), (r"\bDir\b", "Director"), (r"\bPres\b", "President"), (r"\bGC\b", "General Counsel"),
            (r"\bCAO\b", "Chief Accounting Officer"), (r"\bVP\b", "Vice President"), (r"\bSVP\b", "Senior Vice President"),
            (r"\bEVP\b", "Executive Vice President"), (r"^10%$", "10% owner"), (r"\b10%", "10% owner"), (r"^See Remarks$", "Officer (see the filing)"), (r"^Exec\b", "Executive"), (r"\bCOO\b", "COO")]


def num_us(s):
    """US-style number: '+7,017', '-$156,988', '$69.99' -> float"""
    t = re.sub(r"[^\d.\-]", "", s or "")
    try:
        return float(t) if t not in ("", "-", ".") else None
    except ValueError:
        return None


def oi_title(t):
    t = (t or "").strip()
    for a, b in OI_TITLE:
        t = re.sub(a, b, t)
    return t


def openinsider_tx(ticker, since):
    """Every Form 4 trade filed in the last year (one row per filing and code; a filing with several trades of one code is summed at its
    average price). Purchases and sales are the open-market codes P and S."""
    q = "s=%s&fd=365&xp=1&xs=1&xa=1&xd=1&xg=1&xf=1&xm=1&xx=1&xc=1&xw=1&excludeDerivRelated=0&sortcol=0&cnt=1000&page=1" % urllib.parse.quote(ticker)
    t = get("http://openinsider.com/screener?" + q, timeout=60).decode("utf-8", "replace")
    m = re.search(r'<table[^>]*class="tinytable"[^>]*>(.*?)</table>', t, re.S)
    if not m:
        if "tinytable" not in t and ("No results" in t or "no results" in t):
            return []
        raise ValueError("no table in OpenInsider's answer")
    cell = lambda c: html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S)
    out = []
    for r in rows[1:]:
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        if len(tds) < 12:
            continue
        cs = [cell(c) for c in tds]
        d = cs[2][:10]
        if not re.match(r"\d{4}-\d{2}-\d{2}$", d) or d < since:
            continue
        code = cs[6].split(" - ")[0].strip()
        typ, label = OI_CODE.get(code, ("other", cs[6].split(" - ", 1)[-1] or "Other"))
        if code == "S" and "OE" in cs[6]:
            label = "Sale (shares from an option exercise)"
        sh, px, val = num_us(cs[8]), num_us(cs[7]), num_us(cs[11])
        link = re.search(r'href="(https?://www\.sec\.gov/[^"]+)"', tds[1]) or re.search(r'href="(https?://www\.sec\.gov/[^"]+)"', r)
        out.append(dict(d=d, who=re.sub(r"\s*\([A-Z]\)$", "", cs[4]), role=oi_title(cs[5]), type=typ, text=label, code=code,
                        shares=round(abs(sh)) if sh else None, price=px if px else None, value=round(abs(val)) if val else None, cur="USD",
                        url=link.group(1).replace("http://", "https://") if link else None,
                        **({"amended": True} if "A" in cs[0] else {})))
    return out


def openinsider_hist(ticker, frm, to):
    """Open-market purchases (P) and sales (S, also S+OE) filed from frm to to (YYYY-MM-DD), all pages: [filed, traded, 'P'/'S', insider, value USD]."""
    f = lambda d: dt.date.fromisoformat(d).strftime("%m/%d/%Y")
    out, page = [], 1
    while True:
        q = "s=%s&fd=-1&fdr=%s&td=0&xp=1&xs=1&excludeDerivRelated=0&sortcol=0&cnt=1000&page=%d" % (
            urllib.parse.quote(ticker), urllib.parse.quote(f(frm) + " - " + f(to)), page)
        t = get("http://openinsider.com/screener?" + q, timeout=90).decode("utf-8", "replace")
        m = re.search(r'<table[^>]*class="tinytable"[^>]*>(.*?)</table>', t, re.S)
        if not m:          # once more: an incomplete answer happens now and then
            time.sleep(5)
            t = get("http://openinsider.com/screener?" + q, timeout=90).decode("utf-8", "replace")
            m = re.search(r'<table[^>]*class="tinytable"[^>]*>(.*?)</table>', t, re.S)
        if not m:
            if "tinytable" not in t or re.search(r"no results", t, re.I):
                return out
            raise ValueError("no table in OpenInsider's answer")
        cell = lambda c: html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip()
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), re.S)[1:]
        n = 0
        for r in rows:
            tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
            if len(tds) < 12:
                continue
            n += 1
            cs = [cell(c) for c in tds]
            code = cs[6].split(" - ")[0].strip()
            if code not in ("P", "S"):
                continue
            fd, td = cs[1][:10], cs[2][:10]
            if not re.match(r"\d{4}-\d{2}-\d{2}$", fd):
                continue
            val = num_us(cs[11])
            out.append([fd, td, code, re.sub(r"\s*\([A-Z]\)$", "", cs[4]).strip(), round(abs(val)) if val else None])
        if n < 1000:
            return out
        page += 1
        time.sleep(1.0)


def fold(s):
    """norm() without accents and without 'Aktiebolaget' (TradingView writes 'Industrivarden', the register 'AB Industrivärden')."""
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"\b(tele)?aktiebolaget\b", " ", norm(s))).strip()


def fi_hist(name, frm, to, issuer=None):
    """Finansinspektionen's register: open-market purchases (Förvärv) and sales (Avyttring) of shares, not linked to a share programme,
    published from frm to to: (issuer, [published, traded, 'P'/'S', person, value, currency]). The register is searched by part of the
    issuer's name: the stock's name without its share class and 'AB' first, then the first letters of its longest word (for names whose
    spelling differs, such as accents or 'AB' in front); the issuer whose folded name matches is kept. A known issuer is searched directly."""
    clean = re.sub(r"\(publ\)", " ", re.sub(r"\s+Class\s+[A-Z]$", "", (name or "").strip()))
    words = [w for w in clean.split() if w.upper() != "AB"]
    longest = max((re.sub(r"[^A-Za-z]", "", w) for w in words), key=len, default="")
    nq = fold(issuer or " ".join(words))
    for q in ([issuer] if issuer else []) + [" ".join(words), longest[:6]]:
        if not q:
            continue
        rows = fi_export(q, frm, to)
        iss = {}
        for r in rows:
            iss[r.get("Emittent", "")] = iss.get(r.get("Emittent", ""), 0) + 1
        cand = [e for e in iss if fold(e) == nq] or [e for e in iss if fold(e).startswith(nq + " ")] or [e for e in iss if fold(e) and nq.startswith(fold(e) + " ")]
        if cand:
            break
    else:
        return None, []
    issuer = min(cand, key=lambda e: (len(fold(e)), -iss[e]))
    out = []
    for r in rows:
        if r.get("Emittent") != issuer or (r.get("Status") or "").strip() not in ("", "Aktuell"):
            continue
        kind, instr = (r.get("Karaktär") or "").strip(), (r.get("Instrumenttyp") or "").strip()
        if instr != "Aktie" or (r.get("Är kopplad till aktieprogram") or "").strip() == "Ja" or kind not in ("Förvärv", "Avyttring"):
            continue
        pd_ = (r.get("Publiceringsdatum") or "")[:10]
        if not re.match(r"\d{4}-\d{2}-\d{2}$", pd_):
            continue
        sh = num(r.get("Volym")) if (r.get("Volymsenhet") or "").strip() == "Antal" else None
        px = num(r.get("Pris"))
        out.append([pd_, (r.get("Transaktionsdatum") or "")[:10], "P" if kind == "Förvärv" else "S", (r.get("Person i ledande ställning") or "").strip(),
                    round(sh * px) if sh and px else None, (r.get("Valuta") or "").strip() or None])
    return issuer, out


HIST_FROM = "2021-01-01"
HIST_OUT = "data/insider_history.json.gz"


def history(a):
    """The study stocks of the US and Sweden (setups_data.universe): every open-market purchase and sale since HIST_FROM with its filing
    date. Other markets have no free source of past transactions with their direction (Oslo Børs and Nasdaq Nordic give notice titles only;
    Yahoo / SEDI the last year only), so they are left out."""
    import setups_data as SD
    today = dt.date.today()
    U = SD.universe()
    prev = {}
    if os.path.exists(a.hist_out):
        try:
            prev = json.load(gzip.open(a.hist_out, "rt", encoding="utf-8")).get("stocks", {})
        except Exception:
            prev = {}
    S, log, t0 = {}, [], time.time()
    todo = [(d, "USA") for d in U.get("USA", [])] + [(d, "Sweden") for d in U.get("Sweden", [])]
    if a.only:
        keep = set(a.only.split(","))
        todo = [x for x in todo if x[0]["sym"] in keep]
    for d, mk in todo:
        sym = d["sym"]
        old = prev.get(sym) or {}
        frm = HIST_FROM
        if old.get("ok") and old.get("fetched") and old.get("since") == HIST_FROM:     # refetch the last 120 days (late filings, amendments) and keep the rest
            frm = max(HIST_FROM, (dt.date.fromisoformat(old["fetched"]) - dt.timedelta(days=120)).isoformat())
        try:
            if mk == "USA":
                tx, issuer, src = openinsider_hist(sym.split(":")[1].replace("/", "."), frm, today.isoformat()), None, "openinsider"
                time.sleep(1.0)
            else:
                issuer, tx = fi_hist(d.get("description") or d["name"], frm, today.isoformat(), issuer=old.get("issuer"))
                src = "fi"
                if issuer is None:
                    log.append("%s: no issuer in Finansinspektionen's register for %r" % (sym, base_name(d.get("description") or d["name"])))
            keep_old = [t for t in old.get("tx", []) if t[0] < frm] if frm > HIST_FROM else []
            allt = sorted({json.dumps(t): t for t in keep_old + tx}.values(), key=lambda t: (t[0], t[1], t[3]))
            S[sym] = dict(name=d.get("description") or d["name"], market=mk, src=src, issuer=issuer or old.get("issuer"), ok=(mk == "USA" or issuer is not None),
                          fetched=today.isoformat(), since=HIST_FROM, tx=allt)
        except Exception as e:
            log.append("%s: %s" % (sym, str(e)[:160]))
            if old:
                S[sym] = dict(old, stale=True)
        if len(S) % 10 == 0:
            print("%d / %d stocks, %.0f s" % (len(S), len(todo), time.time() - t0), flush=True)
    out = dict(built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), since=HIST_FROM,
               sources=dict(USA=OI_SRC["name"], Sweden=FI_SRC["name"]),
               columns=["filed", "traded", "type (P purchase, S sale)", "insider", "value", "currency (Sweden)"],
               note="Open-market purchases and sales only (US: Form 4 codes P and S; Sweden: Förvärv / Avyttring of shares, not linked to a share programme). The filing (US) or publication (Sweden) date is the day the trade became public.",
               stocks=S, log=log)
    os.makedirs(os.path.dirname(a.hist_out) or ".", exist_ok=True)
    with gzip.open(a.hist_out, "wt", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    n = sum(len(v.get("tx", [])) for v in S.values())
    print("insider history: %d stocks (%d US, %d Sweden), %d trades, %d problems, %.0f s" % (len(S), sum(v["market"] == "USA" for v in S.values()),
          sum(v["market"] == "Sweden" for v in S.values()), n, len(log), time.time() - t0))
    for x in log[:40]:
        print("  " + x)


# ---------------------------------------------------------------- Finansinspektionen (Sweden)
FI_ROLE = {"Styrelseledamot": "Board member", "Styrelseordförande": "Chair of the board", "Verkställande direktör (VD)": "CEO",
           "Vice verkställande direktör": "Deputy CEO", "Ekonomichef/finanschef/finansdirektör": "CFO", "Styrelsesuppleant": "Deputy board member",
           "Annan medlem i bolagets administrations-, lednings- eller kontrollorgan": "Other senior manager",
           "Arbetstagarrepresentant i styrelsen eller arbetstagarsuppleant": "Employee representative on the board", "Revisor": "Auditor",
           "Annan befattning": "Other position", "Annan ledande befattningshavare": "Other senior executive",
           "Ekonomichef": "CFO", "Finanschef": "CFO", "VD": "CEO", "Vice VD": "Deputy CEO"}
FI_KIND = {"Förvärv": "Acquisition", "Avyttring": "Disposal", "Teckning": "Subscription", "Tilldelning": "Allotment",
           "Lösen ökning": "Exercise (increase)", "Lösen minskning": "Exercise (decrease)", "Gåva mottagen": "Gift received",
           "Gåva lämnad": "Gift given", "Pantsättning": "Pledge", "Utdelning mottagen": "Dividend received", "Arv mottaget": "Inheritance received",
           "Byte ökning": "Exchange (increase)", "Byte minskning": "Exchange (decrease)", "Utlåning minskning": "Lending (decrease)",
           "Utlåning ökning": "Lending (increase)", "Inlösen ökning": "Redemption (increase)", "Inlösen minskning": "Redemption (decrease)",
           "Tilldelning ökning": "Allotment (increase)", "Tilldelning minskning": "Allotment (decrease)"}
FI_URL = "https://marknadssok.fi.se/Publiceringsklient/sv-SE/Search/Search"


def fi_export(issuer, frm, to):
    q = {"SearchFunctionType": "Insyn", "Utgivare": issuer, "PersonILedandeStällningNamn": "", "Transaktionsdatum.From": "", "Transaktionsdatum.To": "",
         "Publiceringsdatum.From": frm, "Publiceringsdatum.To": to, "button": "export"}
    b = get(FI_URL + "?" + urllib.parse.urlencode(q), timeout=90, tries=5)
    time.sleep(1.0)
    t = b.decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") or b[1:2] == b"\x00" else b.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(t), delimiter=";"))
    if len(rows) >= 1000:     # the export stops at 1,000 rows: split the period
        d0, d1 = dt.date.fromisoformat(frm), dt.date.fromisoformat(to)
        if (d1 - d0).days > 2:
            mid = d0 + (d1 - d0) / 2
            return fi_export(issuer, frm, mid.isoformat()) + fi_export(issuer, (mid + dt.timedelta(days=1)).isoformat(), to)
    return rows


def fi_tx(name, since, today):
    q = base_name(name)
    rows = fi_export(q, since, today.isoformat())
    # the register matches on part of the name: keep the issuer that fits the holding best
    iss = {}
    for r in rows:
        iss.setdefault(r.get("Emittent", ""), 0)
        iss[r.get("Emittent", "")] += 1
    nq = norm(q)
    cand = [e for e in iss if norm(e) == nq] or [e for e in iss if norm(e).startswith(nq)] or [e for e in iss if nq.startswith(norm(e)) and norm(e)]
    if not cand:
        return None, [], q
    issuer = min(cand, key=lambda e: (len(norm(e)), -iss[e]))
    out = []
    for r in rows:
        if r.get("Emittent") != issuer or (r.get("Status") or "").strip() not in ("", "Aktuell"):
            continue
        d = (r.get("Transaktionsdatum") or "")[:10]
        if not d or d < since:
            continue
        kind = (r.get("Karaktär") or "").strip()
        instr = (r.get("Instrumenttyp") or "").strip()
        plan = (r.get("Är kopplad till aktieprogram") or "").strip() == "Ja"
        typ = "other"
        if instr == "Aktie" and not plan:
            typ = "purchase" if kind == "Förvärv" else "sale" if kind == "Avyttring" else "other"
        sh = num(r.get("Volym")) if (r.get("Volymsenhet") or "").strip() == "Antal" else None
        px = num(r.get("Pris"))
        text = FI_KIND.get(kind, kind) + ("" if instr == "Aktie" else " of " + {"Aktie": "shares", "Option": "options", "Konvertibel": "convertibles",
                                                                                 "Teckningsoption": "warrants", "Obligation": "bonds"}.get(instr, instr.lower() or "instruments"))
        if plan:
            text += ", linked to a share programme"
        bef = re.sub(r"\s+", " ", (r.get("Befattning") or "").replace("\u00a0", " ")).strip()
        tr = lambda x: FI_ROLE.get(x) or next((v for k, v in FI_ROLE.items() if k.lower() == x.lower()), x)
        for k, v in FI_ROLE.items():     # a title that has a comma of its own first
            if "," in k:
                bef = re.sub(re.escape(k), v, bef, flags=re.I)
        role = ", ".join(dict.fromkeys(tr(x.strip()) for x in bef.split(",") if x.strip()))   # one or more titles, comma-separated
        assoc = (r.get("Närstående") or "").strip() == "Ja"
        who = (r.get("Person i ledande ställning") or "").strip()
        if assoc:
            role = (role + ", " if role else "") + "closely associated person: " + (r.get("Anmälningsskyldig") or "").strip()
        out.append(dict(d=d, who=who, role=role, type=typ, text=text, shares=round(sh) if sh else None, price=px,
                        value=round(sh * px) if sh and px else None, cur=(r.get("Valuta") or "").strip() or None))
    return issuer, out, q


# ---------------------------------------------------------------- BaFin (Germany)
BAFIN_URL = "https://portal.mvp.bafin.de/database/DealingsInfo/sucheForm.do"
BAFIN_ROLE = {"Vorstand": "Management board", "Aufsichtsrat": "Supervisory board", "Geschäftsführung": "Management",
              "Verwaltungsrat": "Board of directors", "Persönlich haftender Gesellschafter": "General partner"}


def bafin_tx(name, since, today, _retry=True):
    q = {"meldepflichtigerName": "", "zeitraum": "0", "d-4000784-e": "1", "emittentButton": "Suche Emittent", "emittentName": name,
         "zeitraumVon": dt.date.fromisoformat(since).strftime("%d.%m.%Y"), "emittentIsin": "", "6578706f7274": "1", "zeitraumBis": today.strftime("%d.%m.%Y")}
    t = get(BAFIN_URL + "?" + urllib.parse.urlencode(q), timeout=90).decode("utf-8-sig", "replace")
    rows = list(csv.DictReader(io.StringIO(t), delimiter=";"))
    iss = {}
    for r in rows:
        iss[r.get("Emittent", "")] = iss.get(r.get("Emittent", ""), 0) + 1
    nq = norm(name)
    cand = [e for e in iss if norm(e) == nq] or [e for e in iss if norm(e).startswith(nq)]
    if not cand:
        # TradingView writes umlauts out ('Deutsche Boerse', 'Muenchener'); BaFin's search needs them ('Deutsche Börse')
        uml = re.sub(r"(?<=[A-Za-z])ae", "ä", re.sub(r"(?<=[A-Za-z])oe", "ö", re.sub(r"(?<=[A-Za-z])ue", "ü", name)))
        if _retry and uml != name:
            time.sleep(0.5)
            return bafin_tx(uml, since, today, _retry=False)
        return None, []
    issuer = min(cand, key=lambda e: (len(norm(e)), -iss[e]))
    out = []
    for r in rows:
        if r.get("Emittent") != issuer:
            continue
        dd = (r.get("Datum des Geschäfts") or "").strip()
        try:
            d = dt.datetime.strptime(dd[:10], "%d.%m.%Y").date().isoformat()
        except ValueError:
            continue
        if d < since:
            continue
        art = (r.get("Art des Geschäfts") or "").strip()
        instr = (r.get("Art des Instruments") or "").strip()
        px = num(r.get("Durchschnittspreis"))
        val = num(r.get("Aggregiertes Volumen"))
        cur = (re.findall(r"[A-Z]{3}", r.get("Aggregiertes Volumen") or "") or re.findall(r"[A-Z]{3}", r.get("Durchschnittspreis") or "") or [None])[0]
        typ = "other"
        if instr.startswith("Aktie"):
            typ = "purchase" if art.startswith("Kauf") else "sale" if art.startswith("Verkauf") else "other"
        pos = (r.get("Position / Status") or "").strip()
        role = BAFIN_ROLE.get(pos, "Closely associated person" if "enger Beziehung" in pos else pos)
        text = {"Kauf": "Purchase", "Verkauf": "Sale", "Sonstiges": "Other transaction", "Zeichnung": "Subscription"}.get(art, art) + \
            ("" if instr.startswith("Aktie") else " of " + (instr or "instruments"))
        out.append(dict(d=d, who=(r.get("Meldepflichtiger") or "").strip(), role=role, type=typ, text=text,
                        shares=round(val / px) if val and px else None, price=px if px else None, value=round(val) if val else None, cur=cur))
    return issuer, out


# ---------------------------------------------------------------- Oslo Børs NewsWeb (Norway): notices
def oslo_notices(tickers, since, today):
    out = {t: [] for t in tickers}
    d0 = dt.date.fromisoformat(since)
    while d0 <= today:
        d1 = min(today, d0 + dt.timedelta(days=30))
        u = "https://api3.oslo.oslobors.no/v1/newsreader/list?category=1102&fromDate=%s&toDate=%s" % (d0.isoformat(), d1.isoformat())
        j = json.loads(get(u, accept="application/json"))
        for m in (j.get("data") or {}).get("messages", []):
            tk = m.get("issuerSign")
            if tk in out:
                when = (m.get("publishedTime") or m.get("publishedDate") or m.get("published") or "")[:10]
                out[tk].append(dict(d=when, title=m.get("title") or "", url="https://newsweb.oslobors.no/message/%s" % m.get("messageId")))
        d0 = d1 + dt.timedelta(days=1)
    for tk in out:
        seen, keep = set(), []
        for n in sorted(out[tk], key=lambda x: x["d"], reverse=True):
            if n["url"] not in seen:
                seen.add(n["url"])
                keep.append(n)
        out[tk] = keep[:MAX_NOTICES]
    return out


# ---------------------------------------------------------------- Nasdaq Nordic (Denmark, Finland): announcements
def nasdaq_notices(names, since, today):
    """names: {sym: holding name}. The "Managers' Transactions" announcements of the period on the Copenhagen and Helsinki markets,
    matched to the holdings by company name."""
    found = []
    for market in ("Main Market, Copenhagen", "Main Market, Helsinki", "First North Denmark", "First North Finland"):
        start = 0
        while start < 5000:
            q = {"type": "json", "showAttachments": "false", "showCnsSpecific": "true", "showCompany": "true", "countResultsOnly": "false", "freeText": "",
                 "company": "", "market": market, "cnscategory": "Managers' Transactions", "fromDate": since, "toDate": today.isoformat(),
                 "globalGroup": "exchangeNotice", "globalName": "NordicAllMarkets", "displayLanguage": "en", "language": "en", "timeZone": "CET",
                 "dateMask": "yyyy-MM-dd HH:mm:ss", "limit": "200", "start": str(start), "dir": "DESC"}
            t = get("https://api.news.eu.nasdaq.com/news/query.action?" + urllib.parse.urlencode(q), timeout=90).decode("utf-8", "replace")
            j = json.loads(t[t.find("{"):t.rfind("}") + 1])
            items = (j.get("results") or {}).get("item", []) or []
            found += [i for i in items if (i.get("market") or market) == market or not i.get("market")]
            start += len(items)
            if not items:
                break
            time.sleep(0.3)
    out = {}
    for sym, name in names.items():
        nq = norm(base_name(name))
        hits = [i for i in found if norm(i.get("company")) == nq or norm(i.get("company")).startswith(nq)]
        notes, seen = [], set()
        for i in hits:
            url = i.get("messageUrl") or i.get("url") or ""
            if url in seen:
                continue
            seen.add(url)
            notes.append(dict(d=(i.get("releaseTime") or "")[:10], title=i.get("headline") or "", url=url, company=i.get("company")))
        out[sym] = sorted(notes, key=lambda x: x["d"], reverse=True)[:MAX_NOTICES]
    return out, len(found)


# ---------------------------------------------------------------- main
FI_SRC = dict(name="Finansinspektionen’s insider register", url="https://marknadssok.fi.se/Publiceringsklient/en-GB/Search/Search?SearchFunctionType=Insyn")
BAFIN_SRC = dict(name="BaFin’s database of managers’ transactions", url="https://portal.mvp.bafin.de/database/DealingsInfo/")
OI_SRC = dict(name="OpenInsider (from SEC Form 4 filings)", url="http://openinsider.com/%s")
YAHOO_SRC = dict(name="Yahoo Finance (from SEC Form 4 filings)", url="https://finance.yahoo.com/quote/%s/insider-transactions/")
YAHOO_CA = dict(name="Yahoo Finance (from SEDI filings)", url="https://finance.yahoo.com/quote/%s/insider-transactions/")
OSLO_SRC = dict(name="Oslo Børs NewsWeb, managers’ transaction notices", url="https://newsweb.oslobors.no/search?category=1102&issuer=%s")
NASDAQ_SRC = dict(name="Nasdaq Nordic company announcements, Managers’ Transactions", url="https://www.nasdaq.com/european-market-activity/news")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--portfolio", default="data/portfolio.json")
    ap.add_argument("--out", default="data/insiders.json")
    ap.add_argument("--only", default="", help="comma-separated symbols (testing)")
    ap.add_argument("--history", action="store_true", help="the study stocks' insider purchases and sales since 2021 (US, Sweden) -> --hist-out")
    ap.add_argument("--hist-out", default=HIST_OUT)
    ap.add_argument("--more", action="store_true", help="the 70 largest companies of each market (the setup study's list) less the holdings -> --more-out")
    ap.add_argument("--more-out", default="data/insiders_more.json")
    a = ap.parse_args()
    if a.history:
        return history(a)
    today = dt.date.today()
    since = (today - dt.timedelta(days=WINDOW)).isoformat()
    P = json.load(open(a.portfolio, encoding="utf-8"))
    pos = [p for p in P["positions"] if "ETF" not in (p.get("market") or "")]
    if a.more:      # the study's stock list instead, without the holdings (they are in data/insiders.json)
        import setups_data as SD
        own = {p["sym"] for p in P["positions"]}
        pos = []
        for mk, rows in SD.universe().items():
            for d in rows:
                if d["sym"] not in own:
                    m_ = {"USA": "US"}.get(mk, mk)
                    pos.append(dict(sym=d["sym"], name=clean_name(d.get("description") or d["name"], m_), market=m_, cur=d.get("currency"),
                                    full=d.get("description") or d["name"]))
        a.out = a.more_out
        print("insiders --more: %d stocks of the study list (holdings left out)" % len(pos), flush=True)
    if a.only:
        keep = set(a.only.split(","))
        pos = [p for p in pos if p["sym"] in keep]
    prev = {}
    if os.path.exists(a.out):
        try:
            prev = json.load(open(a.out, encoding="utf-8")).get("stocks", {})
        except Exception:
            prev = {}
    S, log = {}, []

    MK = {p["sym"]: (p.get("market"), p.get("full") or p["name"]) for p in pos}

    def done(sym, entry):
        entry["fetched"] = today.isoformat()
        if a.more:
            entry["mk"], entry["name"] = MK.get(sym, (None, None))
        if entry.get("tx") is not None:
            entry["tx"] = sorted(entry["tx"], key=lambda t: t["d"], reverse=True)
            entry["sum"] = summary(entry["tx"], today)
            entry["tx"] = entry["tx"][:MAX_TX]
        S[sym] = entry

    def failed(sym, why):
        log.append("%s: %s" % (sym, why))
        if sym in prev:
            S[sym] = dict(prev[sym], stale=True)

    nordic_dk_fi, norway = {}, {}
    for p in pos:
        sym, mk, name, cur = p["sym"], p.get("market"), p["name"], p.get("cur")
        try:
            if mk == "US":
                tk = sym.split(":")[1].replace("_", ".")
                try:
                    tx = openinsider_tx(tk, since)
                    done(sym, dict(kind="trades", source=OI_SRC["name"], source_url=OI_SRC["url"] % urllib.parse.quote(tk), ticker=tk, tx=tx))
                    time.sleep(0.8)
                    continue
                except Exception as e:
                    log.append("%s: %s; Yahoo used" % (sym, ("OpenInsider lists no trades" if isinstance(e, ValueError) else "OpenInsider failed (%s)" % type(e).__name__)))
            if mk in ("US", "Canada"):
                yt = BL.yahoo_candidates(sym)[0]
                src = YAHOO_SRC if mk == "US" else YAHOO_CA
                try:
                    tx = yahoo_tx(yt, cur, since)
                except urllib.error.HTTPError as e:
                    if e.code != 404:
                        raise
                    tx, yahoo_tx.covers_from = [], None
                    log.append("%s: Yahoo has no insider data for %s" % (sym, yt))
                via = None
                if mk == "Canada" and not tx:
                    us, long = yahoo_us_listing(name)
                    if us:
                        tx2 = yahoo_tx(us, "USD", since)
                        if tx2:
                            tx, yt, via, src = tx2, us, "US listing " + us, YAHOO_SRC
                done(sym, dict(kind="trades", source=src["name"], source_url=src["url"] % yt, ticker=yt, tx=tx, covers_from=yahoo_tx.covers_from,
                               **({"via": via} if via else {})))
            elif mk == "Sweden":
                issuer, tx, q = fi_tx(name, since, today)
                url = FI_URL.replace("sv-SE", "en-GB") + "?" + urllib.parse.urlencode({"SearchFunctionType": "Insyn", "Utgivare": q, "button": "search"})
                done(sym, dict(kind="trades", source=FI_SRC["name"], source_url=url, issuer=issuer, tx=tx))
                if not issuer:
                    log.append("%s: no issuer named like %r in the register" % (sym, q))
            elif mk == "Germany":
                issuer, tx = bafin_tx(name, since, today)
                if issuer:
                    done(sym, dict(kind="trades", source=BAFIN_SRC["name"], source_url=BAFIN_SRC["url"], issuer=issuer, tx=tx))
                else:   # a US company held through Xetra: its US filings
                    us, long = yahoo_us_listing(name)
                    if us:
                        try:
                            tx = openinsider_tx(us, since)
                            done(sym, dict(kind="trades", source=OI_SRC["name"], source_url=OI_SRC["url"] % us, ticker=us, issuer=long,
                                           via="US listing " + us, tx=tx))
                        except Exception as e:
                            log.append("%s: %s; Yahoo used" % (sym, ("OpenInsider lists no trades" if isinstance(e, ValueError) else "OpenInsider failed (%s)" % type(e).__name__)))
                            tx = yahoo_tx(us, "USD", since)
                            done(sym, dict(kind="trades", source=YAHOO_SRC["name"], source_url=YAHOO_SRC["url"] % us, ticker=us, issuer=long,
                                           via="US listing " + us, tx=tx, covers_from=yahoo_tx.covers_from))
                    else:
                        done(sym, dict(kind="trades", source=BAFIN_SRC["name"], source_url=BAFIN_SRC["url"], issuer=None, tx=[]))
                        log.append("%s: not in BaFin's database and no US listing found" % sym)
            elif mk == "Norway":
                norway[sym] = sym.split(":")[1]
            elif mk in ("Denmark", "Finland"):
                nordic_dk_fi[sym] = name
            else:
                log.append("%s: market %s has no source here" % (sym, mk))
        except Exception as e:
            failed(sym, "%s %s" % (type(e).__name__, str(e)[:160]))
        time.sleep(0.4)
        if a.more and len(S) % 25 == 0:
            print("  %d stocks done" % len(S), flush=True)

    if norway:
        try:
            N = oslo_notices(list(norway.values()), since, today)
            for sym, tk in norway.items():
                done(sym, dict(kind="notices", source=OSLO_SRC["name"], source_url=OSLO_SRC["url"] % tk, notices=N.get(tk, [])))
        except Exception as e:
            for sym in norway:
                failed(sym, "Oslo NewsWeb: %s %s" % (type(e).__name__, str(e)[:160]))
    if nordic_dk_fi:
        try:
            N, n_all = nasdaq_notices(nordic_dk_fi, since, today)
            log.append("Nasdaq Nordic: %d managers' transaction announcements in the period" % n_all)
            for sym in nordic_dk_fi:
                done(sym, dict(kind="notices", source=NASDAQ_SRC["name"], source_url=NASDAQ_SRC["url"], notices=N.get(sym, [])))
        except Exception as e:
            for sym in nordic_dk_fi:
                failed(sym, "Nasdaq Nordic: %s %s" % (type(e).__name__, str(e)[:160]))

    if a.only and prev:     # a test run of a few stocks keeps the others
        S = dict(prev, **S)
    out = dict(built=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), window_days=WINDOW, since=since,
               note="Open-market purchases and sales by insiders (managers, board members and closely associated persons); awards, option exercises, "
                    "gifts and programme-linked allotments are counted as other.",
               stocks=S, problems=log)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    kinds = {}
    for v in S.values():
        k = v["kind"] + ("+" if (v.get("tx") or v.get("notices")) else "-")
        kinds[k] = kinds.get(k, 0) + 1
    print("insiders: %d stocks %s; problems: %d" % (len(S), kinds, len(log)))
    for x in log:
        print("  ", x)


if __name__ == "__main__":
    main()
