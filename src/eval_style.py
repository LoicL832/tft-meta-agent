"""Évaluation du style et de la méta (§11, points 1 et 2 du brief).

    python -m src.eval_style make   # tire 20 plateaux de la base -> eval/style_cases.json (à annoter)
    python -m src.eval_style run    # compare aux annotations -> eval/style_results.md

Les annotations sont faites à la main, sans voir le style calculé : sinon on
comparerait nos règles à elles-mêmes.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import pandas as pd

from src.db import DEFAULT_DB, ROOT, connect
from src.features import load_features
from src.tools import _units, compos_meta_proches, style_compo, unit_name

CASES_PATH = ROOT / "eval" / "style_cases.json"
RESULTS_PATH = ROOT / "eval" / "style_results.md"
# 20 plateaux, répartis sur les 6 styles principaux (+1 hybride), tirés parmi les top 4
# (plateaux finis, donc lisibles) de 7 unités ou plus.
QUOTAS = {("reroll", "AP"): 4, ("reroll", "AD"): 3, ("reroll", "hybride"): 1,
          ("fast8", "AP"): 3, ("fast8", "AD"): 3, ("fast9", "AP"): 3, ("fast9", "AD"): 3}
SEED = 19


def _items(conn: sqlite3.Connection, match_id: str, puuid: str) -> dict[str, list[str]]:
    rows = conn.execute("SELECT character_id, items_json FROM units WHERE match_id=? AND puuid=?", (match_id, puuid))
    return {cid: json.loads(items or "[]") for cid, items in rows}


def _item_name(api: str) -> str:
    from src.static_data import load_items
    return (load_items().get(api) or {}).get("name") or api


def make_cases(df: pd.DataFrame, conn: sqlite3.Connection) -> list[dict]:
    pool = df[df["top4"] & (df["units"].map(len) >= 7)]
    cases = []
    for (strat, dmg), n in QUOTAS.items():
        sample = pool[(pool["strategy"] == strat) & (pool["carry_damage"] == dmg)].sample(n, random_state=SEED)
        for _, r in sample.iterrows():
            items = _items(conn, r["match_id"], r["puuid"])
            stars = dict(conn.execute("SELECT character_id, tier FROM units WHERE match_id=? AND puuid=?",
                                      (r["match_id"], r["puuid"])).fetchall())
            units = []
            for api in r["units"]:
                if _units().get(api, {}).get("cost", 0) == 0:
                    continue  # invocations
                spec = f"{unit_name(api)}*{stars.get(api, 1)}"
                its = [_item_name(i) for i in items.get(api, [])]
                units.append(spec + (f" [{', '.join(its)}]" if its else ""))
            cases.append({"match_id": r["match_id"], "placement": int(r["placement"]), "niveau": int(r["level"]),
                          "unites": units, "annotation": {"strategie": "", "degats": ""}})
    order = pd.Series(range(len(cases))).sample(frac=1, random_state=SEED).tolist()  # mélange les styles
    return [{"id": i + 1, **cases[j]} for i, j in enumerate(order)]


def _norm_dmg(x: str) -> str:
    return {"ad": "AD", "ap": "AP"}.get(x.strip().lower(), x.strip().lower())


def _board_row(df: pd.DataFrame, case: dict) -> pd.Series:
    rows = df[(df["match_id"] == case["match_id"]) & (df["placement"] == case["placement"])]
    return rows.iloc[0]


def evaluate(cases: list[dict], df: pd.DataFrame) -> str:
    """Style détecté (plateau complet avec objets / saisie du joueur sans objets) contre l'annotation,
    et style + niveau de méta de la 1re compo recommandée."""
    rows, n = [], len(cases)
    hit = {"board_strat": 0, "board_dmg": 0, "board_both": 0, "input_strat": 0, "input_dmg": 0, "input_both": 0,
           "reco_both": 0, "reco_strat": 0}
    top4_reco, above = [], 0
    for c in cases:
        ann_s, ann_d = c["annotation"]["strategie"].strip().lower(), _norm_dmg(c["annotation"]["degats"])
        r = _board_row(df, c)
        specs = [u.split(" [")[0] for u in c["unites"]]
        prof = style_compo(specs, niveau=c["niveau"])["profil"]
        reco = compos_meta_proches(prof, k=3)["compos"]
        first = reco[0]
        checks = {
            "board_strat": r["strategy"] == ann_s, "board_dmg": r["carry_damage"] == ann_d,
            "input_strat": prof["strategie"] == ann_s, "input_dmg": prof["carry_degats"] == ann_d,
            "reco_strat": first["strategie"] == ann_s,
        }
        checks["board_both"] = checks["board_strat"] and checks["board_dmg"]
        checks["input_both"] = checks["input_strat"] and checks["input_dmg"]
        checks["reco_both"] = checks["reco_strat"] and first["carry_degats"] == ann_d
        for k, v in checks.items():
            hit[k] += bool(v)
        rates = [float(x["top4"].rstrip(" %")) for x in reco]
        top4_reco.append(rates[0])
        above += sum(x > 50 for x in rates)
        rows.append(f"| {c['id']} | {ann_s} {ann_d} | {r['strategy']} {r['carry_damage']} | "
                    f"{prof['strategie']} {prof['carry_degats']} | {first['compo']} ({first['tier']}, "
                    f"{first['strategie']} {first['carry_degats']}, top 4 {first['top4']}) | "
                    f"{'✅' if checks['input_both'] else '❌'} |")
    pct = lambda k: f"{round(100 * hit[k] / n)} %"
    return "\n".join([
        "# Évaluation du style et de la méta", "",
        f"{n} plateaux du Set 19 (top 4, 7 unités ou plus) tirés de la base, annotés à la main sans voir "
        "le style calculé. Reproduire : `python -m src.eval_style run`.", "",
        "## Style détecté", "",
        "| | stratégie | type de carry | les deux |", "|---|---|---|---|",
        f"| plateau complet (unités, étoiles, objets, niveau) | {pct('board_strat')} | {pct('board_dmg')} | {pct('board_both')} |",
        f"| saisie du joueur (unités, étoiles, niveau, sans objets) | {pct('input_strat')} | {pct('input_dmg')} | {pct('input_both')} |",
        "",
        "## Recommandation (à partir de la saisie du joueur)", "",
        f"- 1re compo recommandée du même style que l'annotation : **{pct('reco_both')}** "
        f"(même stratégie : {pct('reco_strat')})",
        f"- compos recommandées (top 3) avec un top 4 au-dessus de 50 % : **{round(100 * above / (3 * n))} %**",
        f"- top 4 moyen de la 1re compo recommandée : {round(sum(top4_reco) / n)} % "
        "(un joueur au hasard fait 50 %)", "",
        "## Détail", "",
        "| # | annotation | plateau complet | saisie joueur | 1re compo recommandée | saisie = annotation |",
        "|---|---|---|---|---|---|", *rows, ""])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["make", "run"])
    args = ap.parse_args()
    if args.cmd == "make":
        if CASES_PATH.exists():
            raise SystemExit(f"{CASES_PATH} existe déjà : supprime-le pour retirer de nouveaux plateaux")
        cases = make_cases(load_features(), connect(DEFAULT_DB))
        CASES_PATH.write_text(json.dumps(cases, ensure_ascii=False, indent=1) + "\n")
        print(f"{len(cases)} compos -> {CASES_PATH}")
    else:
        cases = json.loads(CASES_PATH.read_text())
        missing = [c["id"] for c in cases if not c["annotation"].get("strategie") or not c["annotation"].get("degats")]
        if missing:
            raise SystemExit(f"compos non annotées : {missing}")
        report = evaluate(cases, load_features())
        RESULTS_PATH.write_text(report)
        print(report)


if __name__ == "__main__":
    main()
