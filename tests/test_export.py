# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import export_library as ex

XML = """<?xml version="1.0"?><LaunchBox>
<Game><Title>Dota 2</Title><Platform>Steam</Platform><ApplicationPath>steam://rungameid/570</ApplicationPath>
<WikipediaURL>https://en.wikipedia.org/wiki/Dota_2</WikipediaURL><ReleaseDate>2013-07-09T00:00:00</ReleaseDate></Game>
<Game><Title>Super Dodge Ball</Title><Platform>Arcade</Platform><ApplicationPath>\\\\srv\\roms\\sdodgeb.zip</ApplicationPath></Game>
<Game><Title>Secret Path</Title><Platform>Arcade</Platform><ApplicationPath>C:\\Users\\Me\\Roms\\Not A Set Name.zip</ApplicationPath></Game>
</LaunchBox>"""

def test_export(tmp_path):
    (tmp_path / "Steam.xml").write_text(XML.replace("Arcade", "Steam"))
    (tmp_path / "Arcade.xml").write_text(XML)
    out = ex.export(str(tmp_path))
    steam = [g for g in out if g["platform"] == "Steam"][0]
    assert steam["steam"] == 570 and steam["wiki"] == "Dota 2" and steam["year"] == "2013"
    arc = [g for g in out if g["platform"] == "Arcade" and g["title"] == "Super Dodge Ball"][0]
    assert arc["mame"] == "sdodgeb"
    assert all("Users" not in str(g) for g in out)   # no file paths leak
