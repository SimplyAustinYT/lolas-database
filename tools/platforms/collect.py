# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Collect platform names and IDs from every source we use, for the platform cross-reference.

  python tools/platforms/collect.py <out folder> [--db lolas-db.jsonl.gz] [--metadata Metadata.xml]
Needs IGDB_CLIENT_ID / IGDB_CLIENT_SECRET in the environment for IGDB (skipped without them).
Writes one JSON file per source into <out folder>. Only names, short names and IDs are kept: facts, no art,
no descriptions. A source that can't be reached is reported and skipped, never fatal.
"""
import collections, gzip, json, os, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "build"))
UA = {"User-Agent": "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"}

# Open lists on GitHub (licence in brackets; we keep names and IDs only)
LISTS = {
    "playnite": "https://raw.githubusercontent.com/JosefNemec/Playnite/master/source/Playnite/Emulation/Platforms.yaml",  # MIT
    "skyscraper_peas": "https://raw.githubusercontent.com/Gemba/skyscraper/master/peas.json",                          # GPL-3.0
    "skyscraper_idmap": "https://raw.githubusercontent.com/Gemba/skyscraper/master/platforms_idmap.csv",               # GPL-3.0
    "batocera": "https://raw.githubusercontent.com/batocera-linux/batocera.linux/master/package/batocera/emulationstation/batocera-es-system/es_systems.yml",
    "esde": "https://raw.githubusercontent.com/RetroDECK/ES-DE/master/resources/systems/linux/es_systems.xml",        # MIT
    "retropie": "https://raw.githubusercontent.com/RetroPie/RetroPie-Setup/master/platforms.cfg",                       # GPL-3.0
}

def fetch(url, data=None, headers=None, tries=4, timeout=120):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as e:
            print(f"  {url[:80]}: {e}", file=sys.stderr)
            time.sleep(3 * (i + 1))
    return None

# ---- parsers for the open lists (pure: text in, records out) ----

def parse_playnite(text):
    """Playnite's Platforms.yaml without a YAML library: '- Name: X' blocks of 'Key: value' lines."""
    out, cur = [], None
    for line in text.lstrip("\ufeff").splitlines():
        m = re.match(r"^(-\s+|\s+)(\w+):\s*(.*)$", line)
        if not m: continue
        if m.group(1).startswith("-"):
            cur = {}; out.append(cur)
        if cur is None: continue
        k, v = m.group(2), m.group(3).strip()
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip() for x in v[1:-1].split(",") if x.strip()]
        cur[k] = v
    return [{"id": r.get("Id"), "name": r.get("Name"), "igdb": int(r["IgdbId"]) if str(r.get("IgdbId", "")).isdigit() else None,
             "libretro": r.get("Databases") or []} for r in out if r.get("Id")]

def parse_peas(text):
    d = json.loads(text)
    return [{"id": k, "aliases": v.get("aliases", []), "libretro": [v["retroarch_dbname"]] if v.get("retroarch_dbname") else []}
            for k, v in d.items()]

def parse_idmap(text):
    out = []
    for line in text.splitlines():
        if not line or line.startswith("#") or line.startswith("folder,"): continue
        f = (line.split(",") + ["", "", ""])[:4]
        num = lambda s: int(s) if s.strip().lstrip("-").isdigit() and int(s) > 0 else None
        out.append({"id": f[0].strip(), "screenscraper": num(f[1]), "mobygames": num(f[2]), "tgdb": num(f[3])})
    return out

def parse_batocera(text):
    """Top-level 'key:' blocks with indented 'name:', 'manufacturer:', 'release:', 'hardware:', 'group:' lines."""
    out, cur = [], None
    for line in text.splitlines():
        m = re.match(r"^([A-Za-z0-9_+\-]+):\s*$", line)
        if m:
            cur = {"id": m.group(1)}; out.append(cur); continue
        m = re.match(r"^\s{2}(name|manufacturer|release|hardware|group|platform):\s*(.*)$", line)
        if m and cur is not None:
            cur[m.group(1)] = m.group(2).strip().strip('"')
    return [r for r in out if r.get("name")]

def parse_esde(text):
    root = ET.fromstring(text)
    out = []
    for s in root.iter("system"):
        g = lambda t: (s.findtext(t) or "").strip()
        out.append({"id": g("name"), "name": g("fullname"),
                    "platforms": [p for p in re.split(r"[,\s]+", g("platform")) if p]})
    return out

def parse_retropie(text):
    d = collections.defaultdict(dict)
    for line in text.splitlines():
        m = re.match(r'^([a-z0-9]+)_(fullname|platform)="(.*)"$', line.strip())
        if m: d[m.group(1)][m.group(2)] = m.group(3)
    return [{"id": k, "name": v.get("fullname", ""), "platforms": [p for p in v.get("platform", "").split() if p]}
            for k, v in d.items() if v.get("fullname")]

PARSERS = {"playnite": parse_playnite, "skyscraper_peas": parse_peas, "skyscraper_idmap": parse_idmap,
           "batocera": parse_batocera, "esde": parse_esde, "retropie": parse_retropie}

# ---- our own database: which platform items games use, and how often ----

def from_db(path):
    counts, header = collections.Counter(), None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for i, line in enumerate(f):
            o = json.loads(line)
            if i == 0 and "format" in o:
                header = o; continue
            for p in o.get("platforms", []): counts[p] += 1
    names = header.get("names", {}) if header else {}
    return {"launchbox_to_wikidata": header.get("platforms", {}) if header else {},
            "used": [{"q": q, "games": n, "label": names.get(q, "")} for q, n in counts.most_common()]}

# ---- LaunchBox Metadata.xml: platforms and their alternate names ----

def from_launchbox(xml_path):
    plats, alts = {}, collections.defaultdict(list)
    for _, el in ET.iterparse(xml_path, events=("end",)):
        if el.tag == "Platform":
            rec = {c.tag: (c.text or "").strip() for c in el}
            if rec.get("Name"):
                plats[rec["Name"]] = {k: rec[k] for k in ("Name", "Category", "Manufacturer", "Developer", "ReleaseDate",
                                                           "Emulated", "UseMameFiles") if rec.get(k)}
            el.clear()
        elif el.tag == "PlatformAlternateName":
            rec = {c.tag: (c.text or "").strip() for c in el}
            if rec.get("Name") and rec.get("Alternate"): alts[rec["Name"]].append(rec["Alternate"])
            el.clear()
        elif el.tag in ("Game", "GameAlternateName", "GameImage", "Emulator", "EmulatorPlatform"):
            el.clear()
    for n, a in alts.items():
        plats.setdefault(n, {"Name": n})["alternates"] = sorted(set(a))
    return list(plats.values())

# ---- Wikidata: names and other databases' IDs for every platform item our games use ----

PROPS = {"P5795": "igdb", "P5868": "mobygames", "P6078": "gamefaqs", "P5379": "gamecip", "P7592": "videogamegeek"}

def from_wikidata(qids, batch=120):
    out = {}
    for i in range(0, len(qids), batch):
        vals = " ".join(f"wd:{q}" for q in qids[i:i + batch])
        sel = " ".join(f"(GROUP_CONCAT(DISTINCT ?{v};separator='|') AS ?{v}s)" for v in PROPS.values())
        opt = " ".join(f"OPTIONAL {{ ?p wdt:{p} ?{v} }}" for p, v in PROPS.items())
        q = f"""SELECT ?p (SAMPLE(?l) AS ?label) (SAMPLE(?lm) AS ?labelmul) (GROUP_CONCAT(DISTINCT ?a;separator='|') AS ?alts)
          (GROUP_CONCAT(DISTINCT ?ml;separator='|') AS ?makers) (GROUP_CONCAT(DISTINCT ?tl;separator='|') AS ?types)
          (GROUP_CONCAT(DISTINCT ?par;separator='|') AS ?parents) (MIN(YEAR(?inc)) AS ?year) {sel}
          WHERE {{ VALUES ?p {{ {vals} }}
            OPTIONAL {{ ?p rdfs:label ?l FILTER(LANG(?l)='en') }}
            OPTIONAL {{ ?p rdfs:label ?lm FILTER(LANG(?lm)='mul') }}
            OPTIONAL {{ ?p skos:altLabel ?a FILTER(LANG(?a) IN ('en','mul')) }}
            OPTIONAL {{ ?p wdt:P176 ?m . ?m rdfs:label ?ml FILTER(LANG(?ml)='en') }}
            OPTIONAL {{ ?p wdt:P31 ?t . ?t rdfs:label ?tl FILTER(LANG(?tl)='en') }}
            OPTIONAL {{ ?p wdt:P279|wdt:P361|wdt:P144 ?par }}
            OPTIONAL {{ ?p wdt:P571|wdt:P577 ?inc }}
            {opt} }} GROUP BY ?p"""
        raw = fetch("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"}),
                    headers={"Accept": "application/sparql-results+json"})
        if not raw:
            print(f"wikidata batch {i} failed", file=sys.stderr); continue
        for b in json.loads(raw)["results"]["bindings"]:
            g = lambda k: b.get(k, {}).get("value", "")
            sp = lambda k: [x for x in g(k).split("|") if x]
            qid = g("p").rsplit("/", 1)[-1]
            out[qid] = {"label": g("label") or g("labelmul"), "aliases": sp("alts"), "makers": sp("makers"), "types": sp("types"),
                        "parents": [x.rsplit("/", 1)[-1] for x in sp("parents")], "year": int(g("year")) if g("year") else None,
                        **{v: sp(v + "s") for v in PROPS.values() if sp(v + "s")}}
        time.sleep(1)
    return out

# ---- IGDB: every platform with its short name, other name, type and family ----

def from_igdb(cid, secret):
    import igdb
    tok = igdb.token(cid, secret)
    hdr = {"Client-ID": cid, "Authorization": f"Bearer {tok}"}
    out, off = [], 0
    while True:
        rows = igdb.post("https://api.igdb.com/v4/platforms",
                         "fields id,name,slug,abbreviation,alternative_name,generation,platform_family.name,"
                         f"platform_type.name,versions.name; limit 500; offset {off}; sort id asc;", hdr)
        if not rows: break
        for r in rows:
            out.append({"id": r["id"], "name": r.get("name"), "slug": r.get("slug"), "abbreviation": r.get("abbreviation"),
                        "alternative_name": r.get("alternative_name"), "generation": r.get("generation"),
                        "family": (r.get("platform_family") or {}).get("name"), "type": (r.get("platform_type") or {}).get("name"),
                        "versions": [v.get("name") for v in r.get("versions", []) if v.get("name")]})
        if len(rows) < 500: break
        off += 500; time.sleep(0.3)
    return out

def main(argv):
    out = argv[0]; os.makedirs(out, exist_ok=True)
    opt = {k: v for k, v in zip(argv[1:], argv[2:]) if k.startswith("--")}
    keep = "--keep" in argv                         # a second run (with --db) keeps what the first one fetched
    have = lambda name: keep and os.path.exists(os.path.join(out, name + ".json"))
    save = lambda name, obj: json.dump(obj, open(os.path.join(out, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    status = {}
    for name, url in LISTS.items():
        if have(name): status[name] = "kept"; continue
        raw = fetch(url)
        if raw is None: status[name] = "unreachable"; continue
        try:
            recs = PARSERS[name](raw.decode("utf-8")); save(name, recs); status[name] = len(recs)
        except Exception as e:
            status[name] = f"parse failed: {e}"
    db = None
    if opt.get("--db") and os.path.exists(opt["--db"]):
        db = from_db(opt["--db"]); save("ours", db); status["ours"] = len(db["used"])
    if opt.get("--metadata") and os.path.exists(opt["--metadata"]):
        lb = from_launchbox(opt["--metadata"]); save("launchbox", lb); status["launchbox"] = len(lb)
    if db:
        qs = sorted({u["q"] for u in db["used"] if re.fullmatch(r"Q\d+", u["q"])} |
                    {q for qs in db["launchbox_to_wikidata"].values() for q in qs})
        wd = from_wikidata(qs); save("wikidata", wd); status["wikidata"] = f"{len(wd)} of {len(qs)}"
    cid, sec = os.environ.get("IGDB_CLIENT_ID", "").strip(), os.environ.get("IGDB_CLIENT_SECRET", "").strip()
    if cid and sec and not have("igdb"):
        try:
            ig = from_igdb(cid, sec); save("igdb", ig); status["igdb"] = len(ig)
        except Exception as e:
            status["igdb"] = f"failed: {e}"
    if keep and os.path.exists(os.path.join(out, "_status.json")):
        status = {**json.load(open(os.path.join(out, "_status.json"))), **{k: v for k, v in status.items() if v != "kept"}}
    save("_status", status)
    print(json.dumps(status, indent=1))

if __name__ == "__main__":
    main(sys.argv[1:])
