from flask import Flask, render_template, request, jsonify
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timezone
from urllib.parse import urljoin
import sqlite3, requests, hashlib, re, json, os, unicodedata, time
from collections import Counter
from bs4 import BeautifulSoup
from dateutil import parser as dateparser

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "blaulicht.db")
app = Flask(__name__)

# Official sources first. The aggregator is explicitly marked as supplementary,
# not an official authority. Add sources only after checking their terms/robots rules.
SOURCES = [
    {"name":"Kantonspolizei Aargau – Medienmitteilungen", "url":"https://www.ag.ch/de/medien/medienmitteilungen-kapo", "official":True},
    {"name":"Kanton Aargau – Medienportal", "url":"https://www.ag.ch/de/medien", "official":True},
    {"name":"Polizeimeldungen Aargau – Feuerwehr", "url":"https://polizei-aargau.ch/meldungen/feuerwehr/", "official":False},
    {"name":"Polizeimeldungen Aargau – Aargau", "url":"https://polizei-aargau.ch/meldungen/aargau/", "official":False},
]
HEADERS = {"User-Agent":"BlaulichtMonitorAargau/1.0 (public media monitoring; contact: admin@example.invalid)"}
CATEGORIES = {
    "Brand / Explosion": ["brand","feuer","explosion","rauch","brenn","brandstiftung"],
    "Verkehrsunfall": ["unfall","kollision","verkehr","autolenker","motorrad","fussgänger","velofahrer"],
    "Gewalt / Überfall": ["überfall","raub","angriff","schuss","messer","gewalt","tätlich"],
    "Einbruch / Diebstahl": ["einbruch","diebstahl","gestohlen","kupferdieb","trickdiebstahl"],
    "Vermisst / Fahndung": ["vermisst","fahndung","zeugenaufruf","gesucht"],
    "Rettung / Notfall": ["rettung","rettungsdienst","reanimation","abgestürzt","eingeklemmt"],
    "Natur / Unwetter": ["unwetter","hochwasser","überschwemmung","sturm","lawine","murgang"],
    "Übriges": []
}

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

# Official district allocation, valid from 1 January 2026 (Aargau decree 117.110).
DISTRICTS = {
"Aarau": "Aarau, Biberstein, Buchs, Densbüren, Erlinsbach, Gränichen, Hirschthal, Küttigen, Muhen, Oberentfelden, Suhr, Unterentfelden",
"Baden": "Baden, Bellikon, Bergdietikon, Birmenstorf, Ehrendingen, Ennetbaden, Fislisbach, Freienwil, Gebenstorf, Killwangen, Künten, Mägenwil, Mellingen, Neuenhof, Niederrohrdorf, Oberrohrdorf, Obersiggenthal, Remetschwil, Spreitenbach, Stetten, Untersiggenthal, Wettingen, Wohlenschwil, Würenlingen, Würenlos",
"Bremgarten": "Arni, Berikon, Bremgarten, Büttikon, Dottikon, Eggenwil, Fischbach-Göslikon, Hägglingen, Islisberg, Jonen, Niederwil, Oberlunkhofen, Oberwil-Lieli, Rudolfstetten-Friedlisberg, Sarmenstorf, Tägerig, Uezwil, Unterlunkhofen, Villmergen, Widen, Wohlen, Zufikon",
"Brugg": "Auenstein, Birr, Birrhard, Bözberg, Brugg, Habsburg, Hausen, Lupfig, Mandach, Mönthal, Mülligen, Remigen, Riniken, Rüfenach, Schinznach, Thalheim, Veltheim, Villigen, Windisch",
"Kulm": "Beinwil am See, Birrwil, Dürrenäsch, Gontenschwil, Holziken, Leimbach, Leutwil, Menziken, Oberkulm, Reinach, Schlossrued, Schmiedrued, Schöftland, Teufenthal, Unterkulm, Zetzwil",
"Laufenburg": "Böztal, Eiken, Frick, Gansingen, Gipf-Oberfrick, Herznach-Ueken, Kaisten, Laufenburg, Mettauertal, Münchwilen, Oberhof, Oeschgen, Schwaderloch, Sisseln, Wittnau, Wölflinswil, Zeihen",
"Lenzburg": "Ammerswil, Boniswil, Brunegg, Dintikon, Egliswil, Fahrwangen, Hallwil, Hendschiken, Holderbank, Hunzenschwil, Lenzburg, Meisterschwanden, Möriken-Wildegg, Niederlenz, Othmarsingen, Rupperswil, Schafisheim, Seengen, Seon, Staufen",
"Muri": "Abtwil, Aristau, Auw, Beinwil/Freiamt, Besenbüren, Bettwil, Boswil, Bünzen, Buttwil, Dietwil, Geltwil, Kallern, Merenschwand, Mühlau, Muri, Oberrüti, Rottenschwil, Sins, Waltenschwil",
"Rheinfelden": "Hellikon, Kaiseraugst, Magden, Möhlin, Mumpf, Obermumpf, Olsberg, Rheinfelden, Schupfart, Stein, Wallbach, Wegenstetten, Zeiningen, Zuzgen",
"Zofingen": "Aarburg, Bottenwil, Brittnau, Kirchleerau, Kölliken, Moosleerau, Murgenthal, Oftringen, Reitnau, Rothrist, Safenwil, Staffelbach, Strengelbach, Uerkheim, Vordemwald, Wiliberg, Zofingen",
"Zurzach": "Böttstein, Döttingen, Endingen, Fisibach, Full-Reuenthal, Klingnau, Koblenz, Leibstadt, Lengnau, Leuggern, Mellikon, Schneisingen, Siglistorf, Tegerfelden, Zurzach"
}
MUNICIPALITY_DISTRICT = {}
for district, names in DISTRICTS.items():
    for name in names.split(","):
        MUNICIPALITY_DISTRICT[name.strip()] = district


def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS reports(
            id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT UNIQUE,
            title TEXT NOT NULL, summary TEXT, url TEXT NOT NULL, source TEXT,
            official INTEGER DEFAULT 0, category TEXT, municipality TEXT,
            published TEXT, found_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS scan_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, scanned_at TEXT, source TEXT,
            status TEXT, details TEXT)""")
        # Safe schema upgrades for databases created by version 1.
        columns = {r[1] for r in con.execute("PRAGMA table_info(reports)")}
        for name, typ in [("district", "TEXT"), ("short_summary", "TEXT"), ("event_key", "TEXT")]:
            if name not in columns:
                con.execute(f"ALTER TABLE reports ADD COLUMN {name} {typ}")
        con.execute("CREATE TABLE IF NOT EXISTS geocache(municipality TEXT PRIMARY KEY, lat REAL, lon REAL, updated_at TEXT)")
        # Enrich records already stored by version 1.
        for row in con.execute("SELECT id,title,summary,municipality,category FROM reports WHERE district IS NULL OR short_summary IS NULL"):
            municipality = row["municipality"] or municipality_from_title(row["title"])
            district = district_for(municipality)
            short = make_summary(row["title"], row["summary"])
            key = event_key(row["title"], municipality, row["category"])
            con.execute("UPDATE reports SET municipality=?,district=?,short_summary=?,event_key=? WHERE id=?",
                        (municipality,district,short,key,row["id"]))


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()

def categorize(text):
    t = text.lower()
    for cat, words in CATEGORIES.items():
        if any(w in t for w in words):
            return cat
    return "Übriges"

def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def district_for(municipality):
    if not municipality: return ""
    key = norm(municipality)
    for name, district in MUNICIPALITY_DISTRICT.items():
        if norm(name) == key: return district
    return ""

def municipality_from_title(title):
    t = norm(title)
    # Longest-first avoids matching a short municipality inside a compound name.
    for name in sorted(MUNICIPALITY_DISTRICT, key=len, reverse=True):
        if re.search(r"(?<![a-z])" + re.escape(norm(name)) + r"(?![a-z])", t):
            return name
    return ""

def make_summary(title, snippet):
    text = clean(snippet)
    if not text or norm(text) == norm(title):
        return "Automatisch erkannte Meldung. Bitte Originalquelle öffnen, um Einzelheiten zu prüfen."
    # Keep a short excerpt; this is a mechanical preview, not an AI-confirmed account.
    text = re.sub(r"^" + re.escape(title), "", text, flags=re.I).strip(" :-–|.")
    sentences = re.split(r"(?<=[.!?])\s+", text)
    excerpt = " ".join(sentences[:2]).strip()
    return (excerpt[:260].rstrip() + ("…" if len(excerpt) > 260 else "")) or "Kurzbeschreibung in der Quelle öffnen."

def event_key(title, municipality, category):
    # Conservative grouping key: same normalized headline/location/category.
    tokens = sorted(set(norm(title).split()))
    raw = "|".join([norm(municipality), category or "", " ".join(tokens)])
    return hashlib.sha1(raw.encode()).hexdigest()[:16]

def parse_date(text):
    # Prefer dates found in listing cards; don't fabricate a date if absent.
    m = re.search(r"\b\d{1,2}\.\s+[A-Za-zäöüÄÖÜ]+\s+20\d{2}\b", text)
    if m:
        try: return dateparser.parse(m.group(0), dayfirst=True).isoformat()
        except Exception: pass
    return ""

def extract_listing(source):
    r = requests.get(source["url"], headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    found, seen = [], set()
    # Collect likely news/article links. The parser intentionally avoids copying full article text.
    for a in soup.select("a[href]"):
        href = urljoin(source["url"], a.get("href",""))
        title = clean(a.get_text(" ", strip=True))
        if len(title) < 18 or len(title) > 220: continue
        if not href.startswith("http") or href in seen: continue
        if not any(x in href.lower() for x in ["/meldung", "/medien", "/202", "/news", "/artikel"]):
            continue
        seen.add(href)
        parent = a
        for _ in range(3):
            if parent.parent: parent = parent.parent
        snippet = clean(parent.get_text(" ", strip=True))
        if len(snippet) > 700: snippet = snippet[:697] + "..."
        found.append({"title":title, "url":href, "summary":snippet, "published":parse_date(snippet)})
    # For the curated Aargau aggregator, article cards often link to full articles.
    return found[:100]

def store(item, source):
    title = clean(item["title"])
    summary = clean(item.get("summary", ""))
    fingerprint = hashlib.sha256((title.lower()+"|"+item["url"]).encode()).hexdigest()
    text = title + " " + summary
    category = categorize(text)
    municipality = municipality_from_title(title + " " + summary)
    district = district_for(municipality)
    published = item.get("published") or ""
    short = make_summary(title, summary)
    key = event_key(title, municipality, category)
    with db() as con:
        con.execute("""INSERT OR IGNORE INTO reports
        (fingerprint,title,summary,url,source,official,category,municipality,district,published,found_at,short_summary,event_key)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (fingerprint,title,summary,item["url"],source["name"],int(source["official"]),
         category,municipality,district,published,datetime.now(timezone.utc).isoformat(),short,key))

def scan_all():
    init_db()
    for source in SOURCES:
        try:
            items = extract_listing(source)
            for item in items: store(item, source)
            status, details = "OK", f"{len(items)} mögliche Einträge geprüft"
        except Exception as e:
            status, details = "FEHLER", str(e)[:300]
        with db() as con:
            con.execute("INSERT INTO scan_log(scanned_at,source,status,details) VALUES(?,?,?,?)",
                        (datetime.now(timezone.utc).isoformat(), source["name"], status, details))

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/reports")
def reports():
    q = clean(request.args.get("q", ""))
    category = request.args.get("category", "")
    district = request.args.get("district", "")
    municipality = request.args.get("municipality", "")
    date = request.args.get("date", "")
    params, where = [], []
    if q:
        where.append("(title LIKE ? OR summary LIKE ? OR municipality LIKE ? OR district LIKE ?)")
        params += [f"%{q}%"]*4
    if category: where.append("category=?"); params.append(category)
    if district: where.append("district=?"); params.append(district)
    if municipality: where.append("municipality=?"); params.append(municipality)
    if date: where.append("date(COALESCE(NULLIF(published,''),found_at))=?"); params.append(date)
    sql = "SELECT * FROM reports" + (" WHERE "+" AND ".join(where) if where else "") + " ORDER BY COALESCE(NULLIF(published,''),found_at) DESC LIMIT 500"
    with db() as con:
        rows = [dict(r) for r in con.execute(sql, params).fetchall()]
        counts = Counter(r.get("event_key") for r in rows if r.get("event_key"))
        for row in rows:
            row["event_count"] = counts.get(row.get("event_key"), 1)
        stats = {r["category"]:r["n"] for r in con.execute("SELECT category,COUNT(*) n FROM reports WHERE date(found_at)=date('now') GROUP BY category")}
        last = con.execute("SELECT MAX(scanned_at) FROM scan_log").fetchone()[0]
        logs = [dict(r) for r in con.execute("SELECT * FROM scan_log ORDER BY id DESC LIMIT 8").fetchall()]
        districts = sorted(DISTRICTS.keys())
        municipalities = sorted(MUNICIPALITY_DISTRICT.keys())
    return jsonify({"reports":rows,"stats":stats,"last_scan":last,"logs":logs,"districts":districts,"municipalities":municipalities})

@app.route("/api/geocode/<path:municipality>")
def geocode(municipality):
    municipality = clean(municipality)
    if municipality not in MUNICIPALITY_DISTRICT:
        return jsonify({"error":"Gemeinde nicht im Aargauer Verzeichnis"}), 404
    with db() as con:
        cached = con.execute("SELECT lat,lon FROM geocache WHERE municipality=?", (municipality,)).fetchone()
    if cached:
        return jsonify({"lat":cached["lat"],"lon":cached["lon"]})
    try:
        # Public geocoder: throttle uncached lookups to avoid bursts.
        time.sleep(1.0)
        response = requests.get("https://photon.komoot.io/api/", params={"q":municipality+", Aargau, Switzerland", "limit":1}, headers=HEADERS, timeout=12)
        response.raise_for_status()
        features = response.json().get("features", [])
        if not features: return jsonify({"error":"Keine Koordinate gefunden"}), 404
        lon, lat = features[0]["geometry"]["coordinates"]
        with db() as con:
            con.execute("INSERT OR REPLACE INTO geocache(municipality,lat,lon,updated_at) VALUES(?,?,?,?)",
                        (municipality,lat,lon,datetime.now(timezone.utc).isoformat()))
        return jsonify({"lat":lat,"lon":lon})
    except Exception as e:
        return jsonify({"error":str(e)[:160]}), 502

@app.post("/api/scan")
def manual_scan():
    scan_all()
    return jsonify({"ok":True})

if __name__ == "__main__":
    init_db()
    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(scan_all, "interval", minutes=15, id="source_scan", max_instances=1)
    scheduler.start()
    # Initial scan on startup
    scan_all()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
