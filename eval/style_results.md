# Évaluation du style et de la méta — v1 (chiffres officiels)

> Calculés avec le choix du carry d'origine (commit `b582c73`). Le code actuel choisit le carry selon les objets offensifs : `python -m src.eval_style run` donne désormais la v2 (`style_results_v2.md`).

20 plateaux du Set 19 (top 4, 7 unités ou plus) tirés de la base, annotés à la main sans voir le style calculé ; 14 annotés « sûr », 6 « hésitant ». Reproduire : `python -m src.eval_style run`.

## Style détecté

| | stratégie | type de carry | les deux |
|---|---|---|---|
| plateau complet (unités, étoiles, objets, niveau) — tous (20) | 85 % | 35 % | 30 % |
| plateau complet (unités, étoiles, objets, niveau) — sûrs (14) | 79 % | 43 % | 36 % |
| saisie du joueur (unités, étoiles, niveau, sans objets) — tous (20) | 80 % | 30 % | 20 % |
| saisie du joueur (unités, étoiles, niveau, sans objets) — sûrs (14) | 79 % | 36 % | 29 % |

## Recommandation (à partir de la saisie du joueur)

- 1re compo recommandée du même style que l'annotation : **15 %** (plateaux sûrs : 21 % ; même stratégie : 70 %)
- compos recommandées (top 3) avec un top 4 au-dessus de 50 % : **62 %**
- top 4 moyen de la 1re compo recommandée : 54 % (un joueur au hasard fait 50 %)

## Limites

- Un seul annotateur et 20 plateaux : un écart de 5 points correspond à un seul plateau.
- L'annotation est un jugement humain : sur un plateau ambigu (niveau 9 avec plusieurs 3 étoiles, carry hybride), deux joueurs peuvent répondre différemment. Le score « sûrs » isole ces cas.
- Chiffre officiel : première annotation, avant toute revue des désaccords.

## Détail

| # | annotation | plateau complet | saisie joueur | 1re compo recommandée | saisie = annotation |
|---|---|---|---|---|---|
| 1 | reroll AP | reroll hybride | reroll hybride | Jax — Bodyguard / EDM (A, reroll hybride, top 4 56 %) | ❌ |
| 2 | fast9 hybride | fast9 AP | fast9 AP | Lee Sin — Gu Feng / Manager (A, fast9 AD, top 4 54 %) | ❌ |
| 3 | fast8 AP (hésitant) | fast8 AD | fast9 AP | Smeech — Choreographer / K/DA (B, fast9 AP, top 4 46 %) | ❌ |
| 4 | reroll AP | reroll AP | reroll AP | Seraphine — Hyperpop / Choreographer (B, reroll AP, top 4 49 %) | ✅ |
| 5 | fast8 hybride (hésitant) | fast8 AP | fast8 AP | Alistar — Renegade / R&B (B, fast9 AP, top 4 54 %) | ❌ |
| 6 | reroll AD | reroll AP | reroll AP | Evelynn — True Damage / K/DA (B, reroll AP, top 4 55 %) | ❌ |
| 7 | reroll hybride | reroll AD | reroll AP | Bard — Jazz / Swiftstriker (B, reroll AP, top 4 49 %) | ❌ |
| 8 | fast8 AP | fast8 AD | fast8 AD | Jinx — Jazz / Illbeats (B, fast8 AD, top 4 49 %) | ❌ |
| 9 | fast8 AP | fast8 AD | fast8 AD | Jinx — Jazz / Illbeats (B, fast8 AD, top 4 49 %) | ❌ |
| 10 | reroll AP | reroll AP | reroll AP | Bard — Jazz / Swiftstriker (B, reroll AP, top 4 49 %) | ✅ |
| 11 | reroll AD | reroll AD | reroll AP | Bard — Jazz / Swiftstriker (B, reroll AP, top 4 49 %) | ❌ |
| 12 | fast9 AD | fast9 AD | fast9 AD | Smeech — EDM / Swiftstriker (B, fast9 AD, top 4 48 %) | ✅ |
| 13 | reroll AD (hésitant) | reroll AD | reroll AP | Evelynn — True Damage / K/DA (B, reroll AP, top 4 55 %) | ❌ |
| 14 | fast8 AD | fast9 AD | fast9 AD | Pyke — Juggernaut / Trickshot (S, fast9 AD, top 4 63 %) | ❌ |
| 15 | fast8 AP | fast9 AD | fast9 AD | Smeech — Jazz / R&B (B, fast9 AD, top 4 51 %) | ❌ |
| 16 | fast9 hybride (hésitant) | fast9 AP | fast9 AP | Pyke — Juggernaut / Trickshot (S, fast9 AD, top 4 63 %) | ❌ |
| 17 | fast8 hybride (hésitant) | fast8 AP | fast8 AD | Jinx — Jazz / Illbeats (B, fast8 AD, top 4 49 %) | ❌ |
| 18 | fast8 AP | fast8 AP | fast8 AP | Alistar — Renegade / R&B (B, fast9 AP, top 4 54 %) | ✅ |
| 19 | reroll AD (hésitant) | reroll AP | reroll AP | Evelynn — True Damage / K/DA (B, reroll AP, top 4 55 %) | ❌ |
| 20 | fast8 hybride | fast9 AP | fast9 AD | Vladimir — Classical / Jazz (S, fast9 AP, top 4 81 %) | ❌ |
