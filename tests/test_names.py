# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "matching"))
from names import parse, key, keys, similarity

def test_no_intro_article_moved():
    assert parse("Punisher, The (USA).zip")["title"] == "The Punisher"
    assert key("Punisher, The (USA)") == key("The Punisher") == "punisher"

def test_article_with_subtitle():
    assert parse("Legend of Zelda, The - A Link to the Past (USA)")["title"] == \
        "The Legend of Zelda - A Link to the Past"

def test_launchbox_vs_nointro_vs_emumovies():
    lb = "Castlevania: Symphony of the Night"
    ni = "Castlevania - Symphony of the Night (USA) (En,Fr)"
    em = "Castlevania - Symphony of the Night (USA)"
    assert key(lb) == key(ni) == key(em)

def test_tags_parsed():
    p = parse("Final Fantasy VII (Europe) (Disc 2) (Rev 1)")
    assert p["regions"] == ["Europe"] and p["disc"] == 2 and p["revision"] == "1"
    assert parse("Famicom Detective Club Part II (Japan) [T-En by Demiforce v1.00]")["translated"]
    assert "proto" in parse("Star Fox 2 (Japan) (Proto)")["flags"]

def test_goodtools_regions():
    assert parse("Sonic the Hedgehog (U) [!]")["regions"] == ["USA"]

def test_numerals():
    assert key("Final Fantasy VII") == key("Final Fantasy 7")
    assert key("Rocky Part Two") == key("Rocky Part 2")
    assert key("I, Robot").startswith("i ")        # leading I stays a word

def test_punctuation_and_accents():
    assert key("Pokémon Red") == key("Pokemon Red")
    assert key("Ratchet & Clank") == key("Ratchet and Clank")
    assert key("Assassin's Creed") == key("Assassins Creed")

def test_main_title_and_squash_keys():
    ks = keys("Mega Man X - Command Mission")
    assert "main:mega man x" in ks and "sq:megamanxcommandmission" in ks
    assert "sq:megaman" in keys("Megaman") or key("Megaman") == "megaman"

def test_similarity_blocks_wrong_sequel():
    assert similarity("Street Fighter II", "Street Fighter III") == 0
    assert similarity("Street Fighter II Turbo", "Street Fighter II") > 0.7

def test_extensions_stripped():
    assert parse("Spider-Man 2 (USA, Europe).gba")["title"] == "Spider-Man 2"
    assert parse("Spider-Man 2 (USA, Europe).gba")["regions"] == ["USA", "Europe"]

def test_letter_x_is_not_ten():
    assert key("Mega Man X") == "mega man x"
    assert "num:final fantasy 10" in keys("Final Fantasy X")
    assert key("Final Fantasy 10") == "final fantasy 10"

def test_foreign_words_not_stripped():
    assert key("Die Hard") == "die hard"
    assert key("La-Mulana") == "la mulana"

def test_square_bracket_b_is_not_brazil():
    p = parse("Sonic the Hedgehog (U) [b]")
    assert p["regions"] == ["USA"]
