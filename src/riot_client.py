"""Client minimal pour l'API Riot TFT : quotas, retries, erreurs explicites.

Routage :
- plateforme (ex. ``euw1``) : ligues ;
- région (ex. ``europe``) : historique et détail des parties.

Les quotas de la clé sont lus dans les en-têtes ``X-App-Rate-Limit`` /
``X-Method-Rate-Limit`` dès la première réponse ; avant cela on applique
les valeurs par défaut d'une clé de développement.
"""

from __future__ import annotations

import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

import httpx
from dotenv import load_dotenv

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LIMITS = "20:1,100:120"  # clé dev : 20 req/s et 100 req/2 min


class RiotAPIError(RuntimeError):
    pass


class InvalidKeyError(RiotAPIError):
    """401/403 : clé absente, expirée (24 h) ou invalide."""


def _parse_limits(header: str | None) -> list[tuple[int, int]]:
    """'20:1,100:120' -> [(20, 1), (100, 120)] (requêtes, fenêtre en secondes)."""
    if not header:
        return []
    out = []
    for part in header.split(","):
        n, w = part.split(":")
        out.append((int(n), int(w)))
    return out


class RateLimiter:
    """Fenêtres glissantes : on n'envoie une requête que si chaque fenêtre a de la place."""

    def __init__(self, limits: list[tuple[int, int]], margin: float = 0.9):
        self.margin = margin
        self.set_limits(limits)
        self.calls: deque[float] = deque()

    def set_limits(self, limits: list[tuple[int, int]]) -> None:
        # marge de sécurité : on vise 90 % du quota
        self.limits = [(max(1, int(n * self.margin)), w) for n, w in limits]

    def wait(self) -> None:
        while True:
            now = time.monotonic()
            longest = max(w for _, w in self.limits)
            while self.calls and now - self.calls[0] > longest:
                self.calls.popleft()
            sleep_for = 0.0
            for n, w in self.limits:
                recent = [t for t in self.calls if now - t < w]
                if len(recent) >= n:
                    sleep_for = max(sleep_for, w - (now - recent[0]) + 0.05)
            if sleep_for <= 0:
                self.calls.append(now)
                return
            time.sleep(sleep_for)


class RiotClient:
    def __init__(
        self,
        api_key: str | None = None,
        platform: str = "euw1",
        region: str = "europe",
        max_retries: int = 5,
        timeout: float = 20.0,
    ):
        if api_key is None:
            load_dotenv(ROOT / ".env")
            api_key = os.environ.get("RIOT_API_KEY", "").strip()
        if not api_key:
            raise InvalidKeyError("RIOT_API_KEY absente : renseigne-la dans .env")
        self.platform = platform
        self.region = region
        self.max_retries = max_retries
        self._http = httpx.Client(headers={"X-Riot-Token": api_key}, timeout=timeout)
        self._app_limiter = RateLimiter(_parse_limits(DEFAULT_LIMITS))
        # un limiteur par méthode (endpoint), créé à la première réponse
        self._method_limiters: dict[str, RateLimiter] = {}
        self._limits_synced = False
        self.n_requests = 0
        self.n_429 = 0
        self.by_method: dict[str, int] = defaultdict(int)

    # --- bas niveau -----------------------------------------------------
    def _get(self, host: str, path: str, method_key: str, params: dict | None = None):
        url = f"https://{host}.api.riotgames.com{path}"
        for attempt in range(self.max_retries + 1):
            self._app_limiter.wait()
            if method_key in self._method_limiters:
                self._method_limiters[method_key].wait()
            try:
                r = self._http.get(url, params=params)
            except httpx.TransportError as exc:
                delay = min(60, 2**attempt)
                log.warning("Erreur réseau (%s), nouvel essai dans %ss", exc, delay)
                time.sleep(delay)
                continue
            self.n_requests += 1
            self.by_method[method_key] += 1
            self._sync_limits(r, method_key)

            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 403):
                raise InvalidKeyError(
                    f"{r.status_code} sur {path} : clé expirée ou invalide "
                    "(régénère-la sur developer.riotgames.com et mets à jour .env)"
                )
            if r.status_code == 404:
                return None
            if r.status_code == 429:
                self.n_429 += 1
                delay = float(r.headers.get("Retry-After", 2**attempt))
                log.warning("429 (%s), pause de %.0fs", r.headers.get("X-Rate-Limit-Type"), delay)
                time.sleep(delay)
                continue
            if r.status_code >= 500:
                delay = min(60, 2**attempt)
                log.warning("%s sur %s, nouvel essai dans %ss", r.status_code, path, delay)
                time.sleep(delay)
                continue
            raise RiotAPIError(f"{r.status_code} sur {path} : {r.text[:200]}")
        raise RiotAPIError(f"Abandon après {self.max_retries} essais : {path}")

    def _sync_limits(self, r: httpx.Response, method_key: str) -> None:
        app = _parse_limits(r.headers.get("X-App-Rate-Limit"))
        if app and not self._limits_synced:
            self._app_limiter.set_limits(app)
            self._limits_synced = True
            log.info("Quotas de l'application : %s", r.headers.get("X-App-Rate-Limit"))
        meth = _parse_limits(r.headers.get("X-Method-Rate-Limit"))
        if meth and method_key not in self._method_limiters:
            self._method_limiters[method_key] = RateLimiter(meth)
            log.info("Quotas %s : %s", method_key, r.headers.get("X-Method-Rate-Limit"))

    # --- endpoints TFT --------------------------------------------------
    def league(self, tier: str) -> dict:
        """tier : 'challenger', 'grandmaster' ou 'master'."""
        return self._get(
            self.platform, f"/tft/league/v1/{tier}", f"league-{tier}", {"queue": "RANKED_TFT"}
        )

    def match_ids(self, puuid: str, count: int = 20, start: int = 0) -> list[str]:
        return (
            self._get(
                self.region,
                f"/tft/match/v1/matches/by-puuid/{puuid}/ids",
                "match-ids",
                {"count": count, "start": start},
            )
            or []
        )

    def match(self, match_id: str) -> dict | None:
        return self._get(self.region, f"/tft/match/v1/matches/{match_id}", "match")

    def close(self) -> None:
        self._http.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
