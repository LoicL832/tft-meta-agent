"""Collecte de parties classées TFT (Challenger / Grandmaster) dans SQLite.

Reprise automatique : relancer la commande continue là où elle s'était arrêtée
(joueurs déjà lus, parties déjà en base et file d'attente sont conservés).

    python -m src.collect --max-matches 1000
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

from tqdm import tqdm

from src.db import DEFAULT_DB, ROOT, connect, insert_match, parse_patch
from src.riot_client import InvalidKeyError, RiotAPIError, RiotClient

RANKED_QUEUE_ID = 1100
log = logging.getLogger("collect")


def _patch_key(p: str) -> tuple[int, ...]:
    return tuple(int(x) for x in p.split("."))


def current_patch(conn: sqlite3.Connection) -> str | None:
    patches = [
        r[0]
        for r in conn.execute(
            "SELECT DISTINCT patch FROM matches WHERE queue_id=? AND patch IS NOT NULL",
            (RANKED_QUEUE_ID,),
        )
    ]
    return max(patches, key=_patch_key) if patches else None


def count_target(conn: sqlite3.Connection, patch: str | None) -> int:
    if patch is None:
        return 0
    return conn.execute(
        "SELECT COUNT(*) FROM matches WHERE patch=? AND queue_id=?", (patch, RANKED_QUEUE_ID)
    ).fetchone()[0]


def fetch_players(client: RiotClient, conn: sqlite3.Connection, tiers: list[str]) -> int:
    n = 0
    for tier in tiers:
        league = client.league(tier)
        if not league:
            continue
        rows = [
            (e["puuid"], tier.upper(), e.get("leaguePoints"))
            for e in league.get("entries", [])
            if e.get("puuid")
        ]
        with conn:
            conn.executemany(
                "INSERT INTO players(puuid, tier, league_points) VALUES (?,?,?) "
                "ON CONFLICT(puuid) DO UPDATE SET tier=excluded.tier, "
                "league_points=excluded.league_points",
                rows,
            )
        log.info("%s : %d joueurs", tier, len(rows))
        n += len(rows)
    return n


def enqueue_ids(client: RiotClient, conn: sqlite3.Connection, puuid: str, count: int) -> int:
    ids = client.match_ids(puuid, count=count)
    with conn:
        cur = conn.executemany(
            "INSERT OR IGNORE INTO match_queue(match_id) VALUES (?)", [(i,) for i in ids]
        )
        conn.execute("UPDATE players SET ids_fetched_at=datetime('now') WHERE puuid=?", (puuid,))
    return cur.rowcount


def download_pending(client: RiotClient, conn: sqlite3.Connection, bar: tqdm, patch_arg: str) -> str | None:
    """Télécharge toute la file 'pending'. Renvoie le patch cible (déduit si 'auto')."""
    pending = [r[0] for r in conn.execute("SELECT match_id FROM match_queue WHERE status='pending'")]
    patch = patch_arg if patch_arg != "auto" else current_patch(conn)
    for match_id in pending:
        if conn.execute("SELECT 1 FROM matches WHERE match_id=?", (match_id,)).fetchone():
            _set_status(conn, match_id, "done")
            continue
        try:
            data = client.match(match_id)
        except InvalidKeyError:
            raise
        except RiotAPIError as exc:
            log.warning("%s : %s", match_id, exc)
            _set_status(conn, match_id, "error", str(exc)[:200])
            continue
        if data is None:
            _set_status(conn, match_id, "skipped", "404")
            continue
        info = data.get("info", {})
        if info.get("queue_id") != RANKED_QUEUE_ID:
            _set_status(conn, match_id, "skipped", f"queue {info.get('queue_id')}")
            continue
        # on garde aussi les parties classées des patchs précédents (utile pour les
        # « anciennes compos ») ; seule la cible compte pour l'arrêt
        insert_match(conn, data)
        if patch_arg == "auto":
            p = parse_patch(info.get("game_version"))
            if p and (patch is None or _patch_key(p) > _patch_key(patch)):
                patch = p
                bar.set_description(f"patch {patch}")
        bar.n = count_target(conn, patch)
        bar.set_postfix(req=client.n_requests, r429=client.n_429)
        bar.refresh()
        if bar.n >= bar.total:
            break
    return patch


def _set_status(conn: sqlite3.Connection, match_id: str, status: str, reason: str | None = None):
    with conn:
        conn.execute(
            "UPDATE match_queue SET status=?, reason=?, updated_at=datetime('now') WHERE match_id=?",
            (status, reason, match_id),
        )


def run(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    with RiotClient(platform=args.platform, region=args.region) as client:
        n_players = conn.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        if n_players == 0 or args.refresh_players:
            n_players = fetch_players(client, conn, args.tiers)
        log.info("%d joueurs en base", n_players)

        patch = args.patch if args.patch != "auto" else current_patch(conn)
        bar = tqdm(total=args.max_matches, initial=count_target(conn, patch),
                   desc=f"patch {patch or '?'}", unit="partie")
        # on finit d'abord la file existante (reprise après interruption)
        patch = download_pending(client, conn, bar, args.patch)

        players = [
            r[0]
            for r in conn.execute(
                "SELECT puuid FROM players WHERE ids_fetched_at IS NULL "
                "ORDER BY league_points DESC"
            )
        ]
        for puuid in players:
            if bar.n >= args.max_matches:
                break
            enqueue_ids(client, conn, puuid, args.per_player)
            patch = download_pending(client, conn, bar, args.patch)
        bar.close()

        total = count_target(conn, patch)
        log.info(
            "Terminé : %d parties classées du patch %s | %d requêtes, %d erreurs 429",
            total, patch, client.n_requests, client.n_429,
        )
        if total < args.max_matches:
            log.info("Objectif non atteint : relance avec --refresh-players ou plus de --per-player")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-matches", type=int, default=1000, help="parties du patch cible à atteindre")
    ap.add_argument("--per-player", type=int, default=20, help="IDs de parties lus par joueur")
    ap.add_argument("--patch", default="auto", help="ex. 16.3 ; 'auto' = le plus récent observé")
    ap.add_argument("--tiers", nargs="+", default=["challenger", "grandmaster"])
    ap.add_argument("--platform", default="euw1")
    ap.add_argument("--region", default="europe")
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--refresh-players", action="store_true", help="relire les ligues")
    args = ap.parse_args(argv)

    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(ROOT / "logs" / "collect.log"), logging.StreamHandler()],
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    try:
        return run(args)
    except InvalidKeyError as exc:
        log.error("%s", exc)
        return 2
    except KeyboardInterrupt:
        log.info("Interrompu : relance la même commande pour reprendre.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
