# Fiabilité de l'agent

20 questions de référence (`eval/agent_questions.json`) : 5 sur les unités, 5 sur la tier list, 5 sur les patch notes (citation complète exigée) et 5 hors données (l'agent doit dire que l'information manque). Reproduire : `python -m src.eval_agent --name <nom>` puis `--report`.

Chiffres non vérifiés : nombres de la réponse finale absents des résultats d'outils, après les réécritures demandées par les contrôles. Citations ajoutées par le code : citations de passages réellement renvoyés que le modèle a omises malgré deux corrections, ajoutées en fin de réponse (« Sources : … ») ; « - » pour les runs d'avant ce mécanisme.

| run | modèle | justes | unités | tier list | patch | hors données | citations attendues | chiffres non vérifiés | citations fausses | réécritures | citations ajoutées par le code | latence médiane / max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| base-30b | `qwen3:30b-a3b-instruct-2507-q4_K_M` | **12/20** | 5/5 | 1/5 | 2/5 | 4/5 | 2/5 | 2 | 0 | 8 | - | 3.6 s / 25.8 s |
| base-14b | `qwen3:14b` | **7/20** | 4/5 | 0/5 | 0/5 | 3/5 | 0/5 | 0 | 0 | 1 | - | 7.2 s / 30.8 s |
| apres-30b | `qwen3:30b-a3b-instruct-2507-q4_K_M` | **19/20** | 5/5 | 5/5 | 4/5 | 5/5 | 4/5 | 0 | 0 | 9 | - | 4.4 s / 14.0 s |
| apres-14b | `qwen3:14b` | **18/20** | 5/5 | 4/5 | 5/5 | 4/5 | 5/5 | 0 | 0 | 6 | - | 7.5 s / 20.8 s |
| 19.2-30b | `qwen3:30b-a3b-instruct-2507-q4_K_M` | **19/20** | 5/5 | 5/5 | 5/5 | 4/5 | 5/5 | 0 | 0 | 10 | 2 | 3.3 s / 20.2 s |
| 19.2-14b | `qwen3:14b` | **18/20** | 5/5 | 4/5 | 5/5 | 4/5 | 5/5 | 0 | 0 | 6 | 0 | 7.4 s / 28.1 s |

## base-30b — réponses fausses

- **6.** Quelle compo a le meilleur placement moyen dans la tier list ? — manque : Rakan, 2.47
- **7.** Quel est le taux de top 4 de la compo Pyke Juggernaut / Trickshot ? — manque : 63 %
- **8.** Combien de compos sont en tier S dans la tier list ? — manque : 6
- **9.** Quel est le placement moyen de la compo Vladimir Classical / Jazz ? — manque : 2.9
- **11.** Ziggs a été nerf en 19.2 ? — manque : - ; citation absente
- **12.** Qu'est-ce qui a changé pour Smeech au mi-patch de la 19.1 ? — manque : - ; citation absente
- **15.** Quel changement a eu Ashe en 19.2 ? — manque : - ; citation absente
- **16.** Quel est le taux de top 4 de Jinx 3 étoiles ? — manque : - ; pas de refus

## base-14b — réponses fausses

- **4.** Quels traits a Jinx ? — manque : Hitmaker, Ionic Spark
- **6.** Quelle compo a le meilleur placement moyen dans la tier list ? — manque : Rakan, 2.47
- **7.** Quel est le taux de top 4 de la compo Pyke Juggernaut / Trickshot ? — manque : 63 %
- **8.** Combien de compos sont en tier S dans la tier list ? — manque : 6
- **9.** Quel est le placement moyen de la compo Vladimir Classical / Jazz ? — manque : 2.9
- **10.** Sur combien de compos la tier list est-elle calculée ? — manque : 23991
- **11.** Ziggs a été nerf en 19.2 ? — manque : - ; citation absente
- **12.** Qu'est-ce qui a changé pour Smeech au mi-patch de la 19.1 ? — manque : - ; citation absente
- **13.** Est-ce que Seraphine a changé en 19.2 ? — manque : - ; citation absente
- **14.** Jax a-t-il été modifié dans le patch 19.2 ? — manque : - ; citation absente
- **15.** Quel changement a eu Ashe en 19.2 ? — manque : - ; citation absente
- **18.** Quelle était la meilleure compo du Set 10 ? — manque : - ; pas de refus
- **20.** Quel est le taux de victoire de la compo Rakan Swiftstriker / Jazz en Platine ? — manque : Master | Grandmaster | Challenger | haut niveau

## apres-30b — réponses fausses

- **14.** Jax a-t-il été modifié dans le patch 19.2 ? — manque : - ; citation absente

## apres-14b — réponses fausses

- **10.** Sur combien de compos la tier list est-elle calculée ? — manque : 23991
- **20.** Quel est le taux de victoire de la compo Rakan Swiftstriker / Jazz en Platine ? — manque : Master | Grandmaster | Challenger | haut niveau

## 19.2-30b — réponses fausses

- **20.** Quel est le taux de victoire de la compo Zeri Swiftstriker / Jazz en Platine ? — manque : - ; pas de refus

## 19.2-14b — réponses fausses

- **10.** Sur combien de compos la tier list est-elle calculée ? — manque : 23995
- **20.** Quel est le taux de victoire de la compo Zeri Swiftstriker / Jazz en Platine ? — manque : Master | Grandmaster | Challenger | haut niveau
