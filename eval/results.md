# Résultats de l'évaluation

Synthèse des 5 points d'évaluation. Le détail et les commandes pour reproduire sont dans les fichiers cités.

## 1. Fiabilité de l'agent — [agent_results.md](agent_results.md)

20 questions de référence : unités, tier list, patch notes (citation complète exigée) et questions hors données
(l'agent doit dire que l'information manque). Les réponses attendues ont été relevées dans les données
statiques, la tier list et le texte des patch notes, pas dans les réponses des outils.

| | justes | chiffres non vérifiés | latence médiane |
|---|---|---|---|
| Qwen3 30B-A3B, avant les contrôles et l'outil `tier_list` | 12/20 | 2 (faux positifs du contrôle) | 3,6 s |
| **Qwen3 30B-A3B, après** | **19/20** | **0** | 4,4 s |
| Qwen3 14B, avant | 7/20 | 0 | 7,2 s |
| Qwen3 14B, après | 18/20 | 0 | 7,5 s |
| Qwen3 30B-A3B, tier list 19.2 | **20/20** | 0 | 6,7 s |
| Qwen3 14B, tier list 19.2 | 18/20 | 0 | non mesurée* |

Les deux dernières lignes reprennent les mêmes questions après le passage de la tier list au patch 19.2
(réponses attendues des 5 questions de tier list recalculées), avec un mécanisme de plus : quand le modèle
cite un changement de patch sans sa citation complète malgré deux corrections, le code ajoute en fin de
réponse les citations des passages réellement renvoyés (« Sources : … »). C'est arrivé 2 fois sur 20 pour le
30B, 0 pour le 14B ; c'était la principale cause d'erreur restante. Sans ce mécanisme, d'un run à l'autre le
30B faisait entre 16 et 19/20 sur les mêmes questions : un seul run ne suffit pas à départager deux réglages.

\* Latence du 14B non représentative sur ce run (63 s de médiane) : les deux modèles étaient chargés en
mémoire en même temps. Sur les runs précédents elle était de 6 à 7,5 s.

Ce que l'évaluation a fait corriger : un outil `tier_list` (aucun moyen de chercher une compo par son nom),
un contrôle des citations manquantes, un contrôle des décomptes inventés (« 3 compos en tier S » au lieu de 6),
et trois trous du contrôle des nombres trouvés en relisant les réponses (« 23 991 » lu comme deux nombres ;
les numéros de règles du prompt, « 1. » ou « 3. », qui autorisaient « 100 » ou « 3 compos »).

**Modèle retenu : Qwen3 30B-A3B**, un peu plus juste et environ deux fois plus rapide que Qwen3 14B.

## 2. Style détecté — [style_results.md](style_results.md), [v2](style_results_v2.md), [contrôle](style_results_holdout.md)

Plateaux du Set 19 annotés à la main (stratégie reroll / fast8 / fast9, carry AD / AP / hybride), sans voir
le style calculé. « Les deux » = stratégie et type de carry justes.

| plateau complet (unités, étoiles, objets, niveau) | stratégie | type de carry | les deux |
|---|---|---|---|
| v1, 20 plateaux (chiffres officiels) | 85 % | 35 % | 30 % |
| v2, mêmes 20 plateaux (corrigé après revue) | 85 % | 45 % | 35 % |
| **v2, 10 plateaux de contrôle tirés après la correction** | **90 %** | **90 %** | **80 %** |

La revue des désaccords a trouvé un défaut : le carry était l'unité au plus grand nombre d'objets, quels
qu'ils soient, si bien qu'un tank couvert d'objets défensifs pouvait devenir le carry. La v2 prend l'unité
qui porte le plus d'objets offensifs. Les 10 plateaux de contrôle, jamais vus, montrent que la correction
ne marche pas seulement sur les cas qui l'ont motivée.

**Limite principale** : une compo saisie sans objets (« Annie*3, Zac, Taric ») ne permet pas de deviner le
type de carry (20 à 30 % de justes), alors que la stratégie reste bonne (70 à 80 %).

## 3. Méta — mêmes fichiers

Compos recommandées à partir de la saisie du joueur :

| | 1re compo du même style | top 3 avec un top 4 > 50 % | top 4 moyen de la 1re compo |
|---|---|---|---|
| v1, 20 plateaux | 15 % | 62 % | 54 % |
| v2, 20 plateaux | 35 % | 63 % | 54 % |
| v2, 10 plateaux de contrôle | 30 % | 50 % | 57 % |

Un joueur au hasard fait 50 % de top 4. Les recommandations partent de la saisie sans objets : leur
faiblesse vient surtout de celle du type de carry ci-dessus.

## 4. Tier list — [tierlist_methods.md](tierlist_methods.md), [comparaison publique](tierlist_public_comparison.md)

Une tier list par patch (`data/tierlists/`), sur les parties Challenger à Master (EUW) :

| patch | parties | compos (plateaux) | archétypes | dont tier S | R² du placement hors échantillon |
|---|---|---|---|---|---|
| 19.1 | 3 000 (06 au 14/12) | 23 991 | 43 | 6 | 0,072 |
| 19.2 | 3 000 (16 au 19/12) | 23 995 | 42 | 9 | 0,058 |

Le choix de compo explique 6 à 7 % de la variance du placement sur des parties non vues : le reste dépend
du joueur et du lobby. Les parties du jour de sortie d'un patch sont exclues (l'heure de mise à jour n'est
pas connue). La comparaison avec une tier list publique est à remplir à la main (pas de scraping).

**Effet du patch 19.2 mesuré sur les parties** (`evolution_meta`) : les compos visées par les nerfs
baissent vraiment, celle du buff de Smeech monte.

| compo | 19.1 | 19.2 | placement moyen |
|---|---|---|---|
| Annie — Juggernaut / Beach Pop (nerfs Ziggs, Ashe, Zac) | S, 72 % de top 4 | B, 50 % | 3,53 → 4,56 |
| Seraphine — Hyperpop / Choreographer (nerf Seraphine) | B, 49 % | D, 39 % | 4,56 → 4,93 |
| Smeech — Jazz / Choreographer (dégâts de Smeech rétablis) | B, 46 % | S, 81 % | 4,59 → 2,95 |
| Pyke — Juggernaut / Trickshot | S, 63 % | S, 75 % | 3,93 → 3,41 |
| Vladimir — Classical / Jazz | S, 81 % | B, 48 % | 2,90 → 4,54 |

Sur les 56 archétypes des deux patchs, 29 ont un équivalent d'un patch à l'autre (7 montent, 9 baissent,
13 stables) ; 14 disparaissent et 13 apparaissent, souvent de petits archétypes de quelques centaines de
plateaux dont le découpage varie d'un clustering à l'autre.

## Limites

- Un seul annotateur, 20 + 10 plateaux : un plateau vaut 5 à 10 points.
- « Hybride » n'a pas le même sens pour l'annotateur (deux carrys, un AD et un AP) et pour l'outil (un seul
  carry aux dégâts mixtes) : ces plateaux comptent comme des erreurs de type de carry.
- Les plateaux de contrôle ont été tirés en répartissant les styles selon le calcul de la v2.
- Données du seul haut niveau (biais du survivant), sur 3 à 4 jours de jeu par patch.
- Les évaluations du style (points 2 et 3) ont été calculées avec la tier list 19.1.
- 20 questions pour l'agent : un bon ordre de grandeur, pas une mesure fine.
