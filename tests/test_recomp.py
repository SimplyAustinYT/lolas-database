import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "build"))
import recomp

LOOKUP = {"n64": "n64", "nintendo64": "n64", "snes": "snes", "superfamicom": "snes"}
GAMES = [{"id": "Q1", "name": "Super Mario 64", "plat": ["n64"]},
         {"id": "Q2", "name": "Super Mario World", "plat": ["snes"]},
         {"id": "Q3", "name": "Doom", "plat": ["pc"]}]

def p(**k):
    base = {"type": "static-recomp", "platform": "N64", "title": "Super Mario 64 (Thing)", "repo": "a/thing",
            "url": "https://github.com/a/thing", "stars": 100, "release": "v1", "releases": 4,
            "release_url": "https://github.com/a/thing/releases/tag/v1", "release_date": "2026-12-01T00:00:00Z"}
    base.update(k); return base

def run(*projects):
    got, _ = recomp.match(list(projects), GAMES, LOOKUP)
    return got

def test_match_and_fields():
    got = run(p())
    e = got["Q1"][0]
    assert e == {"name": "Thing", "type": "static-recomp", "repo": "a/thing", "url": "https://github.com/a/thing",
                 "release": "v1", "release_url": "https://github.com/a/thing/releases/tag/v1",
                 "release_date": "2026-12-01", "stars": 100}

def test_left_out():
    assert not run(p(ai_flag=True))
    assert not run(p(type="tool"))
    assert not run(p(description="An N64 emulator"))
    assert not run(p(title="Super Mario 64 (sm64-psp)", repo="a/sm64-psp"))
    assert not run(p(description="Native PlayStation 5 port"))
    assert not run(p(platform="PC", title="Doom (x)"))
    assert not run(p(stars=2))
    assert not run(p(release=None, inactive=True))
    assert not run(p(type="decompilation", releases=1))      # decomp without its own builds
    assert run(p(type="decompilation", releases=10))
    assert run(p(release=None, stars=50))                     # in development

def test_released_first_and_unsafe_links_dropped():
    got = run(p(release=None, stars=9000, repo="b/wip", url="https://github.com/b/wip", title="Super Mario 64 (Wip)"),
              p(url="javascript:alert(1)", release_url="http://x"))
    first, second = got["Q1"]
    assert first["name"] == "Thing" and "release" in first
    assert first["url"] == "https://github.com/a/thing" and "release_url" not in first
    assert second["name"] == "Wip"

def test_bad_repo_name_dropped():
    got = run(p(repo="../../evil", url="https://github.com/a/thing"))
    assert "repo" not in got["Q1"][0]


def test_title_variants():
    assert recomp.split_title("Astro Bot (Astro Bot PC Port (AstroHybrid))") == ("Astro Bot", "Astro Bot PC Port (AstroHybrid)")
    assert recomp.split_title("Call of Duty: Black Ops (Wii) (WebGPU)") == ("Call of Duty: Black Ops", "WebGPU")
    v = recomp.title_variants("Pokémon Gold and Silver")
    assert ["Pokémon Gold", "Pokémon Silver"] in v
    assert recomp.title_variants("Jak and Daxter") == [["Jak and Daxter"]]      # no prefix: not split
    assert ["Super Mario World"] in recomp.title_variants("Super Mario World Recomp")

def test_pair_matches_both():
    games = GAMES + [{"id": "Q9", "name": "Super Mario World 2", "plat": ["snes"]}]
    got, _ = recomp.match([p(platform="SNES", title="Super Mario World / Super Mario World 2 (Both)")], games, LOOKUP)
    assert set(got) == {"Q2", "Q9"}


def test_not_ports_left_out():
    assert not run(p(title="Super Mario 64 (sm64-server)", repo="a/sm64-server"))
    assert not run(p(title="Super Mario 64 (Voxel (PS Vita))", repo="a/v"))
    assert not run(p(description="arcade -> 68k transcode"))

def test_edition_words_are_a_fallback():
    games = [{"id": "Q1", "name": "Paper Mario", "plat": ["n64"]}, {"id": "Q2", "name": "Bomberman", "plat": ["n64"]},
             {"id": "Q3", "name": "Bomberman 64", "plat": ["n64"]}]
    lk = {"n64": "n64"}
    got, _ = recomp.match([p(title="Paper Mario 64 (PaperBoat)")], games, lk)
    assert set(got) == {"Q1"}
    got, _ = recomp.match([p(title="Bomberman 64 (B64)")], games, lk)
    assert set(got) == {"Q3"}             # the full title wins; '64' is not stripped when it matched
