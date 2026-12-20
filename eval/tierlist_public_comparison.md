# Validation de la tier list : comparaison avec une tier list publique

Tier list maison : méthode `kmeans_top4_merged`, 23995 compos (Set 19, patch 19.2, 16/12 au 19/12/2026).

**À remplir à la main** (pas de scraping) : ouvre une tier list publique (Blitz, MetaTFT,
tactics.tools, tftanalytics…) du même patch et, pour chacune de nos 15 meilleures compos, note son tier
chez eux (S / A / B / C, ou « absente »).

Source consultée : Blitz.gg (consultée à la main)  — date : 20/12/2026  — patch : 19.2

| # | notre tier | archétype (unité phare — traits) | noyau | top 4 | tier public | remarque |
|---|---|---|---|---|---|---|
| 1 | S | Pyke — R&B / Renegade | Aurora, Pyke, Rell, Swain, Alistar | 81% | S |  |
| 2 | S | Pyke — Juggernaut / Trickshot | Graves, Zac, Yorick, Olaf, Taric | 76% | S |  |
| 3 | S | Zeri — Swiftstriker / Jazz | Kayle, Zeri, Swain, Yorick, Olaf | 69% | A |  |
| 4 | S | Twisted Fate — Trickshot / Juggernaut | Twisted Fate, Draven, Vayne, Yorick, Olaf | 66% | A |  |
| 5 | S | Dr. Mundo — Manager / Jazz | Dr Mundo, Leona, Nunu, KSante | 58% | A |  |
| 6 | S | Nidalee — Choreographer / Jazz | Garen, Leona, Ahri, KSante, Nidalee | 61% | absente | pas de résultat avec Nidalee |
| 7 | A | Dr. Mundo — Manager / Choreographer | Leona, Ahri, Garen, KSante, Dr Mundo | 57% | B |  |
| 8 | A | Lee Sin — Gu Feng / Manager | Xayah, Wukong, Lee Sin, Janna, Miss Fortune | 55% | A |  |
| 9 | A | Jax — Bodyguard / EDM | Jax, Nasus, KSante, Lillia, Seraphine | 54% | S |  |
| 10 | B | Taliyah — Beach Pop / Juggernaut | Zac, Taliyah, Taric | 55% | B |  |
| 11 | B | Evelynn — Renegade / K/DA | Qiyana, Evelynn, Ekko, Gragas, Kennen | 55% | S |  |
| 12 | B | Gwen — Ionic Spark / Frontman | Shyvana, Gwen, Jinx, Miss Fortune, Annie | 51% | A |  |
| 13 | B | Draven — Trickshot / Illbeats | Braum, Draven, Kaisa, Illaoi, Vayne | 50% | S |  |
| 14 | B | Malzahar — Prodigy / Manager | Malzahar, Ekko, Alune, Amumu, Lux | 49% | absente |  |
| 15 | B | Senna — True Damage / Gu Feng | Senna, Yasuo, Akali True Damage, Ekko, Amumu | 51% | absente |  |

## Résultat

- Parmi nos 10 meilleures compos, **7 sont en tier S ou A chez Blitz** (2 en S, 5 en A) ; 2 y sont en B
  (Dr Mundo Manager / Choreographer, Taliyah) et 1 est absente (Nidalee Choreographer / Jazz).
- Sur nos 15 meilleures compos, 12 existent chez Blitz ; 3 n'y figurent pas (Nidalee, Malzahar, Senna).
- Même tier exact pour 4 compos sur 15 (les deux Pyke en S, Lee Sin en A, Taliyah en B).
- Compos fortes chez eux mais absentes de notre top 15 : non relevé.

**Principal désaccord** : trois compos en tier S chez Blitz sont plus bas chez nous, toutes trois des compos
reroll et parmi les plus jouées du patch : Jax — Bodyguard / EDM (notre A, 1 728 plateaux), Evelynn —
Renegade / K/DA (notre B, 1 311) et Draven — Trickshot / Illbeats (notre B, 1 257). À l'inverse, nos
compos du haut du classement sont surtout des compos fast9 autour d'unités 5 coûts. Explication probable :
notre tier list classe au placement moyen de joueurs Master et plus sur 4 jours, où atteindre le niveau 9
et les 5 coûts est fréquent ; une tier list publique pondère aussi la régularité, la facilité et un public
plus large. C'est une piste, pas une mesure.

Phrase pour le README : « 7 de nos 10 meilleures compos sont en tier S ou A chez Blitz (patch 19.2) ».
