# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 SimplyAustinYT. See LICENSE, NOTICE.md and CREDITS.md.
"""Reads the LOLAS database file (lolas-db.jsonl.gz) into one dict, games in db["games"]. See FORMAT.md.

    from tools.read_db import read_db
    db = read_db("lolas-db.jsonl.gz")
"""
import gzip, json


def read_db(path):
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        db = json.loads(fh.readline())
        db["games"] = [json.loads(line) for line in fh if line.strip()]
    return db
