"""Schéma SQLite et insertion des parties TFT."""

from __future__ import annotations

import json
import re
import sqlite3
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "tft.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS players (
    puuid           TEXT PRIMARY KEY,
    tier            TEXT,
    league_points   INTEGER,
    fetched_at      TEXT DEFAULT (datetime('now')),
    ids_fetched_at  TEXT              -- NULL tant que son historique n'a pas été lu
);

-- file d'attente : permet de reprendre la collecte après une interruption
CREATE TABLE IF NOT EXISTS match_queue (
    match_id    TEXT PRIMARY KEY,
    status      TEXT NOT NULL DEFAULT 'pending',  -- pending | done | skipped | error
    reason      TEXT,
    updated_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS matches (
    match_id       TEXT PRIMARY KEY,
    patch          TEXT,
    game_version   TEXT,
    game_datetime  INTEGER,   -- ms epoch
    game_length    REAL,
    queue_id       INTEGER,
    set_number     INTEGER,
    raw_json       BLOB       -- réponse complète, compressée (zlib)
);

CREATE TABLE IF NOT EXISTS participants (
    match_id       TEXT NOT NULL REFERENCES matches(match_id),
    puuid          TEXT NOT NULL,
    placement      INTEGER,
    level          INTEGER,
    gold_left      INTEGER,
    last_round     INTEGER,
    augments_json  TEXT,
    PRIMARY KEY (match_id, puuid)
);

CREATE TABLE IF NOT EXISTS units (
    match_id      TEXT NOT NULL,
    puuid         TEXT NOT NULL,
    character_id  TEXT NOT NULL,
    tier          INTEGER,     -- étoiles
    rarity        INTEGER,     -- brut Riot ; converti en coût avec les données statiques
    items_json    TEXT
);

CREATE TABLE IF NOT EXISTS traits (
    match_id      TEXT NOT NULL,
    puuid         TEXT NOT NULL,
    trait_name    TEXT NOT NULL,
    num_units     INTEGER,
    style         INTEGER,
    tier_current  INTEGER,
    tier_total    INTEGER
);

CREATE INDEX IF NOT EXISTS idx_matches_patch   ON matches(patch);
CREATE INDEX IF NOT EXISTS idx_units_mp        ON units(match_id, puuid);
CREATE INDEX IF NOT EXISTS idx_units_char      ON units(character_id);
CREATE INDEX IF NOT EXISTS idx_traits_mp       ON traits(match_id, puuid);
CREATE INDEX IF NOT EXISTS idx_traits_name     ON traits(trait_name);
CREATE INDEX IF NOT EXISTS idx_queue_status    ON match_queue(status);
"""

_PATCH_RE = re.compile(r"<Releases/(\d+\.\d+)>")
_VERSION_RE = re.compile(r"Version (\d+)\.(\d+)")


def connect(path: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


def parse_patch(game_version: str | None) -> str | None:
    """'Linux Version 16.3.712.1234 (...) [PUBLIC] <Releases/16.3>' -> '16.3'."""
    if not game_version:
        return None
    m = _PATCH_RE.search(game_version) or _VERSION_RE.search(game_version)
    if not m:
        return None
    return m.group(1) if m.re is _PATCH_RE else f"{m.group(1)}.{m.group(2)}"


def insert_match(conn: sqlite3.Connection, data: dict) -> str:
    """Insère une partie complète (une transaction). Idempotent : une partie déjà là est ignorée."""
    match_id = data["metadata"]["match_id"]
    info = data["info"]
    if conn.execute("SELECT 1 FROM matches WHERE match_id=?", (match_id,)).fetchone():
        return match_id
    with conn:
        conn.execute(
            "INSERT INTO matches VALUES (?,?,?,?,?,?,?,?)",
            (
                match_id,
                parse_patch(info.get("game_version")),
                info.get("game_version"),
                info.get("game_datetime"),
                info.get("game_length"),
                info.get("queue_id"),
                info.get("tft_set_number"),
                zlib.compress(json.dumps(data, separators=(",", ":")).encode()),
            ),
        )
        for p in info.get("participants", []):
            puuid = p.get("puuid")
            conn.execute(
                "INSERT INTO participants VALUES (?,?,?,?,?,?,?)",
                (
                    match_id,
                    puuid,
                    p.get("placement"),
                    p.get("level"),
                    p.get("gold_left"),
                    p.get("last_round"),
                    json.dumps(p["augments"]) if "augments" in p else None,
                ),
            )
            conn.executemany(
                "INSERT INTO units VALUES (?,?,?,?,?,?)",
                [
                    (
                        match_id,
                        puuid,
                        u.get("character_id"),
                        u.get("tier"),
                        u.get("rarity"),
                        json.dumps(u.get("itemNames", [])),
                    )
                    for u in p.get("units", [])
                ],
            )
            conn.executemany(
                "INSERT INTO traits VALUES (?,?,?,?,?,?,?)",
                [
                    (
                        match_id,
                        puuid,
                        t.get("name"),
                        t.get("num_units"),
                        t.get("style"),
                        t.get("tier_current"),
                        t.get("tier_total"),
                    )
                    for t in p.get("traits", [])
                ],
            )
        conn.execute(
            "INSERT INTO match_queue(match_id, status) VALUES (?, 'done') "
            "ON CONFLICT(match_id) DO UPDATE SET status='done', updated_at=datetime('now')",
            (match_id,),
        )
    return match_id


def assign_patches(conn: sqlite3.Connection, patches_file: Path | str = ROOT / "data" / "patches.json") -> int:
    """Remplit matches.patch à partir des dates de sortie des patchs.

    Depuis le Set 19, ``game_version`` ne contient plus le numéro de patch
    (« TFT Unreal Version ?.?.?.? ») : on le déduit de ``game_datetime``.
    Format du fichier : {"19.1": "2026-12-03", "19.2": "2026-12-17", ...}
    (date de mise en ligne sur EUW, heure ignorée).
    """
    patches_file = Path(patches_file)
    if not patches_file.exists():
        return 0
    from datetime import datetime, timezone

    starts = sorted(
        (int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp() * 1000), p)
        for p, d in json.loads(patches_file.read_text()).items()
    )
    n = 0
    with conn:
        for i, (start, patch) in enumerate(starts):
            end = starts[i + 1][0] if i + 1 < len(starts) else 2**62
            n += conn.execute(
                "UPDATE matches SET patch=? WHERE game_datetime>=? AND game_datetime<? "
                "AND (patch IS NULL OR patch<>?)",
                (patch, start, end, patch),
            ).rowcount
    return n


PATCHES_FILE = ROOT / "data" / "patches.json"


def patch_starts(patches_file: Path | str = PATCHES_FILE) -> list[tuple[int, str]]:
    """[(début en ms UTC, patch), ...] triés, d'après data/patches.json (vide s'il manque)."""
    from datetime import datetime, timezone

    patches_file = Path(patches_file)
    if not patches_file.exists():
        return []
    return sorted((int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp() * 1000), p)
                  for p, d in json.loads(patches_file.read_text()).items())


RELEASE_DAY_MS = 24 * 3600 * 1000


def patch_of(ts_ms: int | None, starts: list[tuple[int, str]], skip_release_day: bool = False) -> str | None:
    """Patch en ligne à un instant (ms UTC). Avec skip_release_day, une partie jouée le jour de sortie
    d'un patch renvoie None : l'heure de mise à jour n'est pas connue, ce jour mélange les deux patchs."""
    cur, cur_start = None, None
    for start, patch in starts:
        if ts_ms is not None and ts_ms >= start:
            cur, cur_start = patch, start
    if skip_release_day and cur_start is not None and ts_ms - cur_start < RELEASE_DAY_MS and cur != starts[0][1]:
        return None
    return cur


def load_raw(conn: sqlite3.Connection, match_id: str) -> dict | None:
    row = conn.execute("SELECT raw_json FROM matches WHERE match_id=?", (match_id,)).fetchone()
    return json.loads(zlib.decompress(row[0])) if row else None
