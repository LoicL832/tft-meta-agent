# TFT Meta Agent

Agent LLM **local** qui identifie le style de jeu d'un joueur de Teamfight Tactics (reroll, fast 8 ou fast 9 ; carry AP, AD ou hybride) et lui recommande les compos de la méta actuelle qui se jouent de la même façon. Chaque recommandation s'appuie sur des statistiques calculées sur de vraies parties classées et sur le texte des patch notes, et le code vérifie que l'agent n'invente ni chiffre ni citation.

![Démo : une question sur une compo reroll Annie, l'agent répond avec les compos proches, leurs chiffres et les changements du patch 19.2](docs/demo.gif)

*Démo réelle, sans montage autre que l'attente accélérée 10 fois (la réponse a pris 62,6 s, dont 2 réécritures demandées par les contrôles).*

Tout tourne sur un Mac M1 Max (32 Go) : Qwen3 30B-A3B via Ollama, embeddings bge-m3, SQLite, Streamlit. Aucune API payante.

## Résultats

| | |
|---|---|
| Données | 6 218 parties Challenger à Master (EUW), patchs 19.1 et 19.2, soit 49 730 compos |
| Fiabilité de l'agent | **19/20** questions de référence justes, **0** chiffre non vérifié (Qwen3 30B-A3B, 3,3 s de médiane) ; 18/20 pour Qwen3 14B |
| Style détecté | **90 %** de stratégies et **90 %** de types de carry justes sur 10 plateaux de contrôle annotés à la main (80 % les deux) |
| Tier list | **7 de nos 10 meilleures compos sont en tier S ou A chez Blitz** (patch 19.2, comparaison faite à la main) |

Détail, méthode et commandes pour reproduire : [eval/results.md](eval/results.md).

## Comment ça marche

```mermaid
flowchart LR
    riot[API Riot] --> collect[Collecte<br/>src/collect.py] --> db[(SQLite)]
    db --> features[Style de chaque compo<br/>src/features.py] --> tierlist[Tier list par patch<br/>src/tierlist.py]
    notes[Patch notes<br/>copiées à la main] --> rag[Index RAG<br/>src/rag.py]
    user[Joueur] --> app[Chat Streamlit<br/>app.py] --> agent[Agent Qwen3 30B-A3B<br/>src/agent.py]
    agent <--> tools[7 outils<br/>src/tools.py]
    tools --> tierlist
    tools --> rag
    tools -->|historique d'un Riot ID| riot
    agent --> checks[Contrôles :<br/>chiffres, citations, décomptes] --> app
```

1. **Collecte.** Les joueurs Challenger, Grandmaster et Master d'EUW, puis leurs dernières parties classées, en respectant les quotas de la clé de développement. La collecte reprend là où elle s'est arrêtée.
2. **Style d'une compo.** Pour chaque plateau : la stratégie (reroll si le carry, ou deux unités, de coût 3 ou moins sont 3 étoiles ; fast 9 si le carry ou deux unités coûtent 5 ; sinon fast 8. Le niveau final n'est pas utilisé : un joueur éliminé tôt n'a pas pu monter), le carry (l'unité qui porte le plus d'objets offensifs) et son type de dégâts, déduit de ses objets.
3. **Tier list.** Les plateaux du top 4 servent à apprendre des archétypes (KMeans sur les unités et les traits), puis les variantes d'une même compo sont fusionnées. Chaque archétype reçoit son placement moyen, son taux de top 4 avec un intervalle de confiance, et un tier. La méthode a été choisie contre une règle simple « carry + 2 traits » : [eval/tierlist_methods.md](eval/tierlist_methods.md).
4. **Agent.** Une boucle d'appels d'outils sur Ollama. Les 7 outils : infos sur une unité, style d'une compo saisie, style d'un joueur à partir de son Riot ID, compos méta proches d'un style, tier list, évolution de la méta d'un patch à l'autre, recherche dans les patch notes.
5. **Contrôles.** Avant d'être affichée, chaque réponse est relue par le code : tout nombre doit venir d'un outil, toute citation de patch note doit exister, un changement cité doit l'être en entier, et « aucun changement » n'est accepté que si l'agent a cherché dans les patch notes. En cas d'erreur, le modèle doit réécrire sa réponse (deux fois au plus). Une citation encore manquante est alors ajoutée par le code, et c'est signalé.

## Choix et corrections notables

- **Règle ou clustering.** La règle « carry + 2 traits » ne couvre que 45 % des compos. KMeans appris sur toutes les compos semblait meilleur mais séparait une compo terminée de sa version inachevée. KMeans appris sur le top 4, puis fusion des variantes, couvre 98 % des compos sans les couper en deux.
- **Le carry n'est pas l'unité la plus équipée.** L'annotation à la main a montré qu'un tank couvert d'objets défensifs devenait parfois le « carry ». Le carry est maintenant l'unité qui porte le plus d'objets offensifs. Le type de carry juste est passé de 35 % sur les 20 premiers plateaux à 90 % sur 10 plateaux de contrôle tirés après la correction.
- **Biais du survivant des unités 7 coûts.** En comparant avec Blitz, aucune compo « Rakan » n'existait chez eux, alors que 4 de nos 9 compos en tier S portaient le nom d'une 7 coûts. On n'obtient ces unités qu'en survivant longtemps, ce qui gonflait leurs chiffres. Elles ne nomment plus de compo.
- **Évaluer avant de croire.** 20 questions de référence ont fait passer l'agent de 12/20 à 19/20, en révélant un outil manquant et des trous dans les contrôles. Plusieurs runs ont montré une variance de 16 à 19/20 : un seul run ne suffit pas à comparer deux réglages.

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
{ "19.1": "2026-12-01", "19.2": "2026-12-15" }
```

Il est recalculé à chaque fin de collecte, ou à la main avec `src.db.assign_patches`. Les parties du jour de sortie d'un patch sont écartées : l'heure de la mise à jour n'est pas connue.

### Tier list

```bash
.venv/bin/python -m src.features
.venv/bin/python -m src.tierlist --patch latest
```

Une tier list par patch est archivée dans `data/tierlists/<patch>.json` ; `data/tierlist.json` est celle du dernier patch assez joué (au moins 8 000 compos), utilisée par l'agent.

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

## Limites

- Les statistiques viennent du seul haut niveau et de 3 à 4 jours de jeu par patch.
- Le choix de compo n'explique qu'environ 6 % de la variance du placement : le reste dépend du joueur et du lobby.
- Une compo saisie sans objets ne permet pas de deviner le type de carry de façon fiable.
- Un seul annotateur, sur 30 plateaux, et 20 questions de référence : de bons ordres de grandeur, pas des mesures fines.
- Les données statiques du Set 19 (coûts, traits) ont été déduites des parties puis corrigées à la main, Community Dragon n'étant pas encore à jour.

## Mentions

TFT Meta Agent n'est pas approuvé par Riot Games et ne reflète pas les opinions de Riot Games ni de quiconque officiellement impliqué dans la production ou la gestion des propriétés Riot Games. Riot Games et toutes les propriétés associées sont des marques commerciales ou des marques déposées de Riot Games, Inc. Projet personnel, non commercial.
