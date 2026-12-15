# RAG : choix du modèle d'embeddings

Patch notes 19.1 et 19.2 (copiées en anglais depuis le site officiel), 242 passages. Huit questions
en français **sans nom d'unité ni de trait** : c'est le seul cas où les embeddings décident, puisqu'un
sujet nommé est retrouvé par son nom. Une réponse est juste si un des 3 premiers passages porte sur
le bon sujet.

| modèle (Ollama) | notes 19.1 en français + 19.2 en anglais | notes toutes en anglais | indexation |
|---|---|---|---|
| nomic-embed-text | 5 / 8 | 4 / 8 | 3 s |
| **bge-m3** (retenu) | 7 / 8 | **7 / 8** | 15 s |

`bge-m3` est multilingue : une question en français retrouve un passage anglais
(« abonnement en or » → *Gold Subscription*, « mannequin d'entraînement » → *Training Dummy*).
Échec commun : « objets de résistance magique » ne retrouve pas le passage sur les *Cloaks*.

Passer les notes 19.1 en anglais a surtout servi la recherche **par nom** : les objets portent les
mêmes noms que les données statiques, et 16 passages d'objets sont reconnus au lieu de 0.

Jeu de test minuscule : ces chiffres indiquent une tendance, pas une mesure précise.
