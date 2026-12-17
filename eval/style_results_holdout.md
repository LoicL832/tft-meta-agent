# Évaluation du style et de la méta — contrôle (10 plateaux tirés après la correction, v2)

10 plateaux du Set 19 (top 4, 7 unités ou plus) tirés de la base, annotés à la main sans voir le style calculé ; 7 annotés « sûr », 3 « hésitant ». Reproduire : `python -m src.eval_style run`.

## Style détecté

| | stratégie | type de carry | les deux |
|---|---|---|---|
| plateau complet (unités, étoiles, objets, niveau) — tous (10) | 90 % | 90 % | 80 % |
| plateau complet (unités, étoiles, objets, niveau) — sûrs (7) | 86 % | 86 % | 71 % |
| saisie du joueur (unités, étoiles, niveau, sans objets) — tous (10) | 70 % | 20 % | 20 % |
| saisie du joueur (unités, étoiles, niveau, sans objets) — sûrs (7) | 71 % | 29 % | 29 % |

## Recommandation (à partir de la saisie du joueur)

- 1re compo recommandée du même style que l'annotation : **30 %** (plateaux sûrs : 43 % ; même stratégie : 60 %)
- compos recommandées (top 3) avec un top 4 au-dessus de 50 % : **50 %**
- top 4 moyen de la 1re compo recommandée : 57 % (un joueur au hasard fait 50 %)

## Limites

- Un seul annotateur et 10 plateaux : un écart de 10 points correspond à un seul plateau.
- L'annotation est un jugement humain : sur un plateau ambigu (niveau 9 avec plusieurs 3 étoiles, carry hybride), deux joueurs peuvent répondre différemment. Le score « sûrs » isole ces cas.
- Chiffre officiel : première annotation, avant toute revue des désaccords.

## Détail

| # | annotation | plateau complet | saisie joueur | 1re compo recommandée | saisie = annotation |
|---|---|---|---|---|---|
| 1 | fast9 AP (hésitant) | fast9 AP | fast9 AD | Zeri — EDM / Swiftstriker (A, fast9 AD, top 4 55 %) | ❌ |
| 2 | reroll AD | reroll AD | reroll AP | Evelynn — True Damage / K/DA (B, reroll AD, top 4 55 %) | ❌ |
| 3 | fast8 AD | fast9 AD | fast9 AP | Pyke — Juggernaut / Trickshot (S, fast9 AD, top 4 63 %) | ❌ |
| 4 | fast9 AD | fast9 AD | fast9 AP | Janna — Gu Feng / Prodigy (A, fast9 AD, top 4 51 %) | ❌ |
| 5 | fast8 AP | fast8 AP | fast9 AD | Smeech — EDM / Swiftstriker (B, fast9 AD, top 4 48 %) | ❌ |
| 6 | fast8 AP | fast8 AP | fast8 AP | Nidalee — Choreographer / Heartsteel (A, fast9 AP, top 4 60 %) | ✅ |
| 7 | reroll hybride | reroll AP | reroll AP | Annie — Juggernaut / Beach Pop (S, reroll AD, top 4 72 %) | ❌ |
| 8 | reroll AD (hésitant) | reroll AD | reroll AP | Jax — Bodyguard / EDM (A, reroll AP, top 4 56 %) | ❌ |
| 9 | fast8 AD (hésitant) | fast8 AD | reroll AP | Jax — Bodyguard / EDM (A, reroll AP, top 4 56 %) | ❌ |
| 10 | reroll AP | reroll AP | reroll AP | Jax — Bodyguard / EDM (A, reroll AP, top 4 56 %) | ✅ |
