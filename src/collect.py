"""Collecte de parties classées TFT (Challenger / Grandmaster / Master) dans SQLite.

Reprise automatique : relancer la commande continue là où elle s'était arrêtée
(joueurs déjà lus, parties déjà en base et file d'attente sont conservés).

    python -m src.collect --max-matches 1000
    python -m src.collect --max-matches 1000 --since 2026-12-10   # patch courant

Cible : parties classées du set le plus récent (``tft_set_number``), jouées
après ``--since`` si fourni. L'API ne donne plus le numéro de patch depuis le
Set 19 : il est déduit ensuite des dates (voir ``db.assign_patches``).
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from tqdm import tqdm

from src.db import DEFAULT_DB, ROOT, assign_patches, connect, insert_match
from src.riot_client import InvalidKeyError, RiotAPIError, RiotClient

RANKED_QUEUE_ID = 1100
log = logging.getLogger("collect")


class Target:
    """Ce qui compte pour l'objectif : set (auto = le plus récent vu) et date minimale."""

    def __init__(self, set_number: int | None = None, since_ms: int = 0, auto: bool = True):
        self.set_number = set_number
        self.since_ms = since_ms
        self.auto = auto

    def observe(self, info: dict) -> bool:
        """Met à jour le set auto ; renvoie True si le set cible a changé."""
        s = info.get("tft_set_number")
        if self.auto and s is not None and (self.set_number is None or s > self.set_number):
            self.set_number = s
            return True
        return False

    def count(self, conn: sqlite3.Connection) -> int:
        if self.set_number is None:
            return 0
        return conn.execute(
            "SELECT COUNT(*) FROM matches WHERE queue_id=? AND set_number=? AND game_datetime>=?",
            (RANKED_QUEUE_ID, self.set_number, self.since_ms),
        ).fetchone()[0]

    def label(self) -> str:
        return f"set {self.set_number if self.set_number is not None else '?'}"


def latest_set(conn: sqlite3.Connection) -> int | None:
    return conn.execute(
        "SELECT MAX(set_number) FROM matches WHERE queue_id=?", (RANKED_QUEUE_ID,)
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


def download_pending(client, conn: sqlite3.Connection, bar: tqdm, target: Target) -> None:
    """Télécharge la file 'pending' jusqu'à atteindre l'objectif."""
    pending = [r[0] for r in conn.execute("SELECT match_id FROM match_queue WHERE status='pending'")]
    for match_id in pending:
        if bar.n >= bar.total:
            return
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
        # on garde aussi les parties classées hors cible (anciens patchs) :
        # utiles pour les « anciennes compos » ; seule la cible compte pour l'arrêt
        insert_match(conn, data)
        if target.observe(info):
            bar.set_description(target.label())
        bar.n = target.count(conn)
        bar.set_postfix(req=client.n_requests, r429=client.n_429)
        bar.refresh()


def _set_status(conn: sqlite3.Connection, match_id: str, status: str, reason: str | None = None):
    with conn:
        conn.execute(
            "UPDATE match_queue SET status=?, reason=?, updated_at=datetime('now') WHERE match_id=?",
            (status, reason, match_id),
        )


def run(args: argparse.Namespace) -> int:
    conn = connect(args.db)
    since_ms = 0
    if args.since:
        since_ms = int(datetime.fromisoformat(args.since).replace(tzinfo=timezone.utc).timestamp() * 1000)
    auto = args.set == "auto"
    target = Target(latest_set(conn) if auto else int(args.set), since_ms, auto)

    with RiotClient(platform=args.platform, region=args.region) as client:
        n_players = conn.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        if n_players == 0 or args.refresh_players:
            n_players = fetch_players(client, conn, args.tiers)
        log.info("%d joueurs en base", n_players)

        bar = tqdm(total=args.max_matches, initial=target.count(conn), desc=target.label(), unit="partie")
        download_pending(client, conn, bar, target)  # d'abord la file existante (reprise)

        players = [
            r[0]
            for r in conn.execute(
                "SELECT puuid FROM players WHERE ids_fetched_at IS NULL ORDER BY league_points DESC"
            )
        ]
        for puuid in players:
            if bar.n >= args.max_matches:
                break
            enqueue_ids(client, conn, puuid, args.per_player)
            download_pending(client, conn, bar, target)
        bar.close()

        n_patch = assign_patches(conn)
        total = target.count(conn)
        log.info(
            "Terminé : %d parties classées (%s) | %d requêtes, %d erreurs 429 | %d patchs attribués",
            total, target.label(), client.n_requests, client.n_429, n_patch,
        )
        if total < args.max_matches:
            log.info("Objectif non atteint : relance avec --refresh-players ou un --per-player plus grand")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-matches", type=int, default=1000, help="parties cibles à atteindre")
    ap.add_argument("--per-player", type=int, default=20, help="IDs de parties lus par joueur")
    ap.add_argument("--set", default="auto", help="numéro de set ; 'auto' = le plus récent observé")
    ap.add_argument("--since", help="ne compter que les parties après cette date (AAAA-MM-JJ, UTC)")
    ap.add_argument("--tiers", nargs="+", default=["challenger", "grandmaster", "master"])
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
