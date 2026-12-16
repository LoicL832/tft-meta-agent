# Évaluation du style et de la méta — v2 (carry offensif, corrigé après revue)

20 plateaux du Set 19 (top 4, 7 unités ou plus) tirés de la base, annotés à la main sans voir le style calculé ; 14 annotés « sûr », 6 « hésitant ». Reproduire : `python -m src.eval_style run`.

## Style détecté

| | stratégie | type de carry | les deux |
|---|---|---|---|
| plateau complet (unités, étoiles, objets, niveau) — tous (20) | 85 % | 45 % | 35 % |
| plateau complet (unités, étoiles, objets, niveau) — sûrs (14) | 79 % | 50 % | 36 % |
| saisie du joueur (unités, étoiles, niveau, sans objets) — tous (20) | 80 % | 30 % | 20 % |
| saisie du joueur (unités, étoiles, niveau, sans objets) — sûrs (14) | 79 % | 36 % | 29 % |

## Recommandation (à partir de la saisie du joueur)

- 1re compo recommandée du même style que l'annotation : **35 %** (plateaux sûrs : 43 % ; même stratégie : 80 %)
- compos recommandées (top 3) avec un top 4 au-dessus de 50 % : **63 %**
- top 4 moyen de la 1re compo recommandée : 54 % (un joueur au hasard fait 50 %)

## Limites

- Un seul annotateur et 20 plateaux : à 20 cas, un écart de 5 points correspond à un seul plateau.
- L'annotation est un jugement humain : sur un plateau ambigu (niveau 9 avec plusieurs 3 étoiles, carry hybride), deux joueurs peuvent répondre différemment. Le score « sûrs » isole ces cas.
- Chiffre officiel : première annotation, avant toute revue des désaccords.

## Détail

| # | annotation | plateau complet | saisie joueur | 1re compo recommandée | saisie = annotation |
|---|---|---|---|---|---|
| 1 | reroll AP | reroll hybride | reroll hybride | Jax — Bodyguard / EDM (A, reroll AP, top 4 56 %) | ❌ |
| 2 | fast9 hybride | fast9 AP | fast9 AP | Lee Sin — Gu Feng / Manager (A, fast9 AD, top 4 54 %) | ❌ |
| 3 | fast8 AP (hésitant) | fast8 AP | fast9 AP | Smeech — Choreographer / K/DA (B, fast9 AP, top 4 46 %) | ❌ |
| 4 | reroll AP | reroll AP | reroll AP | Seraphine — Hyperpop / Choreographer (B, reroll AP, top 4 49 %) | ✅ |
| 5 | fast8 hybride (hésitant) | fast8 AP | fast8 AP | Kayle — Swiftstriker / Jazz (B, fast8 AP, top 4 52 %) | ❌ |
| 6 | reroll AD | reroll AP | reroll AP | Evelynn — True Damage / K/DA (B, reroll AD, top 4 55 %) | ❌ |
| 7 | reroll hybride | reroll AD | reroll AP | Seraphine — Hyperpop / Choreographer (B, reroll AP, top 4 49 %) | ❌ |
| 8 | fast8 AP | fast8 AD | fast8 AD | Jinx — Jazz / Illbeats (B, fast8 AD, top 4 49 %) | ❌ |
| 9 | fast8 AP | fast8 AD | fast8 AD | Jinx — Jazz / Illbeats (B, fast8 AD, top 4 49 %) | ❌ |
| 10 | reroll AP | reroll AP | reroll AP | Jax — Bodyguard / EDM (A, reroll AP, top 4 56 %) | ✅ |
| 11 | reroll AD | reroll AD | reroll AP | Seraphine — Hyperpop / Choreographer (B, reroll AP, top 4 49 %) | ❌ |
| 12 | fast9 AD | fast9 AD | fast9 AD | Zeri — EDM / Swiftstriker (A, fast9 AD, top 4 55 %) | ✅ |
| 13 | reroll AD (hésitant) | reroll AD | reroll AP | Evelynn — True Damage / K/DA (B, reroll AD, top 4 55 %) | ❌ |
| 14 | fast8 AD | fast9 AD | fast9 AD | Pyke — Juggernaut / Trickshot (S, fast9 AD, top 4 63 %) | ❌ |
| 15 | fast8 AP | fast9 AP | fast9 AD | Smeech — EDM / Swiftstriker (B, fast9 AD, top 4 48 %) | ❌ |
| 16 | fast9 hybride (hésitant) | fast9 AP | fast9 AP | Pyke — Juggernaut / Trickshot (S, fast9 AD, top 4 63 %) | ❌ |
| 17 | fast8 hybride (hésitant) | fast8 AD | fast8 AD | Jinx — Jazz / Illbeats (B, fast8 AD, top 4 49 %) | ❌ |
| 18 | fast8 AP | fast8 AP | fast8 AP | Kayle — Swiftstriker / Jazz (B, fast8 AP, top 4 52 %) | ✅ |
| 19 | reroll AD (hésitant) | reroll AP | reroll AP | Jax — Bodyguard / EDM (A, reroll AP, top 4 56 %) | ❌ |
| 20 | fast8 hybride | fast9 AP | fast9 AD | Vladimir — Classical / Jazz (S, fast9 AP, top 4 81 %) | ❌ |
