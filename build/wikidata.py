# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Collect every video game on Wikidata into compact records.

  python build/wikidata.py <out folder>
Writes games.jsonl (one game per line) and entities.json (names of the
platforms, companies, series, outlets, awards and genres the games point to).
Wikidata is CC0. Everything is validated; anything odd is dropped, not guessed.
"""
import concurrent.futures as cf, json, os, re, sys, time, urllib.parse, urllib.request

UA = "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"
API = "https://www.wikidata.org/w/api.php"
SPARQL = "https://query.wikidata.org/sparql"
LANGS = "en|mul|en-gb|ja|de|fr|es|it|pt|nl|sv|pl|ru|ko|zh"
MIN_SCORE = 5   # below this a score is almost always a data error (0/100, "0,042%")

IDS = {  # property -> key in record["ids"]
    "P1733": "steam", "P2725": "gog", "P6337": "pcgw", "P2816": "hltb", "P1933": "moby",
    "P5794": "igdb", "P4806": "gaminghistory", "P2858": "klov", "P12054": "metacritic",
    "P4477": "humble", "P6278": "epic", "P7622": "thegamesdb", "P8261": "origin",
    "P5971": "sega_retro", "P4769": "gamefaqs", "P5247": "giantbomb", "P2864": "opencritic",
    # added Dec 2026 after surveying Wikidata (tools/wikidata_ids_survey.py): ids frontends and tools use
    "P12561": "steamgriddb", "P11688": "mobygames", "P7597": "lutris", "P9968": "rawg", "P5494": "gamespot",
    "P6783": "speedrun", "P11393": "retroachievements", "P8087": "gametdb", "P5838": "nintendo_gameid",
    "P11072": "switch_titleid", "P8084": "eshop", "P5944": "psstore_na", "P12332": "psstore_concept",
    "P5885": "msstore", "P3861": "appstore", "P3418": "googleplay", "P7683": "openretro", "P4917": "gamebase64",
    "P7516": "sps", "P8303": "esrb_game", "P6774": "moddb", "P5385": "ign", "P8351": "vglist",
}
REL = {"P178": "dev", "P123": "pub", "P136": "genres", "P86": "composers",
       "P57": "directors", "P408": "engine", "P404": "modes",
       # age ratings (items such as "PEGI 16"; their names come with the other linked items)
       "P852": "rating_esrb", "P908": "rating_pegi", "P853": "rating_cero", "P914": "rating_usk",
       # how it is played: input devices (gamepad, keyboard, light gun...)
       "P479": "input"}

def http(url, data=None, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={
                "User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except Exception as e:
            time.sleep(min(60, 5 * 2 ** i)); last = e
    raise RuntimeError(f"giving up on {url[:120]}: {last}")

def all_game_ids():
    q = "SELECT ?g WHERE { ?g wdt:P31 wd:Q7889 . }"
    d = http(SPARQL, urllib.parse.urlencode({"query": q, "format": "json"}).encode())
    ids = sorted({b["g"]["value"].rsplit("/", 1)[1] for b in d["results"]["bindings"]},
                 key=lambda q: int(q[1:]))
    return [q for q in ids if re.fullmatch(r"Q\d+", q)]

def entities(qids, props="labels|aliases|claims|sitelinks", tries=80, sleep=time.sleep):
    """Fetch up to 50 items. Wikidata answers 'maxlag' when its servers are busy:
    that means wait and ask again (as its rules require), never give up the build."""
    url = API + "?" + urllib.parse.urlencode({
        "action": "wbgetentities", "ids": "|".join(qids), "props": props,
        "languages": LANGS, "sitefilter": "enwiki", "format": "json", "maxlag": "5"})
    for i in range(tries):
        d = http(url)
        err = d.get("error") if isinstance(d, dict) else {"code": "bad-response"}
        if not err:
            return d.get("entities", {})
        if err.get("code") in ("maxlag", "ratelimited", "internal_api_error_DBQueryError", "bad-response"):
            # busy spells can last an hour or more: back off up to 5 minutes a try (80 tries is several hours)
            wait = max(5, float(err.get("lag", 5))) * min(8, i + 1)
            sleep(min(300, wait))
            continue
        raise RuntimeError(err)
    raise RuntimeError(f"Wikidata stayed busy for {tries} tries")

# ---------- parsing (pure functions, unit-tested) ----------

def pick_label(labels):
    """English first, then Wikidata's multilingual default ('mul'), then British English, then anything."""
    for lang in ("en", "mul", "en-gb"):
        v = (labels or {}).get(lang, {}).get("value")
        if v: return v
    for v in (labels or {}).values():
        if v.get("value"): return v["value"]
    return None

def _item(snak):
    v = (snak.get("datavalue") or {}).get("value")
    return v.get("id") if isinstance(v, dict) and v.get("entity-type") == "item" else None

def _string(snak):
    v = (snak.get("datavalue") or {}).get("value")
    return v.strip() if isinstance(v, str) and v.strip() else None

def _year(snak):
    v = (snak.get("datavalue") or {}).get("value")
    if not isinstance(v, dict) or "time" not in v: return None
    m = re.match(r"^\+(\d{4})-", v["time"])
    if not m: return None
    y = int(m.group(1))
    return y if 1940 <= y <= 2040 and v.get("precision", 0) >= 9 else None

def _date(snak):
    """Full release date 'YYYY-MM-DD', only when Wikidata gives it to the day (precision 11)."""
    v = (snak.get("datavalue") or {}).get("value")
    if not isinstance(v, dict) or v.get("precision") != 11: return None
    m = re.match(r"^\+(\d{4})-(\d{2})-(\d{2})T", v.get("time", ""))
    if not m or not (1940 <= int(m.group(1)) <= 2040) or m.group(2) == "00" or m.group(3) == "00": return None
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

def _claims(ent, prop):
    return [c for c in ent.get("claims", {}).get(prop, []) if c.get("rank") != "deprecated"]

def _quals(claim, prop):
    return claim.get("qualifiers", {}).get(prop, [])

def score_to_100(text):
    """'92/100' -> 92, '8.5/10' -> 85, '4/5' -> 80, '93%' -> 93. Anything else -> None."""
    t = (text or "").replace(",", ".").replace(" ", "")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)", t)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        if b in (5, 10, 20, 40, 100) and 0 <= a <= b:
            return round(100 * a / b, 1)
        return None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)%", t)
    if m and 0 <= float(m.group(1)) <= 100:
        return float(m.group(1))
    return None

def parse_game(ent):
    if ent.get("missing") is not None or "claims" not in ent: return None
    rec = {"id": ent["id"]}
    labels = ent.get("labels", {})
    name = pick_label(labels)
    if not name: return None
    rec["name"] = name
    names = {name}
    for v in labels.values(): names.add(v["value"])
    for lst in ent.get("aliases", {}).values():
        for v in lst: names.add(v["value"])
    rec["names"] = sorted(n for n in names if 0 < len(n) <= 200)
    wiki = ent.get("sitelinks", {}).get("enwiki", {}).get("title")
    if wiki: rec["wiki"] = wiki

    plats = []
    for c in _claims(ent, "P400"):
        q = _item(c["mainsnak"])
        if q and q not in plats: plats.append(q)
    if plats: rec["platforms"] = plats

    released, dates = {}, {}
    for c in _claims(ent, "P577"):
        y = _year(c["mainsnak"])
        if not y: continue
        d = _date(c["mainsnak"])
        ps = [_item(s) for s in _quals(c, "P400")] or [""]
        for p in ps:
            if p is None: continue
            released[p] = min(y, released.get(p, 9999))
            if d: dates[p] = min(d, dates.get(p, "9999"))
    if released: rec["released"] = released
    if dates: rec["dates"] = dates          # full release dates, where Wikidata has the day

    for prop, key in REL.items():
        vals = []
        for c in _claims(ent, prop):
            q = _item(c["mainsnak"])
            if q and q not in vals: vals.append(q)
        if vals: rec[key] = vals

    series = []
    for c in _claims(ent, "P179"):
        q = _item(c["mainsnak"])
        if not q: continue
        n = next((_string(s) for s in _quals(c, "P1545")), None)
        series.append({"id": q, **({"n": n} if n and len(n) <= 10 else {})})
    if series: rec["series"] = series
    for prop, key in (("P155", "follows"), ("P156", "followedBy"), ("P144", "basedOn")):
        vals = [q for q in (_item(c["mainsnak"]) for c in _claims(ent, prop)) if q and q != ent.get("id")]   # Wikidata slips: a game "following" itself
        if vals: rec[key] = vals[:5]

    best = {}   # (outlet, platform, method) -> (rank, score dict): one score each
    for c in _claims(ent, "P444"):
        raw = _string(c["mainsnak"])
        val = score_to_100(raw)
        by = next((q for q in (_item(s) for s in _quals(c, "P447")) if q), None)
        if val is None or not by or val < MIN_SCORE: continue
        plat = next((q for q in (_item(s) for s in _quals(c, "P400")) if q), None)
        method = next((q for q in (_item(s) for s in _quals(c, "P459")) if q), None)
        count = next((_string(s) for s in _quals(c, "P7887")), None)
        s = {"by": by, "score": val, "raw": raw}
        if plat: s["platform"] = plat
        if method: s["method"] = method
        if count and count.isdigit(): s["reviews"] = int(count)
        k = (by, plat, method)
        rank = (c.get("rank") == "preferred", "reviews" in s)
        if k not in best or rank > best[k][0]:
            best[k] = (rank, s)
    if best: rec["scores"] = [v[1] for v in best.values()]

    for prop, key in (("P166", "awards"), ("P1411", "nominations")):
        vals = []
        for c in _claims(ent, prop):
            q = _item(c["mainsnak"])
            if not q: continue
            y = next((y for y in (_year(s) for s in _quals(c, "P585")) if y), None)
            vals.append({"id": q, **({"year": y} if y else {})})
        if vals: rec[key] = vals

    ids = {}
    for prop, key in IDS.items():
        vals = sorted({v for v in (_string(c["mainsnak"]) for c in _claims(ent, prop)) if v and len(v) <= 200})
        if vals: ids[key] = vals
    if ids: rec["ids"] = ids
    return rec

def referenced(rec):
    out = set(rec.get("platforms", []))
    out.update(p for p in rec.get("released", {}) if p)
    for k in REL.values(): out.update(rec.get(k, []))
    for k in ("follows", "followedBy", "basedOn"): out.update(rec.get(k, []))
    for k in ("series", "awards", "nominations"): out.update(x["id"] for x in rec.get(k, []))
    for s in rec.get("scores", []):
        out.add(s["by"]); out.update(x for x in (s.get("platform"), s.get("method")) if x)
    return out

# ---------- run ----------

def batches(xs, n=50):
    for i in range(0, len(xs), n): yield xs[i:i + n]

def main(out="build/out"):
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    qids = all_game_ids()
    print(f"{len(qids)} game items", flush=True)
    if len(qids) < 100_000:
        raise SystemExit("Too few games returned - not writing a broken build")
    refs, n = set(), 0
    with open(f"{out}/games.jsonl", "w", encoding="utf-8") as fh, cf.ThreadPoolExecutor(4) as ex:
        for i, ents in enumerate(ex.map(entities, list(batches(qids)))):
            for ent in ents.values():
                rec = parse_game(ent)
                if rec:
                    fh.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
                    refs |= referenced(rec); n += 1
            if i % 200 == 0: print(f"  {i * 50} fetched, {n} kept, {time.time() - t0:.0f}s", flush=True)
    names = {}
    ref_list = sorted(refs - set(qids), key=lambda q: int(q[1:]))
    with cf.ThreadPoolExecutor(4) as ex:
        for ents in ex.map(lambda b: entities(b, "labels"), list(batches(ref_list))):
            for q, e in ents.items():
                v = pick_label(e.get("labels", {}))
                if v: names[q] = v
    json.dump(names, open(f"{out}/entities.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"done: {n} games, {len(names)} named entities, {time.time() - t0:.0f}s")

if __name__ == "__main__":
    main(*sys.argv[1:])
