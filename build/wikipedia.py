# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Review aggregator scores from the review boxes in English Wikipedia game articles.

  python build/wikipedia.py <build/out folder>
Reads games.jsonl (each game's Wikipedia article title) and entities.json (platform names), asks
Wikipedia for each article's wikitext 50 at a time, and keeps only the numbers in the
{{Video game reviews}} box's Metacritic (MC) and GameRankings (GR) fields - facts, credited to
Wikipedia (CC BY-SA). No article text is stored. Writes wikipedia_scores.json:
  {"Q...": [{"by": "Q150248", "score": 85, "raw": "85/100", "platform": "Q10680"}, ...]}
and wikipedia_report.md.
"""
import collections, json, os, re, sys, time, urllib.parse, urllib.request

API = "https://en.wikipedia.org/w/api.php"
UA = "LOLAS-database/0.2 (https://github.com/SimplyAustinYT/lolas-database)"
OUTLETS = {"mc": "Q150248", "gr": "Q3100484"}          # Metacritic, GameRankings
TEMPLATES = re.compile(r"\{\{\s*(video game reviews|vg reviews|vgreviews|video game multiple console reviews|"
                       r"vg multiple console reviews|vgrtable)\s*[|}]", re.I)

# Abbreviations used in the boxes -> words that appear in the platform's Wikidata name
PLATFORM_WORDS = {
    "ps": ["playstation"], "ps1": ["playstation"], "psx": ["playstation"], "psone": ["playstation"],
    "ps2": ["playstation 2"], "ps3": ["playstation 3"], "ps4": ["playstation 4"], "ps5": ["playstation 5"],
    "psp": ["playstation portable"], "vita": ["playstation vita"], "psv": ["playstation vita"],
    "x360": ["xbox 360"], "xbox 360": ["xbox 360"], "360": ["xbox 360"], "xb": ["xbox"], "xbox": ["xbox"],
    "xone": ["xbox one"], "xb1": ["xbox one"], "xbo": ["xbox one"], "xbox one": ["xbox one"],
    "xsxs": ["xbox series"], "xsx": ["xbox series"], "xbsx": ["xbox series"], "xbox series x/s": ["xbox series"],
    "ns": ["switch"], "nsw": ["switch"], "switch": ["switch"], "ns2": ["switch 2"],
    "wii": ["wii"], "wiiu": ["wii u"], "wii u": ["wii u"], "gc": ["gamecube"], "ngc": ["gamecube"],
    "n64": ["nintendo 64"], "ds": ["nintendo ds"], "nds": ["nintendo ds"], "3ds": ["3ds"],
    "gba": ["game boy advance"], "gbc": ["game boy color"], "gb": ["game boy"],
    "dc": ["dreamcast"], "sat": ["saturn"], "gen": ["genesis", "mega drive"], "md": ["mega drive", "genesis"],
    "snes": ["super nintendo", "super nes"], "nes": ["nintendo entertainment system"],
    "pc": ["windows", "pc"], "win": ["windows"], "mac": ["macos", "mac os"], "linux": ["linux"],
    "ios": ["ios"], "android": ["android"], "stadia": ["stadia"],
}

def http(url, tries=6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=90))
        except Exception:
            if i == tries - 1: raise
            time.sleep(5 * (i + 1))

# ---------- parsing (pure functions, unit-tested) ----------

def review_box(wikitext):
    """The body of the first review box, braces balanced, or None."""
    m = TEMPLATES.search(wikitext or "")
    if not m: return None
    i, depth = m.start(), 0
    while i < len(wikitext):
        if wikitext.startswith("{{", i): depth += 1; i += 2; continue
        if wikitext.startswith("}}", i):
            depth -= 1; i += 2
            if depth == 0: return wikitext[m.start() + 2:i - 2]
            continue
        i += 1
    return None

def params(body):
    """Top-level |name=value pairs of a template body (nested templates and links kept whole)."""
    out, depth, cur = {}, 0, ""
    parts = []
    i = 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["): depth += 1; cur += two; i += 2; continue
        if two in ("}}", "]]"): depth -= 1; cur += two; i += 2; continue
        if body[i] == "|" and depth == 0: parts.append(cur); cur = ""; i += 1; continue
        cur += body[i]; i += 1
    parts.append(cur)
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            out[k.strip().lower()] = v.strip()
    return out

def clean(v):
    v = re.sub(r"<ref[^>]*/>", " ", v, flags=re.I)
    v = re.sub(r"<ref[^>]*>.*?</ref>", " ", v, flags=re.I | re.S)
    v = re.sub(r"<!--.*?-->", " ", v, flags=re.S)
    v = re.sub(r"\{\{\s*(?:sfn|efn|cn|citation needed|refn)[^{}]*\}\}", " ", v, flags=re.I)
    v = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", v)       # [[link|text]] -> text
    v = re.sub(r"'''?", "", v)
    return v

SCORE = re.compile(r"(?:^|[\s,;])(?:([A-Za-z0-9 .+/\-]{1,20}?)\s*:\s*)?(\d{1,3}(?:\.\d{1,2})?)\s*(%|/\s*100)", re.M)

def scores_in(value):
    """[(platform abbreviation or None, score 0-100, raw)] from one MC/GR field."""
    out = []
    for line in re.split(r"<br\s*/?>|\n|\{\{\s*(?:br|nbsp)\s*\}\}", clean(value), flags=re.I):
        for m in SCORE.finditer(line):
            plat, num, unit = m.group(1), float(m.group(2)), m.group(3)
            if not 0 < num <= 100: continue
            raw = f"{m.group(2)}{'%' if unit == '%' else '/100'}"
            out.append(((plat or "").strip().lower() or None, round(num, 1), raw))
    return out

def platform_for(abbrev, game_platforms, names):
    """The game's own platform this abbreviation means, or None (never a platform the game isn't on)."""
    if not abbrev: return None
    words = PLATFORM_WORDS.get(abbrev.replace(".", "").strip())
    if not words: return None
    hits = []
    for q in game_platforms:
        n = (names.get(q) or "").lower()
        for rank, w in enumerate(words):
            if w in n:
                # "playstation" must not claim "playstation 2": prefer the closest name
                extra = len(n.replace(w, "", 1).strip())
                hits.append((rank, extra, q)); break
    hits.sort()
    return hits[0][2] if hits else None

def parse_scores(wikitext, game_platforms, names):
    body = review_box(wikitext)
    if not body: return []
    out, seen = [], set()
    for k, v in params(body).items():
        m = re.fullmatch(r"(mc|gr)(?:[_ ]?([a-z0-9]+))?", k)
        if not m or not v: continue
        field_plat = m.group(2)
        for plat, score, raw in scores_in(v):
            q = platform_for(plat or field_plat, game_platforms, names)
            key = (m.group(1), q)
            if key in seen: continue
            seen.add(key)
            rec = {"by": OUTLETS[m.group(1)], "score": score, "raw": raw, "src": "wikipedia"}
            if q: rec["platform"] = q
            out.append(rec)
    return out

# ---------- fetching ----------

def wikitexts(titles, fetch=None):
    """{title as asked: wikitext} for up to 50 titles, following redirects.
    Wikipedia sends the text of a batch of long articles in parts: a reply that stops early carries
    "continue", and the rest comes from asking again with it (without this, long articles came back empty)."""
    fetch = fetch or http
    base = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "redirects": "1",
            "titles": "|".join(titles), "format": "json", "formatversion": "2", "maxlag": "5"}
    back = {t: t for t in titles}
    text, cont = {}, {}
    for _ in range(60):
        d = fetch(API + "?" + urllib.parse.urlencode({**base, **cont}))
        if "error" in d:
            raise RuntimeError(d["error"])
        q = d.get("query", {})
        for r in q.get("normalized", []) + q.get("redirects", []):
            for orig, t in list(back.items()):
                if t == r["from"]: back[orig] = r["to"]
        for p in q.get("pages", []):
            revs = p.get("revisions") or []
            if revs and p["title"] not in text:
                text[p["title"]] = revs[0].get("slots", {}).get("main", {}).get("content", "")
        cont = d.get("continue") or {}
        if not cont: break
    return {orig: text.get(t, "") for orig, t in back.items()}

def main(out):
    names = json.load(open(f"{out}/entities.json", encoding="utf-8"))
    games = []
    with open(f"{out}/games.jsonl", encoding="utf-8") as fh:
        for line in fh:
            g = json.loads(line)
            if g.get("wiki"): games.append((g["id"], g["wiki"], g.get("platforms", [])))
    by_title = collections.defaultdict(list)
    for q, t, p in games: by_title[t].append((q, p))
    titles = sorted(by_title)
    result, stats = {}, collections.Counter()
    t0 = time.time()
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        for attempt in range(8):
            try:
                texts = wikitexts(chunk); break
            except Exception as e:
                time.sleep(min(120, 10 * (attempt + 1)))
        else:
            stats["batches failed"] += 1; continue
        for t in chunk:
            txt = texts.get(t, "")
            stats["articles"] += 1
            if not txt: stats["no text"] += 1
            if review_box(txt): stats["with a review box"] += 1
            for q, plats in by_title[t]:
                sc = parse_scores(txt, plats, names)
                if sc:
                    result[q] = sc; stats["games with a score"] += 1
                    for s in sc: stats["MC" if s["by"] == OUTLETS["mc"] else "GR"] += 1
        time.sleep(0.2)
        if i % 5000 == 0: print(f"{i:,}/{len(titles):,} articles, {time.time() - t0:.0f}s", flush=True)
    json.dump(result, open(f"{out}/wikipedia_scores.json", "w", encoding="utf-8"), separators=(",", ":"))
    lines = ["# Wikipedia review boxes", ""] + [f"- {k}: {v:,}" for k, v in stats.most_common()]
    open(f"{out}/wikipedia_report.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    if stats["articles"] and stats["batches failed"] > len(titles) / 50 / 4:
        raise SystemExit("too many Wikipedia batches failed")

if __name__ == "__main__":
    main(*sys.argv[1:])
