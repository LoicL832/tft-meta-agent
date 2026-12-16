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
                          "unites": units, "annotation": {"strategie": "", "degats": "", "confiance": ""}})
    order = pd.Series(range(len(cases))).sample(frac=1, random_state=SEED).tolist()  # mélange les styles
    return [{"id": i + 1, **cases[j]} for i, j in enumerate(order)]


def _norm_dmg(x: str) -> str:
    return {"ad": "AD", "ap": "AP"}.get(x.strip().lower(), x.strip().lower())


def _board_row(df: pd.DataFrame, case: dict) -> pd.Series:
    rows = df[(df["match_id"] == case["match_id"]) & (df["placement"] == case["placement"])]
    return rows.iloc[0]


CONFIANCES = ("sûr", "hésitant")


def _check_case(c: dict, df: pd.DataFrame) -> dict:
    ann_s, ann_d = c["annotation"]["strategie"].strip().lower(), _norm_dmg(c["annotation"]["degats"])
    r = _board_row(df, c)
    specs = [u.split(" [")[0] for u in c["unites"]]
    prof = style_compo(specs, niveau=c["niveau"])["profil"]
    reco = compos_meta_proches(prof, k=3)["compos"]
    first = reco[0]
    ck = {"board_strat": r["strategy"] == ann_s, "board_dmg": r["carry_damage"] == ann_d,
          "input_strat": prof["strategie"] == ann_s, "input_dmg": prof["carry_degats"] == ann_d,
          "reco_strat": first["strategie"] == ann_s}
    ck["board_both"] = ck["board_strat"] and ck["board_dmg"]
    ck["input_both"] = ck["input_strat"] and ck["input_dmg"]
    ck["reco_both"] = ck["reco_strat"] and first["carry_degats"] == ann_d
    rates = [float(x["top4"].rstrip(" %")) for x in reco]
    sure = c["annotation"].get("confiance", "").strip().lower() in ("sûr", "sur")
    row = (f"| {c['id']} | {ann_s} {ann_d}{'' if sure else ' (hésitant)'} | {r['strategy']} {r['carry_damage']} | "
           f"{prof['strategie']} {prof['carry_degats']} | {first['compo']} ({first['tier']}, "
           f"{first['strategie']} {first['carry_degats']}, top 4 {first['top4']}) | "
           f"{'✅' if ck['input_both'] else '❌'} |")
    return {"checks": {k: bool(v) for k, v in ck.items()}, "rates": rates, "sure": sure, "row": row}


def _pct(results: list[dict], key: str) -> str:
    return f"{round(100 * sum(x['checks'][key] for x in results) / len(results))} %" if results else "-"


def evaluate(cases: list[dict], df: pd.DataFrame) -> str:
    """Style détecté (plateau complet avec objets / saisie du joueur sans objets) contre l'annotation,
    et style + niveau de méta de la 1re compo recommandée ; sur tous les plateaux et sur les « sûrs »."""
    res = [_check_case(c, df) for c in cases]
    sure = [x for x in res if x["sure"]]
    n, ns = len(res), len(sure)

    def line(label: str, prefix: str) -> list[str]:
        return [f"| {label} — tous ({n}) | {_pct(res, prefix + '_strat')} | {_pct(res, prefix + '_dmg')} | "
                f"{_pct(res, prefix + '_both')} |",
                f"| {label} — sûrs ({ns}) | {_pct(sure, prefix + '_strat')} | {_pct(sure, prefix + '_dmg')} | "
                f"{_pct(sure, prefix + '_both')} |"]

    above = sum(x > 50 for r in res for x in r["rates"])
    return "\n".join([
        "# Évaluation du style et de la méta", "",
        f"{n} plateaux du Set 19 (top 4, 7 unités ou plus) tirés de la base, annotés à la main sans voir "
        f"le style calculé ; {ns} annotés « sûr », {n - ns} « hésitant ». "
        "Reproduire : `python -m src.eval_style run`.", "",
        "## Style détecté", "",
        "| | stratégie | type de carry | les deux |", "|---|---|---|---|",
        *line("plateau complet (unités, étoiles, objets, niveau)", "board"),
        *line("saisie du joueur (unités, étoiles, niveau, sans objets)", "input"),
        "",
        "## Recommandation (à partir de la saisie du joueur)", "",
        f"- 1re compo recommandée du même style que l'annotation : **{_pct(res, 'reco_both')}** "
        f"(plateaux sûrs : {_pct(sure, 'reco_both')} ; même stratégie : {_pct(res, 'reco_strat')})",
        f"- compos recommandées (top 3) avec un top 4 au-dessus de 50 % : **{round(100 * above / (3 * n))} %**",
        f"- top 4 moyen de la 1re compo recommandée : {round(sum(r['rates'][0] for r in res) / n)} % "
        "(un joueur au hasard fait 50 %)", "",
        "## Limites", "",
        f"- Un seul annotateur et {n} plateaux : à 20 cas, un écart de 5 points correspond à un seul plateau.",
        "- L'annotation est un jugement humain : sur un plateau ambigu (niveau 9 avec plusieurs 3 étoiles, "
        "carry hybride), deux joueurs peuvent répondre différemment. Le score « sûrs » isole ces cas.",
        "- Chiffre officiel : première annotation, avant toute revue des désaccords.", "",
        "## Détail", "",
        "| # | annotation | plateau complet | saisie joueur | 1re compo recommandée | saisie = annotation |",
        "|---|---|---|---|---|---|", *[r["row"] for r in res], ""])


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
        missing = [c["id"] for c in cases if not c["annotation"].get("strategie") or not c["annotation"].get("degats")
                   or c["annotation"].get("confiance", "").strip().lower() not in ("sûr", "sur", "hésitant", "hesitant")]
        if missing:
            raise SystemExit(f"compos non annotées (strategie, degats et confiance) : {missing}")
        report = evaluate(cases, load_features())
        RESULTS_PATH.write_text(report)
        print(report)


if __name__ == "__main__":
    main()
