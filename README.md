# TFT Meta Agent

Agent LLM **local** qui identifie le style de jeu d'un joueur de Teamfight Tactics (reroll / fast 8, carry AP / AD…) et lui recommande la compo méta actuelle qui se joue de la même façon. Les recommandations s'appuient sur des statistiques réelles et sur les patch notes.

> Projet en cours. État actuel : **collecte des données** (API Riot → SQLite).

## Installation

```bash
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
cp .env.example .env   # puis colle ta clé Riot dans .env
```

La clé de développement Riot se génère sur [developer.riotgames.com](https://developer.riotgames.com) et **expire toutes les 24 h**. Une erreur 401 ou 403 veut presque toujours dire qu'il faut la régénérer.

## Collecte

```bash
.venv/bin/python -m src.collect --max-matches 1000
```

- Joueurs Challenger, Grandmaster et Master (EUW), puis leurs dernières parties classées.
- Les quotas de la clé sont lus dans les en-têtes de réponse. Les erreurs 429 sont gérées avec `Retry-After`.
- **Reprise** : relancer la même commande reprend là où elle s'est arrêtée, sans retélécharger.
- La cible est le set le plus récent (`--set`), éventuellement limitée à une date (`--since AAAA-MM-JJ`).

### Patchs

Depuis le Set 19, l'API ne donne plus le numéro de patch (`game_version` vaut `TFT Unreal Version ?.?.?.?`). Le patch est donc déduit de la date de la partie, à partir de `data/patches.json` :

```json
{ "19.1": "2026-12-03", "19.2": "2026-12-17" }
```

Il est recalculé à chaque fin de collecte, ou à la main avec `src.db.assign_patches`.

## Données

SQLite dans `data/tft.db` (non versionné) :

| table | contenu |
|---|---|
| `players` | joueurs collectés (ligue, LP) |
| `matches` | une ligne par partie : date, set, patch, réponse brute compressée |
| `participants` | placement, niveau, or restant… (8 par partie) |
| `units` | unités de chaque compo : étoiles, rareté, objets |
| `traits` | traits actifs de chaque compo |
| `match_queue` | file d'attente de la collecte (reprise) |

## Tests

```bash
.venv/bin/python -m pytest -q
```

## Mentions

TFT Meta Agent n'est pas approuvé par Riot Games et ne reflète pas les opinions de Riot Games ni de quiconque officiellement impliqué dans la production ou la gestion des propriétés Riot Games. Riot Games et toutes les propriétés associées sont des marques commerciales ou des marques déposées de Riot Games, Inc. Projet personnel, non commercial.
