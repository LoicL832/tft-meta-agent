# Archétypes : règle vs KMeans

Données : 25735 compos classées (Set 19), du 06/12 au 14/12/2026.
Un archétype doit représenter au moins 0.5% des compos.

| métrique | règle (carry + 2 traits) | KMeans appris sur tout | KMeans appris sur le top 4 | KMeans top 4 + fusion des variantes |
|---|---|---|---|---|
| groupes formés | 2517 | 80 | 80 | 44 |
| archétypes retenus | 38 | 61 | 62 | 37 |
| compos couvertes par un archétype retenu | 44% | 92% | 94% | 97% |
| R² du placement hors échantillon | 0.1467 | 0.1783 | 0.172 | 0.0649 |
| pureté du carry | 100% | 45% | 46% | 42% |
| compos coupées en gagnante / perdante (écart > 2 places) | 3 | 6 | 6 | 0 |
| dispersion des placements moyens (écart-type) | 1.19 | 1.04 | 0.92 | 0.58 |
| stabilité entre graines (ARI) | — | 0.812 | 0.768 | — |
| stabilité entre deux moitiés des parties (ARI) | — | 0.85 | 0.788 | — |

Accord règle / KMeans top 4 (ARI) : **0.28**.

## Lecture

- Le **R² hors échantillon** mesure à quel point l'archétype, appris sur une moitié des parties,
  prédit le placement sur l'autre moitié.
- KMeans appris sur tout a le meilleur R² **pour une mauvaise raison** : il sépare la version
  terminée d'une compo de sa version inachevée (le plateau est enregistré à l'élimination). Il
  prédit donc l'avancement du plateau, ce qui se voit au nombre de compos coupées en deux.
- KMeans appris sur le top 4 rattache les plateaux inachevés à la compo qu'ils visaient, mais
  avec k élevé il garde des variantes plus ou moins abouties d'une même compo.
- La **fusion des variantes** (même carry, noyaux d'unités proches) réunit ces morceaux : les
  échecs comptent dans les statistiques de la compo. C'est la méthode retenue pour la tier list.

## Choix de k (KMeans top 4)

| k | R² hors échantillon | silhouette |
|---|---|---|
| 20 | 0.0029 | 0.391 |
| 30 | 0.0033 | 0.377 |
| 40 | 0.082 | 0.315 |
| 50 | 0.0937 | 0.326 |
| 60 | 0.1126 | 0.288 |
| 80 | 0.172 | 0.292 |

→ k = 80, puis fusion des variantes d'une même compo
(même carry, noyaux d'unités avec Jaccard ≥ 0.4) : 80 → 44 groupes.

## Top 10 de chaque méthode

### règle (carry + 2 traits)

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Nasus — Bodyguard / EDM | 184 | 2.16 | 90% (85%–94%) | reroll |
| S | Vladimir — Classical / Jazz | 385 | 2.27 | 92% (89%–94%) | fast9 |
| S | Dr Mundo — Choreographer / Manager | 137 | 2.39 | 88% (82%–93%) | fast9 |
| S | Jax — EDM / Bodyguard | 708 | 2.61 | 83% (80%–85%) | reroll |
| S | Pyke — Juggernaut / Trickshot | 379 | 2.87 | 88% (84%–90%) | fast9 |
| S | Evelynn — K/DA / Bodyguard | 295 | 2.88 | 79% (74%–84%) | reroll |
| S | Twisted Fate — Juggernaut / Trickshot | 240 | 2.92 | 85% (80%–89%) | fast9 |
| S | Kayle — Swiftstriker / Jazz | 481 | 3.31 | 77% (73%–80%) | fast8 |
| S | Jinx — Jazz / Ionic Spark | 310 | 3.37 | 76% (71%–80%) | fast8 |
| S | Annie — Juggernaut / Beach Pop | 165 | 3.62 | 68% (61%–75%) | reroll |

### KMeans appris sur tout

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Jax — Bodyguard / EDM | 297 | 1.64 | 98% (96%–99%) | reroll |
| S | Seraphine — Hyperpop / Choreographer | 131 | 2.69 | 85% (78%–90%) | reroll |
| S | Vladimir — Classical / Jazz | 706 | 2.94 | 80% (77%–83%) | fast9 |
| S | Jax — Bodyguard / EDM | 640 | 2.96 | 77% (74%–80%) | reroll |
| S | Kayle — Jazz / Swiftstriker | 839 | 3.04 | 82% (79%–84%) | fast8 |
| S | Alistar — R&B / Renegade | 251 | 3.06 | 81% (76%–85%) | fast9 |
| S | Dr Mundo — Manager / Choreographer | 269 | 3.1 | 77% (72%–82%) | fast9 |
| S | Jinx — Jazz / Illbeats | 625 | 3.16 | 80% (77%–83%) | fast8 |
| S | Pyke — Trickshot / Juggernaut | 1240 | 3.4 | 75% (72%–77%) | fast9 |
| S | Annie — Juggernaut / Beach Pop | 359 | 3.52 | 72% (67%–76%) | reroll |

### KMeans appris sur le top 4

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Jax — Bodyguard / EDM | 312 | 2.26 | 87% (83%–90%) | reroll |
| S | Jax — Bodyguard / EDM | 135 | 2.41 | 85% (78%–90%) | reroll |
| S | Kayle — Swiftstriker / Jazz | 142 | 2.43 | 92% (87%–96%) | fast9 |
| S | Seraphine — Hyperpop / Choreographer | 161 | 2.65 | 84% (77%–89%) | reroll |
| S | Pyke — Frontman / Renegade | 129 | 2.84 | 84% (77%–90%) | fast9 |
| S | Vladimir — Classical / Jazz | 695 | 2.91 | 80% (77%–83%) | fast9 |
| S | Alistar — R&B / Renegade | 253 | 3.05 | 81% (76%–85%) | fast9 |
| S | Evelynn — Renegade / K/DA | 165 | 3.05 | 76% (69%–82%) | reroll |
| S | Jax — Bodyguard / EDM | 610 | 3.12 | 74% (70%–77%) | reroll |
| S | Pyke — Juggernaut / Trickshot | 155 | 3.14 | 79% (72%–85%) | fast9 |

### KMeans top 4 + fusion des variantes

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Pyke — Swiftstriker / Frontman | 166 | 2.99 | 81% (75%–86%) | fast9 |
| S | Vladimir — Classical / Jazz | 933 | 3.44 | 71% (68%–74%) | fast9 |
| S | Rell — R&B / Swiftstriker | 166 | 3.49 | 70% (62%–76%) | fast9 |
| S | Pyke — Juggernaut / Trickshot | 1996 | 3.91 | 64% (62%–66%) | fast9 |
| A | Nidalee — Choreographer / Heartsteel | 1124 | 4.06 | 59% (56%–62%) | fast9 |
| A | Jax — Bodyguard / EDM | 1967 | 4.11 | 56% (53%–58%) | reroll |
| A | Lee Sin — Gu Feng / Manager | 242 | 4.13 | 55% (49%–62%) | fast9 |
| A | Vladimir — Jazz / Swiftstriker | 169 | 4.25 | 52% (44%–59%) | fast9 |
| A | Dr Mundo — Manager / Heartsteel | 565 | 4.26 | 53% (49%–57%) | fast9 |
| A | Kayle — Swiftstriker / Jazz | 2095 | 4.29 | 55% (53%–57%) | fast8 |
