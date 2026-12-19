# Archétypes : règle vs KMeans

Données : 23995 compos classées (Set 19), du 16/12 au 19/12/2026.
Un archétype doit représenter au moins 0.5% des compos.

| métrique | règle (carry + 2 traits) | KMeans appris sur tout | KMeans appris sur le top 4 | KMeans top 4 + fusion des variantes |
|---|---|---|---|---|
| groupes formés | 2438 | 80 | 80 | 48 |
| archétypes retenus | 38 | 64 | 64 | 42 |
| compos couvertes par un archétype retenu | 42% | 94% | 95% | 98% |
| R² du placement hors échantillon | 0.1333 | 0.1833 | 0.1772 | 0.0579 |
| pureté du carry | 100% | 44% | 42% | 40% |
| compos coupées en gagnante / perdante (écart > 2 places) | 2 | 8 | 6 | 1 |
| dispersion des placements moyens (écart-type) | 1.2 | 0.95 | 0.93 | 0.75 |
| stabilité entre graines (ARI) | — | 0.819 | 0.79 | — |
| stabilité entre deux moitiés des parties (ARI) | — | 0.793 | 0.787 | — |

Accord règle / KMeans top 4 (ARI) : **0.257**.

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
| 20 | 0.003 | 0.371 |
| 30 | 0.0821 | 0.388 |
| 40 | 0.0817 | 0.327 |
| 50 | 0.1174 | 0.289 |
| 60 | 0.1015 | 0.294 |
| 80 | 0.1772 | 0.274 |

→ k = 80, puis fusion des variantes d'une même compo
(même carry, noyaux d'unités avec Jaccard ≥ 0.4) : 80 → 48 groupes.

## Top 10 de chaque méthode

### règle (carry + 2 traits)

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Smeech — Swiftstriker / Jazz | 147 | 2.24 | 96% (91%–98%) | fast8 |
| S | Smeech — Jazz / Ionic Spark | 130 | 2.56 | 92% (86%–96%) | fast8 |
| S | Vladimir — Classical / Jazz | 160 | 2.64 | 90% (84%–94%) | fast9 |
| S | Pyke — Juggernaut / Trickshot | 355 | 2.66 | 90% (87%–93%) | fast9 |
| S | Twisted Fate — Trickshot / Juggernaut | 220 | 2.83 | 86% (81%–90%) | fast9 |
| S | Jax — EDM / Bodyguard | 643 | 2.92 | 77% (74%–80%) | reroll |
| S | Nasus — Bodyguard / EDM | 183 | 2.99 | 77% (70%–82%) | reroll |
| S | Evelynn — K/DA / Bodyguard | 121 | 3.19 | 69% (61%–77%) | reroll |
| S | Annie — Juggernaut / Beach Pop | 169 | 3.58 | 70% (63%–77%) | reroll |
| S | Evelynn — Renegade / K/DA | 738 | 3.61 | 70% (66%–73%) | reroll |

### KMeans appris sur tout

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Jax — Bodyguard / EDM | 350 | 2.29 | 89% (85%–92%) | reroll |
| S | Draven — Trickshot / Illbeats | 408 | 2.64 | 84% (80%–88%) | reroll |
| S | Smeech — Jazz / Choreographer | 622 | 2.87 | 83% (80%–86%) | fast8 |
| S | Kayle — Jazz / Swiftstriker | 566 | 3.03 | 82% (78%–85%) | fast8 |
| S | Evelynn — Renegade / K/DA | 399 | 3.07 | 82% (78%–85%) | reroll |
| S | Pyke — R&B / Renegade | 138 | 3.09 | 80% (73%–86%) | fast9 |
| S | Gwen — Ionic Spark / Frontman | 220 | 3.15 | 73% (66%–78%) | fast9 |
| S | Pyke — Trickshot / Juggernaut | 1082 | 3.25 | 78% (76%–81%) | fast9 |
| S | Vi — Trickshot / Juggernaut | 212 | 3.32 | 74% (67%–79%) | fast9 |
| S | Jinx — Jazz / Illbeats | 553 | 3.33 | 77% (74%–80%) | fast8 |

### KMeans appris sur le top 4

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Rakan — Juggernaut / Trickshot | 121 | 2.32 | 93% (86%–96%) | fast9 |
| S | Rakan — Swiftstriker / Jazz | 125 | 2.39 | 91% (85%–95%) | fast9 |
| S | Jax — Bodyguard / EDM | 339 | 2.43 | 86% (82%–90%) | reroll |
| S | Evelynn — Renegade / K/DA | 136 | 2.69 | 84% (77%–89%) | reroll |
| S | Pyke — Juggernaut / Trickshot | 152 | 2.78 | 84% (78%–89%) | fast9 |
| S | Evelynn — Renegade / K/DA | 164 | 2.79 | 84% (78%–89%) | reroll |
| S | Vladimir — Classical / Jazz | 451 | 2.88 | 81% (78%–85%) | fast9 |
| S | Smeech — Jazz / Choreographer | 529 | 3.06 | 80% (77%–84%) | fast8 |
| S | Pyke — R&B / Renegade | 137 | 3.06 | 81% (74%–87%) | fast9 |
| S | Draven — Trickshot / Illbeats | 497 | 3.25 | 72% (68%–76%) | reroll |

### KMeans top 4 + fusion des variantes

| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |
|---|---|---|---|---|---|
| S | Rakan — Juggernaut / Trickshot | 121 | 2.32 | 93% (86%–96%) | fast9 |
| S | Rakan — Swiftstriker / Jazz | 125 | 2.39 | 91% (85%–95%) | fast9 |
| S | Smeech — Jazz / Choreographer | 576 | 2.95 | 81% (78%–84%) | fast8 |
| S | Pyke — R&B / Renegade | 137 | 3.06 | 81% (74%–87%) | fast9 |
| S | Pyke — Juggernaut / Trickshot | 1221 | 3.41 | 75% (72%–77%) | fast9 |
| S | Zeri — Swiftstriker / Jazz | 343 | 3.62 | 69% (64%–74%) | fast9 |
| S | Twisted Fate — Trickshot / Juggernaut | 171 | 3.65 | 66% (58%–72%) | fast9 |
| S | Sona — Manager / Jazz | 135 | 3.76 | 58% (49%–66%) | fast9 |
| S | Nidalee — Choreographer / Jazz | 450 | 3.91 | 61% (56%–65%) | fast9 |
| A | Dr Mundo — Manager / Choreographer | 464 | 4.09 | 58% (53%–62%) | fast9 |
