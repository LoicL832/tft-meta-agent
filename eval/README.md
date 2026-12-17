# Évaluation

Synthèse : [results.md](results.md).

| fichier | contenu | commande |
|---|---|---|
| `style_cases.json` | 20 plateaux du Set 19 annotés à la main | `python -m src.eval_style run` → `style_results.md` |
| | v2 : même annotation, carry choisi selon les objets offensifs (corrigé après revue) | `python -m src.eval_style run --out eval/style_results_v2.md --titre "v2 …"` |
| `style_cases_holdout.json` | 10 plateaux de contrôle, tirés après la correction | `python -m src.eval_style run --holdout --out eval/style_results_holdout.md` |
| `agent_questions.json` | 20 questions de référence pour l'agent | `python -m src.eval_agent --name <nom>` → `agent_results.md` |
| `tierlist_methods.md` | comparaison des méthodes de tier list | `python -m src.tierlist` |
| `tierlist_public_comparison.md` | tier list maison contre une tier list publique (à la main) | — |
| `rag_embeddings.md` | choix du modèle d'embeddings | `python -m src.rag compare` |

## Annoter `style_cases.json`

Pour chaque plateau, sans lancer l'outil, remplis `annotation` :

- `strategie` : `reroll` (rester bas niveau pour passer des unités peu chères 3 étoiles),
  `fast8` (monter niveau 8 et jouer autour des 4 coûts) ou `fast9` (monter 9-10 pour les 5 et 7 coûts) ;
- `degats` : `AD` ou `AP` selon le carry principal, `hybride` si les deux se valent.
- `confiance` : `sûr`, ou `hésitant` si le plateau te paraît ambigu (deux réponses défendables).

Les objets entre crochets aident à repérer le carry.

Ta première annotation est le chiffre officiel. Après le calcul, on revoit ensemble les désaccords ;
si tu changes d'avis sur un cas, le rapport donne les deux chiffres (avant / après revue) au lieu de
remplacer le premier.
