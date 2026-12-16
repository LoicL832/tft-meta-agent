# TFT Meta Agent

Agent LLM **local** qui identifie le style de jeu d'un joueur de Teamfight Tactics (reroll / fast 8, carry AP / AD…) et lui recommande la compo méta actuelle qui se joue de la même façon. Les recommandations s'appuient sur des statistiques réelles et sur les patch notes.

> Projet en cours : collecte, tier list, agent et démo sont en place ; l'évaluation et la documentation finale arrivent.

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

## Démo

Prérequis : [Ollama](https://ollama.com) lancé, avec les modèles de l'agent et des embeddings.

```bash
ollama pull qwen3:30b-a3b-instruct-2507-q4_K_M
ollama pull bge-m3
.venv/bin/python -m src.rag build     # index des patch notes (data/patch_notes/*.md)
.venv/bin/streamlit run app.py
```

La démo est un chat. On y écrit librement son Riot ID (clé Riot nécessaire), la compo qu'on joue d'habitude (`Annie*3, Zac, Taric`), une envie (« je veux essayer de l'AD ») ou une question sur le patch, et on peut enchaîner les questions. Sous chaque réponse, une ligne indique si les chiffres et les citations ont passé les contrôles ; le volet « Détails » montre les outils appelés, les compos proposées avec l'intervalle de confiance de leur top 4, et les passages des patch notes lus.

En ligne de commande :

```bash
.venv/bin/python -m src.agent "Je joue reroll Annie, quelle compo me conseilles-tu ?" -v
```

Le modèle se change avec la variable `TFT_AGENT_MODEL`. Les patch notes ne sont pas dans le dépôt (textes de Riot Games) : copie-les à la main depuis le site officiel dans `data/patch_notes/<patch>.md`.

## Tests

```bash
.venv/bin/python -m pytest -q
```

## Mentions

TFT Meta Agent n'est pas approuvé par Riot Games et ne reflète pas les opinions de Riot Games ni de quiconque officiellement impliqué dans la production ou la gestion des propriétés Riot Games. Riot Games et toutes les propriétés associées sont des marques commerciales ou des marques déposées de Riot Games, Inc. Projet personnel, non commercial.
