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
| Qwen3 30B-A3B, tier list 19.2 | **19/20** | 0 | 3,3 s |
| Qwen3 14B, tier list 19.2 | 18/20 | 0 | 7,4 s |

Les deux dernières lignes reprennent les mêmes questions après le passage de la tier list au patch 19.2
(réponses attendues des 5 questions de tier list recalculées), avec un mécanisme de plus : quand le modèle
cite un changement de patch sans sa citation complète malgré deux corrections, le code ajoute en fin de
réponse les citations des passages réellement renvoyés (« Sources : … »). C'est arrivé 2 fois sur 20 pour le
30B, 0 pour le 14B ; c'était la principale cause d'erreur restante. Sans ce mécanisme, d'un run à l'autre le
30B faisait entre 16 et 19/20 sur les mêmes questions : un seul run ne suffit pas à départager deux réglages.
Avec la tier list corrigée (unités 7 coûts), le 30B a fait 20/20 puis 19/20 : l'erreur restante est une
question hors données (« taux de victoire en Platine ») où il donne les chiffres du haut niveau sans dire
que le rang demandé n'est pas couvert. La question 20 portait sur la compo Rakan, qui n'existe plus : elle
porte maintenant sur Zeri, même piège. Les deux modèles sont évalués l'un après l'autre, un seul en mémoire.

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
| 19.1 | 3 218 (06 au 14/12) | 25 735 | 37 | 4 | 0,065 |
| 19.2 | 3 000 (16 au 19/12) | 23 995 | 37 | 6 | 0,058 |

Le choix de compo explique environ 6 % de la variance du placement sur des parties non vues : le reste
dépend du joueur et du lobby. Les parties du jour de sortie d'un patch sont exclues (l'heure de mise à jour
n'est pas connue). **Comparaison avec Blitz (19.2, consultée à la main) : 7 de nos 10 meilleures compos y sont en tier S ou
A**, 12 de nos 15 meilleures y existent. Désaccord principal : trois compos reroll très jouées (Jax EDM,
Evelynn K/DA, Draven) sont en S chez Blitz mais en A ou B chez nous, où le haut du classement est surtout
fast9 ; détail dans la [grille](tierlist_public_comparison.md).

**Biais corrigé grâce à la comparaison avec une tier list publique.** Une compo prend le nom de son unité
phare (celle qui porte le plus d'objets). Quand un joueur mettait ses objets sur une unité 7 coûts (Baron
Nashor, Rakan, Smeech, Sona), elle donnait son nom à la compo : 4 des 9 compos en tier S de la 19.2 étaient
nommées ainsi, dont « Rakan — Juggernaut / Trickshot » à 93 % de top 4. Aucune n'existe chez Blitz : une
7 coûts est un bonus de fin de partie, pas une compo qu'on choisit, et ne l'obtenir que si l'on a survécu
longtemps gonflait ses chiffres (biais du survivant). Les 7 coûts ne peuvent plus être unité phare ; leurs
plateaux rejoignent la compo de leur vrai carry.

**Effet du patch 19.2 mesuré sur les parties** (`evolution_meta`, après correction) :

| compo | 19.1 | 19.2 | placement moyen |
|---|---|---|---|
| Vladimir — Classical / Jazz | S, 71 % de top 4 | B, 48 % | 3,44 → 4,54 |
| Seraphine — Hyperpop / Choreographer (nerf Seraphine) | B, 49 % | D, 39 % | 4,55 → 4,93 |
| Zeri — EDM / Swiftstriker (nerf du laser EDM de Jax) | B, 50 % | D, 41 % | 4,43 → 4,91 |
| Pyke — Juggernaut / Trickshot | S, 64 % | S, 76 % | 3,91 → 3,31 |
| Twisted Fate — Trickshot / Juggernaut | B, 51 % | S, 66 % | 4,49 → 3,65 |
| Annie — Juggernaut / Beach Pop (nerfs Ziggs, Ashe, Zac) | B, 54 % | B, 50 % | stable |

Avant la correction, Annie semblait passer de S (72 % de top 4) à B : cette chute venait surtout du biais
des 7 coûts, pas des nerfs. Sur les 46 archétypes des deux patchs, 28 ont un équivalent d'un patch à
l'autre (6 montent, 7 baissent, 15 stables) ; 9 disparaissent et 9 apparaissent.

## Limites

- Un seul annotateur, 20 + 10 plateaux : un plateau vaut 5 à 10 points.
- « Hybride » n'a pas le même sens pour l'annotateur (deux carrys, un AD et un AP) et pour l'outil (un seul
  carry aux dégâts mixtes) : ces plateaux comptent comme des erreurs de type de carry.
- Les plateaux de contrôle ont été tirés en répartissant les styles selon le calcul de la v2.
- Données du seul haut niveau (biais du survivant), sur 3 à 4 jours de jeu par patch.
- Les évaluations du style (points 2 et 3) ont été calculées avec la tier list 19.1 d'avant la
  correction des unités 7 coûts.
- 20 questions pour l'agent : un bon ordre de grandeur, pas une mesure fine.
