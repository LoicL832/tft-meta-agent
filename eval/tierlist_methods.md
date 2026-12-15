# Archétypes : règle vs KMeans

Données : 23991 compos classées (Set 19), du 06/12 au 14/12/2026.
Un archétype doit représenter au moins 0.5% des compos.

| métrique | règle (carry + 2 traits) | KMeans appris sur tout | KMeans appris sur le top 4 | KMeans top 4 + fusion des variantes |
|---|---|---|---|---|
| groupes formés | 2531 | 80 | 80 | 53 |
| archétypes retenus | 38 | 67 | 63 | 43 |
| compos couvertes par un archétype retenu | 43% | 94% | 94% | 97% |
| R² du placement hors échantillon | 0.1543 | 0.1947 | 0.1638 | 0.0716 |
| pureté du carry | 100% | 44% | 42% | 39% |
| compos coupées en gagnante / perdante (écart > 2 places) | 3 | 7 | 5 | 0 |
| dispersion des placements moyens (écart-type) | 1.25 | 1.06 | 0.85 | 0.66 |
| stabilité entre graines (ARI) | — | 0.854 | 0.754 | — |
| stabilité entre deux moitiés des parties (ARI) | — | 0.825 | 0.821 | — |

Accord règle / KMeans top 4 (ARI) : **0.272**.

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
| 20 | 0.0059 | 0.387 |
| 30 | 0.012 | 0.349 |
| 40 | 0.0795 | 0.318 |
| 50 | 0.1059 | 0.312 |
| 60 | 0.141 | 0.297 |
| 80 | 0.1638 | 0.275 |

→ k = 80, puis fusion des variantes d'une même compo
(même carry, noyaux d'unités avec Jaccard ≥ 0.4) : 80 → 53 groupes.

## Top 10 de chaque méthode

### règle (carry + 2 traits)

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Smeech — Classical / Jazz | 164 | 1.9 | 94% (90%–97%) | fast9 |
| S | Nasus — Bodyguard / EDM | 172 | 2.19 | 90% (85%–94%) | reroll |
| S | Smeech — Swiftstriker / Jazz | 206 | 2.4 | 93% (88%–96%) | fast9 |
| S | Vladimir — Classical / Jazz | 230 | 2.57 | 90% (86%–94%) | fast9 |
| S | Jax — EDM / Bodyguard | 654 | 2.58 | 83% (80%–86%) | reroll |
| S | Evelynn — K/DA / Bodyguard | 273 | 2.88 | 80% (74%–84%) | reroll |
| S | Pyke — Juggernaut / Trickshot | 354 | 2.88 | 88% (84%–91%) | fast9 |
| S | Twisted Fate — Juggernaut / Trickshot | 217 | 2.9 | 85% (80%–89%) | fast9 |
| S | Annie — Juggernaut / Beach Pop | 155 | 3.57 | 70% (62%–76%) | reroll |
| S | Kayle — Swiftstriker / Jazz | 318 | 3.68 | 70% (64%–74%) | fast8 |

### KMeans appris sur tout

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Jax — Bodyguard / EDM | 269 | 1.63 | 98% (96%–99%) | reroll |
| S | Rakan — Swiftstriker / Jazz | 134 | 2.44 | 92% (86%–95%) | fast9 |
| S | Jax — Bodyguard / EDM | 544 | 2.45 | 85% (82%–88%) | reroll |
| S | Vladimir — Classical / Jazz | 676 | 2.89 | 81% (78%–84%) | fast9 |
| S | Alistar — R&B / Renegade | 220 | 3.03 | 81% (76%–86%) | fast9 |
| S | Jinx — Jazz / Illbeats | 587 | 3.14 | 81% (78%–84%) | fast8 |
| S | Evelynn — K/DA / Prodigy | 338 | 3.16 | 72% (68%–77%) | reroll |
| S | Kayle — Jazz / Swiftstriker | 658 | 3.21 | 79% (76%–82%) | fast8 |
| S | Draven — Trickshot / Illbeats | 156 | 3.23 | 71% (64%–78%) | reroll |
| S | Annie — Juggernaut / Beach Pop | 176 | 3.27 | 78% (71%–83%) | reroll |

### KMeans appris sur le top 4

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Jax — Bodyguard / EDM | 345 | 2.18 | 89% (85%–92%) | reroll |
| S | Rakan — Swiftstriker / Jazz | 135 | 2.47 | 92% (86%–95%) | fast9 |
| S | Seraphine Indie — Hyperpop / Choreographer | 121 | 2.69 | 85% (78%–90%) | reroll |
| S | Vladimir — Classical / Jazz | 674 | 2.9 | 81% (78%–84%) | fast9 |
| S | Alistar — R&B / Renegade | 221 | 3.03 | 81% (76%–86%) | fast9 |
| S | Kayle — Jazz / Swiftstriker | 690 | 3.15 | 80% (77%–83%) | fast8 |
| S | Jinx — Jazz / Illbeats | 556 | 3.16 | 81% (77%–84%) | fast8 |
| S | Draven — Trickshot / Illbeats | 155 | 3.26 | 70% (63%–77%) | reroll |
| S | Vi — Juggernaut / Trickshot | 173 | 3.27 | 73% (66%–79%) | fast9 |
| S | Pyke — Juggernaut / Trickshot | 162 | 3.39 | 72% (65%–78%) | fast9 |

### KMeans top 4 + fusion des variantes

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Rakan — Swiftstriker / Jazz | 135 | 2.47 | 92% (86%–95%) | fast9 |
| S | Vladimir — Classical / Jazz | 674 | 2.9 | 81% (78%–84%) | fast9 |
| S | Vi — Juggernaut / Trickshot | 173 | 3.27 | 73% (66%–79%) | fast9 |
| S | Rell — Swiftstriker / R&B | 160 | 3.48 | 70% (62%–77%) | fast9 |
| S | Annie — Juggernaut / Beach Pop | 338 | 3.53 | 72% (67%–77%) | reroll |
| S | Pyke — Juggernaut / Trickshot | 1803 | 3.93 | 63% (61%–66%) | fast9 |
| A | Nidalee — Choreographer / Heartsteel | 944 | 4.07 | 60% (57%–63%) | fast9 |
| A | Jax — Bodyguard / EDM | 1825 | 4.12 | 56% (53%–58%) | reroll |
| A | Janna — Gu Feng / Prodigy | 120 | 4.15 | 51% (42%–60%) | fast9 |
| A | Lee Sin — Gu Feng / Manager | 226 | 4.19 | 54% (48%–60%) | fast9 |
