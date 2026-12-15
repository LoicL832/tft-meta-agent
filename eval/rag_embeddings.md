# RAG : choix du modèle d'embeddings

Patch notes 19.1 (copie en français) et 19.2 (en anglais), 231 passages. Huit questions en
français **sans nom d'unité ni de trait** : c'est le seul cas où les embeddings décident, puisqu'un
sujet nommé est retrouvé par son nom. Une réponse est juste si un des 3 premiers passages
porte sur le bon sujet.

| modèle (Ollama) | questions justes (top 3) | temps d'indexation |
|---|---|---|
| nomic-embed-text | 5 / 8 | 3 s |
| **bge-m3** (retenu) | **7 / 8** | 15 s |

`bge-m3` est multilingue : une question en français retrouve un passage anglais
(« abonnement en or » → *Gold Subscription*, « augments qui donnent de l'or » → *Augments — Gold*).
Échec commun aux deux : « objets de résistance magique » ne retrouve pas le passage anglais
sur les *Cloaks*.

Jeu de test minuscule : ces chiffres indiquent une tendance, pas une mesure précise.
