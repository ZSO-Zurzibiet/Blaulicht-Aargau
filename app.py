from flask import Flask, render_template, render_template_string, request, jsonify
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

# Self-contained fallback: the dashboard still works if the templates/ or static/ folders
# were not uploaded to the Git repository. The normal template is preferred when present.
FALLBACK_HTML = '<!doctype html>\n<html lang="de">\n<head>\n<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<title>Blaulicht Monitor Aargau</title><style>\n:root{--bg:#f3f5f8;--ink:#17212e;--muted:#6b7787;--line:#e4e9ef;--red:#bd2834;--navy:#172b43}\n*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,-apple-system,Segoe UI,sans-serif}\nheader{background:var(--navy);color:#fff;padding:20px max(24px,calc((100% - 1240px)/2));display:flex;justify-content:space-between;align-items:center;gap:20px}\n.brand{display:flex;align-items:center;gap:13px}.mark{width:48px;height:48px;border-radius:12px;background:var(--red);display:grid;place-items:center;font-weight:900;letter-spacing:-1px}.brand h1{font-size:21px;margin:0}.brand h1 span{color:#ffb6b9}.brand p{margin:2px 0 0;color:#c5d0dc;font-size:12px}.header-right{font-size:12px;color:#d5e0ea}.pulse{display:inline-block;width:8px;height:8px;background:#54d69a;border-radius:50%;margin-right:7px}\nmain{max-width:1240px;margin:32px auto;padding:0 24px}.intro{display:flex;justify-content:space-between;align-items:end;gap:20px;margin-bottom:22px}.eyebrow{font-size:10px;letter-spacing:1.6px;color:var(--red);font-weight:800;margin:0 0 7px}.intro h2{font-size:28px;margin:0 0 5px;letter-spacing:-.7px}.muted{color:var(--muted);margin:0;font-size:13px}\nbutton{background:var(--red);color:white;border:0;border-radius:8px;padding:12px 17px;font-weight:700;cursor:pointer}button:disabled{opacity:.6}\n.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px}.stat,.panel{background:white;border:1px solid var(--line);border-radius:12px}.stat{padding:17px 19px}.stat small{display:block;color:var(--muted);font-size:12px}.stat strong{font-size:29px;display:block;margin-top:5px}\n.panel{padding:20px;margin-bottom:16px}.toolbar{display:flex;justify-content:space-between;gap:20px;align-items:center;margin-bottom:16px}.toolbar h3,.panel h3{margin:0 0 4px;font-size:16px}.filters{display:flex;gap:8px;flex-wrap:wrap}input,select{border:1px solid var(--line);border-radius:8px;padding:10px 11px;color:var(--ink);background:white;font:inherit;font-size:13px}#q{width:230px}\n.report{padding:16px 2px;border-top:1px solid var(--line);display:grid;grid-template-columns:120px 1fr auto;gap:14px;align-items:start}.report:first-child{border-top:0}.date{font-size:11px;color:var(--muted);padding-top:4px}.report h4{margin:0 0 5px;font-size:15px}.report p{margin:0;color:#566273;font-size:13px}.tag{display:inline-block;border-radius:30px;background:#f1f3f6;color:#455367;font-size:10px;padding:4px 9px;margin-top:8px}.tag.fire{background:#fff0ed;color:#b43a2b}.tag.traffic{background:#fff6df;color:#946100}.tag.crime{background:#fbecef;color:#a52c43}.report a{color:var(--red);text-decoration:none;font-size:12px;font-weight:700;white-space:nowrap}.origin{display:block;color:#8792a0;font-size:10px;margin-top:5px}.empty{padding:30px;text-align:center;color:var(--muted);font-size:13px}\n.bottom{display:grid;grid-template-columns:1fr 1fr;gap:16px}.sources ul{list-style:none;padding:0;margin:12px 0 0}.sources li{padding:9px 0;border-top:1px solid var(--line);display:flex;justify-content:space-between;gap:10px;font-size:12px}.sources a{color:var(--navy);text-decoration:none}.sources em{font-style:normal;color:#237b54;font-size:10px;white-space:nowrap}.sources em.secondary{color:#8b6a29}.logs div{padding:7px 0;border-bottom:1px solid var(--line);font-size:11px;color:var(--muted)}footer{text-align:center;color:#8b95a2;font-size:11px;padding:15px 0 28px}\n@media(max-width:760px){header{align-items:flex-start;flex-direction:column}.header-right{padding-left:61px}.intro,.toolbar{align-items:flex-start;flex-direction:column}.stats{grid-template-columns:repeat(2,1fr)}.filters{width:100%}#q{width:100%}.filters input,.filters select{flex:1;min-width:130px}.report{grid-template-columns:1fr auto;gap:5px}.date{grid-column:1/-1}.bottom{grid-template-columns:1fr}.intro h2{font-size:24px}}\n#map{height:390px;width:100%;border-radius:9px;z-index:1}.map-note{font-size:11px;color:var(--muted);margin:10px 0 0}.map-panel{overflow:hidden}\n\n</style><link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">\n</head>\n<body>\n<header><div class="brand"><div class="mark">BM</div><div><h1>Blaulicht Monitor <span>Aargau</span></h1><p>Öffentliche Ereignis- und Medienmeldungen</p></div></div>\n<div class="header-right"><span class="pulse"></span> Automatische Prüfung alle 15 Minuten</div></header>\n<main>\n<section class="intro"><div><p class="eyebrow">LAGEÜBERSICHT · KANTON AARGAU</p><h2>Aktuelle Meldungen im Überblick</h2><p class="muted">Zusammengeführte öffentliche Meldungen mit Verweis auf die jeweilige Originalquelle.</p></div><button id="scan">Jetzt aktualisieren</button></section>\n<section class="stats" id="stats">\n<div class="stat"><small>Alle Meldungen heute</small><strong id="total">–</strong></div>\n<div class="stat"><small>Brände / Explosionen</small><strong id="fires">–</strong></div>\n<div class="stat"><small>Verkehrsunfälle</small><strong id="traffic">–</strong></div>\n<div class="stat"><small>Polizei / Delikte</small><strong id="police">–</strong></div>\n</section>\n<section class="panel">\n<div class="toolbar"><div><h3>Meldungsübersicht</h3><p class="muted" id="scaninfo">Lade Meldungen …</p></div>\n<div class="filters"><input id="q" placeholder="Suche nach Ort oder Stichwort …"><select id="district"><option value="">Alle Bezirke</option></select><select id="municipality"><option value="">Alle Gemeinden</option></select><select id="category"><option value="">Alle Ereignisarten</option><option>Brand / Explosion</option><option>Verkehrsunfall</option><option>Gewalt / Überfall</option><option>Einbruch / Diebstahl</option><option>Vermisst / Fahndung</option><option>Rettung / Notfall</option><option>Natur / Unwetter</option><option>Übriges</option></select><input id="date" type="date"></div></div>\n<div id="reports" class="reports"><div class="empty">Meldungen werden geladen …</div></div>\n</section>\n<section class="panel map-panel"><div class="toolbar"><div><h3>Ereigniskarte Aargau</h3><p class="muted">Markierungen zeigen den Gemeindeort, nicht den exakten Einsatzort.</p></div></div><div id="map"></div><p class="map-note">Die Karte verwendet OpenStreetMap und eine öffentliche Geokodierung. Bei fehlender Gemeindezuordnung erscheint kein Kartenpunkt.</p></section>\n<section class="bottom">\n<div class="panel sources"><h3>Überwachte Quellen</h3><ul>\n<li><a target="_blank" href="https://www.ag.ch/de/medien/medienmitteilungen-kapo">Kantonspolizei Aargau – offizielles Medienportal</a><em>Offiziell</em></li>\n<li><a target="_blank" href="https://www.ag.ch/de/medien">Kanton Aargau – Medienportal</a><em>Offiziell</em></li>\n<li><a target="_blank" href="https://polizei-aargau.ch/meldungen/feuerwehr/">Polizeimeldungen Aargau – Feuerwehr</a><em class="secondary">Ergänzende Drittquelle</em></li>\n<li><a target="_blank" href="https://polizei-aargau.ch/meldungen/aargau/">Polizeimeldungen Aargau – Kanton</a><em class="secondary">Ergänzende Drittquelle</em></li>\n</ul></div>\n<div class="panel"><h3>Letzte Systemprüfungen</h3><div id="logs" class="logs">Noch keine Prüfdaten.</div></div>\n</section>\n<footer>Informationsübersicht zu öffentlich publizierten Meldungen. Keine Echtzeit-Einsatzdaten und kein Ersatz für Behördeninformationen oder Notrufkanäle.</footer>\n</main><script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script><script>\nconst $=id=>document.getElementById(id);\nconst esc=s=>String(s||"").replace(/[&<>"\']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",\'"\':"&quot;","\'":"&#39;"}[c]));\nfunction tagClass(c){if((c||"").includes("Brand"))return "fire";if((c||"").includes("Verkehr"))return "traffic";if((c||"").includes("Gewalt")||(c||"").includes("Einbruch"))return "crime";return ""}\nfunction fmt(s){if(!s)return "Datum nicht angegeben";const d=new Date(s);return isNaN(d)?"":d.toLocaleString("de-CH",{dateStyle:"medium",timeStyle:"short"})}\nlet map, markers;\nfunction initMap(){if(!window.L)return;map=L.map("map").setView([47.38,8.15],9);L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:\'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>\'}).addTo(map);markers=L.layerGroup().addTo(map)}\nasync function populateOptions(data){const d=$("district"),m=$("municipality");if(d.options.length===1)data.districts.forEach(x=>d.add(new Option("Bezirk "+x,x)));if(m.options.length===1)data.municipalities.forEach(x=>m.add(new Option(x,x)))}\nasync function mapReports(rows){if(!map||!markers)return;markers.clearLayers();const towns=[...new Set(rows.map(r=>r.municipality).filter(Boolean))].slice(0,35);for(const town of towns){try{const r=await fetch("/api/geocode/"+encodeURIComponent(town));if(!r.ok)continue;const p=await r.json();const related=rows.filter(x=>x.municipality===town);const popup=related.slice(0,5).map(x=>`<b>${esc(x.title)}</b><br>${esc(x.category)} · ${esc(fmt(x.published||x.found_at))}<br><a target="_blank" rel="noopener" href="${esc(x.url)}">Originalmeldung</a>`).join("<hr>");L.marker([p.lat,p.lon]).bindPopup(`<b>${esc(town)}</b><br>${related.length} Meldung(en)<hr>${popup}`).addTo(markers)}catch(e){/* map is supplementary */}}}\nasync function load(){\n const p=new URLSearchParams({q:$ ("q").value,category:$ ("category").value,date:$ ("date").value,district:$ ("district").value,municipality:$ ("municipality").value});\n const res=await fetch("/api/reports?"+p);const data=await res.json();await populateOptions(data);const rows=data.reports;\n const today=rows.filter(x=>new Date(x.found_at).toDateString()===new Date().toDateString()).length;\n $("total").textContent=today;$("fires").textContent=data.stats["Brand / Explosion"]||0;$("traffic").textContent=data.stats["Verkehrsunfall"]||0;\n $("police").textContent=(data.stats["Gewalt / Überfall"]||0)+(data.stats["Einbruch / Diebstahl"]||0)+(data.stats["Vermisst / Fahndung"]||0);\n $("scaninfo").textContent=data.last_scan?"Letzte Quellenprüfung: "+fmt(data.last_scan):"Noch keine Quellenprüfung";\n const grouped=new Map();rows.forEach(r=>{const k=r.event_key||String(r.id);if(!grouped.has(k))grouped.set(k,[]);grouped.get(k).push(r)});\n const groups=[...grouped.values()];\n $("reports").innerHTML=groups.length?groups.map(g=>{const r=g[0];const links=g.map(x=>`<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.source)} ↗</a>`).join(" · ");return `<article class="report"><div class="date">${esc(fmt(r.published||r.found_at))}</div><div><h4>${esc(r.title)}</h4><p>${esc(r.short_summary||r.summary)}</p><span class="tag ${tagClass(r.category)}">${esc(r.category)}</span>${r.municipality?` <span class="tag">${esc(r.municipality)}</span>`:""}${r.district?` <span class="tag">Bezirk ${esc(r.district)}</span>`:""}${g.length>1?` <span class="tag">${g.length} zusammengefasste Fundstellen</span>`:""}<span class="origin">${g.some(x=>x.official)?"Mindestens eine offizielle Quelle":"Ergänzende Drittquelle"} · ${links}</span></div></article>`}).join(""):`<div class="empty">Keine passenden Meldungen gefunden. Über «Jetzt aktualisieren» können die Quellen erneut geprüft werden.</div>`;\n $("logs").innerHTML=data.logs.length?data.logs.map(l=>`<div><b>${l.status==="OK"?"✓":"!"} ${esc(l.source)}</b><br>${esc(fmt(l.scanned_at))} · ${esc(l.details)}</div>`).join(""):"Noch keine Prüfdaten.";\n mapReports(rows);\n}\nlet timer;["q","category","date","district","municipality"].forEach(id=>$(id).addEventListener(id==="q"?"input":"change",()=>{clearTimeout(timer);timer=setTimeout(load,300)}));\n$("scan").addEventListener("click",async()=>{$("scan").disabled=true;$ ("scan").textContent="Prüfe Quellen …";try{await fetch("/api/scan",{method:"POST"})}finally{$("scan").disabled=false;$ ("scan").textContent="Jetzt aktualisieren";load()}});\ninitMap();load();setInterval(load,60000);\n\n</script></body></html>\n'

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
    template_path = os.path.join(BASE, "templates", "index.html")
    if os.path.isfile(template_path):
        return render_template("index.html")
    return render_template_string(FALLBACK_HTML)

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
