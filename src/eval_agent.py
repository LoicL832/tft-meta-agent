"""Fiabilité de l'agent sur 20 questions de référence (§11, points 4 et 5 du brief).

    python -m src.eval_agent --name base-30b
    python -m src.eval_agent --name base-14b --model qwen3:14b --no-think
    python -m src.eval_agent --report          # eval/agent_results.md à partir de eval/runs/*.json

Les réponses attendues (eval/agent_questions.json) ont été relevées dans les données
statiques, la tier list et le texte des patch notes, pas dans les réponses des outils.
Une réponse est juste si elle contient toutes les valeurs attendues (et la citation
complète pour une question de patch). Pour une question hors données, elle doit dire
que l'information manque.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from src import agent
from src.db import ROOT

QUESTIONS_PATH = ROOT / "eval" / "agent_questions.json"
RUNS_DIR = ROOT / "eval" / "runs"
REPORT_PATH = ROOT / "eval" / "agent_results.md"
REFUSAL_RE = re.compile(
    r"pas de donnée|pas d'information|pas d'info|ne (?:dispose|sais|connais|trouve|peux|contient|couvre)|n'ai pas|"
    r"n'(?:est|existe) pas|aucun(?:e)? (?:donnée|passage|information|partie|statistique|résultat)|introuvable|"
    r"(?:pas|non) disponible|indisponible|pas encore|uniquement|seulement|n'a (?:pas )?été trouvé|"
    r"(?:pas|aucun\w*) (?:encore )?(?:été )?publié",
    re.I)


def normalize(text: str) -> str:
    """Minuscules, « 3,53 » -> « 3.53 », espaces de milliers et avant « % » retirés, flèches unifiées."""
    t = text.lower().replace(" ", " ").replace("\xa0", " ")
    t = re.sub(r"(?<=\d),(?=\d)", ".", t)
    t = re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)
    t = re.sub(r"\s*%", " %", t)
    t = re.sub(r"\s*/\s*", "/", t)
    return t.replace("*", "")


def score(q: dict, res: agent.AgentResult) -> dict:
    ans = normalize(res.answer)
    missing = [v for v in q.get("contient", []) if normalize(v) not in ans]
    any_of = q.get("contient_un")
    if any_of and not any(normalize(v) in ans for v in any_of):
        missing.append(" | ".join(any_of))
    refused = bool(REFUSAL_RE.search(res.answer))
    citation_ok = q["citation"] in res.answer if q.get("citation") else None
    correct = not missing and (refused if q.get("refus") else True) and citation_ok is not False
    return {"correct": correct, "manquant": missing, "refus_detecte": refused, "citation_ok": citation_ok}


def run_eval(name: str, model: str, think: bool | None, ids: list[int] | None = None) -> dict:
    questions = [q for q in json.loads(QUESTIONS_PATH.read_text()) if not ids or q["id"] in ids]
    chat = agent.ollama_chat(model=model, think=think)
    rows = []
    for q in questions:
        t0 = time.time()
        try:
            res = agent.run(q["question"], chat)
        except Exception as e:  # noqa: BLE001 - une question qui plante compte comme fausse
            res = agent.AgentResult(q["question"], f"ERREUR : {type(e).__name__}: {e}")
        sc = score(q, res)
        rows.append({"id": q["id"], "categorie": q["categorie"], "question": q["question"], "reponse": res.answer,
                     "outils": [c["name"] for c in res.tool_calls],
                     "appels": [{"outil": c["name"], "arguments": c["arguments"]} for c in res.tool_calls], "secondes": round(time.time() - t0, 1),
                     "reecritures": res.rewrites, "nombres_non_verifies": res.unverified,
                     "citations_inconnues": res.bad_citations,
                     "aucun_changement_faux": res.false_no_change, "citations_manquantes": res.missing_citations,
                     "citations_ajoutees": res.added_citations, **sc})
        print(f"[{q['id']:2}] {'OK ' if sc['correct'] else 'NON'} {rows[-1]['secondes']:5.1f}s "
              f"{q['question'][:60]}" + (f"  manque {sc['manquant']}" if sc["manquant"] else ""))
    out = {"name": name, "model": model, "date": time.strftime("%Y-%m-%d %H:%M"), "rows": rows,
           "questions": {str(q["id"]): q for q in questions}}
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    (RUNS_DIR / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    return out


def summary(run: dict) -> dict:
    rows = run["rows"]
    n = len(rows)
    cats = sorted({r["categorie"] for r in rows})
    secs = sorted(r["secondes"] for r in rows)
    return {
        "justes": sum(r["correct"] for r in rows), "n": n,
        "par_categorie": {c: f"{sum(r['correct'] for r in rows if r['categorie'] == c)}/"
                             f"{sum(r['categorie'] == c for r in rows)}" for c in cats},
        "chiffres_non_verifies": sum(len(r["nombres_non_verifies"]) for r in rows),
        "citations_fausses": sum(len(r["citations_inconnues"]) for r in rows),
        "citations_attendues_ok": f"{sum(r['citation_ok'] is True for r in rows)}/{sum(r['citation_ok'] is not None for r in rows)}",
        "reecritures": sum(r["reecritures"] for r in rows),
        "citations_ajoutees": sum(len(r.get("citations_ajoutees", [])) for r in rows),
        "latence_mediane": secs[n // 2] if n else 0, "latence_max": secs[-1] if n else 0,
    }


def report() -> str:
    runs = sorted((json.loads(p.read_text()) for p in RUNS_DIR.glob("*.json")), key=lambda r: r["date"])
    lines = ["# Fiabilité de l'agent", "",
             "20 questions de référence (`eval/agent_questions.json`) : 5 sur les unités, 5 sur la tier list, "
             "5 sur les patch notes (citation complète exigée) et 5 hors données (l'agent doit dire que "
             "l'information manque). Reproduire : `python -m src.eval_agent --name <nom>` puis `--report`.", "",
             "Chiffres non vérifiés : nombres de la réponse finale absents des résultats d'outils, après les "
             "réécritures demandées par les contrôles. Citations ajoutées par le code : citations de passages "
             "réellement renvoyés que le modèle a omises malgré deux corrections, ajoutées en fin de réponse "
             "(« Sources : … ») ; « - » pour les runs d'avant ce mécanisme.", "",
             "| run | modèle | justes | unités | tier list | patch | hors données | citations attendues | "
             "chiffres non vérifiés | citations fausses | réécritures | citations ajoutées par le code | "
             "latence médiane / max |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        s = summary(r)
        c = s["par_categorie"]
        lines.append(f"| {r['name']} | `{r['model']}` | **{s['justes']}/{s['n']}** | {c.get('unite', '-')} | "
                     f"{c.get('tier_list', '-')} | {c.get('patch', '-')} | {c.get('hors_donnees', '-')} | "
                     f"{s['citations_attendues_ok']} | {s['chiffres_non_verifies']} | {s['citations_fausses']} | "
                     f"{s['reecritures']} | {s['citations_ajoutees'] if 'citations_ajoutees' in r['rows'][0] else '-'} | "
                     f"{s['latence_mediane']} s / {s['latence_max']} s |")
    for r in runs:
        lines += ["", f"## {r['name']} — réponses fausses", ""]
        bad = [x for x in r["rows"] if not x["correct"]]
        lines += [f"- **{x['id']}.** {x['question']} — manque : {', '.join(x['manquant']) or '-'}"
                  + (" ; citation absente" if x["citation_ok"] is False else "")
                  + (" ; pas de refus" if x["categorie"] == "hors_donnees" and not x["refus_detecte"] else "")
                  for x in bad] or ["Aucune."]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name")
    ap.add_argument("--model", default=agent.DEFAULT_MODEL)
    ap.add_argument("--no-think", action="store_true", help="coupe le mode réflexion (qwen3:14b)")
    ap.add_argument("--ids", type=int, nargs="*")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--rescore", action="store_true",
                    help="renote les réponses enregistrées (eval/runs) avec la notation actuelle, sans relancer le modèle")
    args = ap.parse_args()
    if args.name:
        run_eval(args.name, args.model, False if args.no_think else None, args.ids)
    if args.rescore:
        questions = {q["id"]: q for q in json.loads(QUESTIONS_PATH.read_text())}
        for path in RUNS_DIR.glob("*.json"):
            run = json.loads(path.read_text())
            snapshot = run.get("questions")  # réponses attendues au moment du run
            for row in run["rows"]:
                if not snapshot and row["categorie"] == "tier_list":
                    continue  # anciens runs : leurs réponses attendues (tier list 19.1) ne sont plus dans le fichier
                q = snapshot[str(row["id"])] if snapshot else questions[row["id"]]
                row.update(score(q, agent.AgentResult(row["question"], row["reponse"])))
            path.write_text(json.dumps(run, ensure_ascii=False, indent=1) + "\n")
    if args.report or args.name or args.rescore:
        REPORT_PATH.write_text(report())
        print(f"-> {REPORT_PATH}")


if __name__ == "__main__":
    main()
