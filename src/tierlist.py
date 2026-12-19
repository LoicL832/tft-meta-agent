"""Archétypes de compos et tier list maison.

Trois méthodes, comparées dans ``eval/tierlist_methods.md`` :

1. ``rule`` : même carry + mêmes deux traits principaux (base lisible) ;
2. ``kmeans_all`` : KMeans sur les vecteurs unités (présence) + traits actifs (palier),
   appris sur tous les plateaux ;
3. ``kmeans_top4`` (retenue) : même KMeans, mais **appris sur les plateaux du top 4** (les
   formes finales que visent les compos), puis chaque plateau, y compris ceux des joueurs
   éliminés tôt, est rattaché à l'archétype le plus proche. Les statistiques portent sur tous
   les plateaux rattachés : elles répondent à « si je joue cette compo, combien de top 4 ? ».

Pourquoi 3 : un plateau est enregistré au moment de l'élimination. Appris sur tout, KMeans
sépare une compo terminée (gagnante) de la même compo inachevée (perdante) et classe la
première S et la seconde D : il mesure l'avancement du plateau, pas la force de la compo.

k est choisi par R² du placement **hors échantillon** (moyennes apprises sur la moitié des
parties, évaluées sur l'autre moitié).

    python -m src.tierlist     # écrit data/tierlist.json (kmeans_top4) et le rapport
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.cluster import KMeans
from sklearn.preprocessing import normalize
from sklearn.metrics import adjusted_rand_score, silhouette_score

from src.db import ROOT
from src.features import VECTOR_NAMES, load_features
from src.static_data import load_traits, load_units, pretty, trait_name

TIERLIST_PATH = ROOT / "data" / "tierlist.json"          # tier list du patch courant (celle de l'agent)
ARCHIVE_DIR = ROOT / "data" / "tierlists"                 # une tier list par patch : 19.1.json, 19.2.json…
MIN_BOARDS_PER_PATCH = 8000  # ~1 000 parties : en dessous, un patch est trop jeune pour une tier list
REPORT_PATH = ROOT / "eval" / "tierlist_methods.md"
MIN_SHARE = 0.005          # un archétype doit représenter ≥ 0,5 % des compos
TIERS = [("S", 4.0), ("A", 4.3), ("B", 4.6), ("C", 4.9)]  # placement moyen max ; au-delà : D
CORE_MIN_PRESENCE = 0.6    # unité « du noyau » : présente dans ≥ 60 % des compos de l'archétype
SPLIT_GAP = 2.0            # même carry dans deux archétypes dont les placements diffèrent de > 2
METHODS = {
    "rule": "règle (carry + 2 traits)",
    "kmeans_all": "KMeans appris sur tout",
    "kmeans_top4": "KMeans appris sur le top 4",
    "kmeans_top4_merged": "KMeans top 4 + fusion des variantes",
}


# --- représentation des plateaux --------------------------------------------
def board_matrix(df: pd.DataFrame) -> sparse.csr_matrix:
    """Unités en présence (0/1) et traits actifs pondérés par leur palier (style / 4), normalisés."""
    units = sorted({u for us in df["units"] for u in us})
    traits = sorted({t for ts in df["active_traits"] for t in ts})
    u_idx = {u: i for i, u in enumerate(units)}
    t_idx = {t: len(units) + i for i, t in enumerate(traits)}
    rows, cols, vals = [], [], []
    for r, (us, ts) in enumerate(zip(df["units"], df["active_traits"])):
        for u in us:
            rows.append(r); cols.append(u_idx[u]); vals.append(1.0)
        for t, style in ts.items():
            rows.append(r); cols.append(t_idx[t]); vals.append(min(style, 4) / 4)
    X = sparse.csr_matrix((vals, (rows, cols)), shape=(len(df), len(units) + len(traits)))
    # normalisation L2 : on compare la composition des plateaux, pas leur taille (un plateau
    # inachevé, avec peu d'unités, irait sinon vers les centres « petits »)
    return normalize(X)


def split_halves(df: pd.DataFrame, seed: int = 0) -> np.ndarray:
    """Masque « entraînement » : la moitié des parties (jamais une partie coupée en deux)."""
    rng = np.random.default_rng(seed)
    matches = df["match_id"].unique()
    half = set(rng.choice(matches, size=len(matches) // 2, replace=False))
    return df["match_id"].isin(half).to_numpy()


# --- méthodes d'assignation --------------------------------------------------
def rule_labels(df: pd.DataFrame) -> np.ndarray:
    keys = df["anchor"].fillna("?") + "|" + df["main_traits"].map(lambda t: "+".join(sorted(t)))
    return pd.factorize(keys)[0]


def kmeans_fit_predict(X, k: int, fit_mask: np.ndarray, seed: int = 0) -> np.ndarray:
    """Apprend les centres sur X[fit_mask] et rattache tous les plateaux au centre le plus proche."""
    km = KMeans(n_clusters=k, n_init=5, random_state=seed).fit(X[fit_mask])
    return km.predict(X)


MERGE_JACCARD = 0.4  # fusion : même carry et noyaux d'unités au moins aussi proches


def merge_variants(df: pd.DataFrame, labels: np.ndarray, min_jaccard: float = MERGE_JACCARD) -> np.ndarray:
    """Fusionne les clusters qui sont des variantes d'une même compo : même carry et noyaux
    d'unités proches (Jaccard). Le noyau et le carry sont lus sur les plateaux du top 4."""
    d = df.assign(c=labels)
    info = {}
    for c, g in d.groupby("c"):
        ref = g[g["top4"]] if g["top4"].sum() >= 10 else g
        presence = Counter(u for us in ref["units"] for u in us)
        core = {u for u, n in presence.items() if n / len(ref) >= CORE_MIN_PRESENCE}
        info[c] = (ref["anchor"].value_counts().index[0], core)
    parent = {c: c for c in info}

    def find(c):
        while parent[c] != c:
            parent[c] = parent[parent[c]]
            c = parent[c]
        return c

    cs = sorted(info)
    for i, a in enumerate(cs):
        for b in cs[i + 1:]:
            (ca, ua), (cb, ub) = info[a], info[b]
            if ca == cb and ua and ub and len(ua & ub) / len(ua | ub) >= min_jaccard:
                parent[find(b)] = find(a)
    return np.array([find(c) for c in labels])


# --- évaluation ----------------------------------------------------------------
def oos_r2(placement: np.ndarray, labels: np.ndarray, train: np.ndarray, min_n: int = 30) -> float:
    """R² du placement sur la moitié test, prédit par la moyenne du groupe sur la moitié
    entraînement (groupe trop petit ou inconnu : moyenne globale)."""
    y_tr, y_te = placement[train], placement[~train]
    stats = pd.DataFrame({"l": labels[train], "y": y_tr}).groupby("l")["y"].agg(["mean", "count"])
    means = stats.loc[stats["count"] >= min_n, "mean"].to_dict()
    pred = np.array([means.get(l, y_tr.mean()) for l in labels[~train]])
    return float(1 - ((y_te - pred) ** 2).sum() / ((y_te - y_te.mean()) ** 2).sum())


def kmeans_oos_r2(X, placement, train, fit_mask, k, seed=0, df=None) -> float:
    """Centres (et fusion si df est fourni) appris uniquement sur la moitié entraînement."""
    labels = kmeans_fit_predict(X, k, fit_mask & train, seed)
    if df is not None:
        merged_train = merge_variants(df[train], labels[train])
        mapping = dict(zip(labels[train], merged_train))
        labels = np.array([mapping.get(l, l) for l in labels])
    return oos_r2(placement, labels, train)


def choose_k(X, placement, train, fit_mask, ks, sample=6000, seed=0) -> tuple[int, dict]:
    rng = np.random.default_rng(seed)
    idx = rng.choice(X.shape[0], size=min(sample, X.shape[0]), replace=False)
    scores = {}
    for k in ks:
        labels = kmeans_fit_predict(X, k, fit_mask, seed)
        scores[k] = {
            "oos_r2": round(kmeans_oos_r2(X, placement, train, fit_mask, k, seed), 4),
            "silhouette": round(float(silhouette_score(X[idx], labels[idx])), 3),
        }
    return max(scores, key=lambda k: scores[k]["oos_r2"]), scores


def stability_seeds(X, k, fit_mask, seeds=(0, 1, 2)) -> float:
    labels = [kmeans_fit_predict(X, k, fit_mask, s) for s in seeds]
    pairs = [(i, j) for i in range(len(seeds)) for j in range(i + 1, len(seeds))]
    return round(float(np.mean([adjusted_rand_score(labels[i], labels[j]) for i, j in pairs])), 3)


def stability_halves(df, X, k, fit_mask, seed=0) -> float:
    """Apprend sur deux moitiés disjointes des parties et compare les étiquettes sur tout le jeu."""
    half = split_halves(df, seed + 1)
    a = kmeans_fit_predict(X, k, fit_mask & half, seed)
    b = kmeans_fit_predict(X, k, fit_mask & ~half, seed)
    return round(float(adjusted_rand_score(a, b)), 3)


# --- description des archétypes ----------------------------------------------
def wilson(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de confiance à 95 % d'une proportion."""
    if n == 0:
        return (0.0, 0.0)
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (round(centre - half, 3), round(centre + half, 3))


def tier_of(avg_placement: float) -> str:
    for tier, max_avg in TIERS:
        if avg_placement <= max_avg:
            return tier
    return "D"


def describe(df: pd.DataFrame, labels: np.ndarray, method: str, unique_traits: set[str]) -> list[dict]:
    df = df.assign(cluster=labels)
    n_total = len(df)
    out = []
    for c, g in df.groupby("cluster"):
        if len(g) < MIN_SHARE * n_total:
            continue
        # le nom et le noyau viennent des formes abouties (top 4) quand il y en a assez
        ref = g[g["top4"]] if g["top4"].sum() >= 20 else g
        unit_presence = Counter(u for us in ref["units"] for u in us)
        core = [u for u, n in unit_presence.most_common() if n / len(ref) >= CORE_MIN_PRESENCE]
        trait_counts = Counter(
            t for ts in ref["active_traits"] for t, s in ts.items() if t not in unique_traits and s >= 2
        )
        carry = ref["anchor"].value_counts().index[0]  # unité phare : nom de la compo
        main_traits = [t for t, _ in trait_counts.most_common(2)]
        top4 = float(g["top4"].mean())
        avg = float(g["placement"].mean())
        vec = np.mean(np.stack(ref["style_vector"].to_numpy()), axis=0)
        out.append(
            {
                "id": f"{method}-{c}",
                "name": f"{load_units().get(carry, {}).get('name') or pretty(carry)} — " + " / ".join(trait_name(t) for t in main_traits),
                "carry": carry,
                "carry_share": round(float((ref["anchor"] == carry).mean()), 3),
                "main_traits": main_traits,
                "core_units": core,
                "n": int(len(g)),
                "share": round(len(g) / n_total, 4),
                "avg_placement": round(avg, 2),
                "top4_rate": round(top4, 3),
                "top4_ci95": wilson(top4, len(g)),
                "win_rate": round(float(g["win"].mean()), 3),
                "tier": tier_of(avg),
                "style": {
                    "strategy": ref["strategy"].value_counts().index[0],
                    "strategy_share": round(float(ref["strategy"].value_counts(normalize=True).iloc[0]), 3),
                    "carry_damage": ref["carry_damage"].value_counts().index[0],
                    "vector": dict(zip(VECTOR_NAMES, np.round(vec, 3).tolist())),
                },
            }
        )
    return sorted(out, key=lambda a: a["avg_placement"])


def count_splits(archetypes: list[dict]) -> int:
    """Carrys présents dans plusieurs archétypes dont les placements moyens diffèrent de > SPLIT_GAP :
    signe qu'une même compo est coupée en version « gagnante » et version « perdante »."""
    by_carry = defaultdict(list)
    for a in archetypes:
        by_carry[a["carry"]].append(a["avg_placement"])
    return sum(1 for v in by_carry.values() if len(v) > 1 and max(v) - min(v) > SPLIT_GAP)


def method_metrics(df, labels, archetypes, r2, stab_seeds=None, stab_halves=None) -> dict:
    return {
        "n_labels": int(len(set(labels))),
        "n_archetypes": len(archetypes),
        "coverage": round(sum(a["n"] for a in archetypes) / len(df), 3),
        "placement_r2_oos": round(float(r2), 4),
        "carry_purity": round(float(np.mean([a["carry_share"] for a in archetypes])), 3) if archetypes else 0,
        "splits": count_splits(archetypes),
        "avg_placement_spread": round(
            float(np.std([a["avg_placement"] for a in archetypes])), 2) if archetypes else 0,
        "stability_seeds": stab_seeds,
        "stability_halves": stab_halves,
    }


# --- rapport -------------------------------------------------------------------
def write_report(results: dict, k_scores: dict, extra: dict) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    m = {name: results[name]["metrics"] for name in METHODS}
    cols = list(METHODS)

    def row(label, key, fmt=str):
        return f"| {label} | " + " | ".join(fmt(m[c][key]) if m[c][key] is not None else "—" for c in cols) + " |"

    pct = lambda v: f"{v:.0%}"
    lines = [
        "# Archétypes : règle vs KMeans",
        "",
        f"Données : {extra['n_boards']} compos classées (Set {extra['set']}), du {extra['period']}.",
        f"Un archétype doit représenter au moins {MIN_SHARE:.1%} des compos.",
        "",
        "| métrique | " + " | ".join(METHODS[c] for c in cols) + " |",
        "|---|" + "---|" * len(cols),
        row("groupes formés", "n_labels"),
        row("archétypes retenus", "n_archetypes"),
        row("compos couvertes par un archétype retenu", "coverage", pct),
        row("R² du placement hors échantillon", "placement_r2_oos"),
        row("pureté du carry", "carry_purity", pct),
        row(f"compos coupées en gagnante / perdante (écart > {SPLIT_GAP:g} places)", "splits"),
        row("dispersion des placements moyens (écart-type)", "avg_placement_spread"),
        row("stabilité entre graines (ARI)", "stability_seeds"),
        row("stabilité entre deux moitiés des parties (ARI)", "stability_halves"),
        "",
        f"Accord règle / KMeans top 4 (ARI) : **{extra['ari_rule_top4']}**.",
        "",
        "## Lecture",
        "",
        "- Le **R² hors échantillon** mesure à quel point l'archétype, appris sur une moitié des parties,",
        "  prédit le placement sur l'autre moitié.",
        "- KMeans appris sur tout a le meilleur R² **pour une mauvaise raison** : il sépare la version",
        "  terminée d'une compo de sa version inachevée (le plateau est enregistré à l'élimination). Il",
        "  prédit donc l'avancement du plateau, ce qui se voit au nombre de compos coupées en deux.",
        "- KMeans appris sur le top 4 rattache les plateaux inachevés à la compo qu'ils visaient, mais",
        "  avec k élevé il garde des variantes plus ou moins abouties d'une même compo.",
        "- La **fusion des variantes** (même carry, noyaux d'unités proches) réunit ces morceaux : les",
        "  échecs comptent dans les statistiques de la compo. C'est la méthode retenue pour la tier list.",
        "",
        f"## Choix de k (KMeans top 4)",
        "",
        "| k | R² hors échantillon | silhouette |",
        "|---|---|---|",
        *[f"| {k} | {v['oos_r2']} | {v['silhouette']} |" for k, v in k_scores.items()],
        "",
        f"→ k = {results['kmeans_top4']['k']}, puis fusion des variantes d'une même compo",
        f"(même carry, noyaux d'unités avec Jaccard ≥ {MERGE_JACCARD}) : "
        f"{results['kmeans_top4']['metrics']['n_labels']} → {results['kmeans_top4_merged']['metrics']['n_labels']} groupes.",
        "",
        "## Top 10 de chaque méthode",
        "",
    ]
    for name in cols:
        lines += [f"### {METHODS[name]}", "",
                  "| tier | archétype | compos | placement moyen | top 4 (IC 95 %) | stratégie |",
                  "|---|---|---|---|---|---|"]
        for a in results[name]["archetypes"][:10]:
            lo, hi = a["top4_ci95"]
            lines.append(f"| {a['tier']} | {a['name']} | {a['n']} | {a['avg_placement']} | "
                         f"{a['top4_rate']:.0%} ({lo:.0%}–{hi:.0%}) | {a['style']['strategy']} |")
        lines.append("")
    REPORT_PATH.write_text("\n".join(lines))


COMPARISON_PATH = ROOT / "eval" / "tierlist_public_comparison.md"


def write_public_comparison(tl: dict, path: Path = COMPARISON_PATH, top: int = 15) -> None:
    """Grille à remplir à la main : nos meilleures compos face à une tier list publique (pas de scraping)."""
    units = load_units()

    def unit_name(api: str) -> str:
        return units.get(api, {}).get("name", api)

    best = sorted(tl["archetypes"], key=lambda a: a["avg_placement"])[:top]
    rows = [f"| {i} | {a['tier']} | {a['name']} | {', '.join(unit_name(u) for u in a['core_units'][:5])} | "
            f"{round(a['top4_rate'] * 100)}% |  |  |" for i, a in enumerate(best, 1)]
    path.write_text("\n".join([
        "# Validation de la tier list : comparaison avec une tier list publique", "",
        f"Tier list maison : méthode `{tl['method']}`, {tl['n_boards']} compos "
        f"(Set {tl['set']}, patch {tl.get('patch') or '?'}, {tl['period']}).", "",
        "**À remplir à la main** (pas de scraping) : ouvre une tier list publique (Blitz, MetaTFT,",
        "tactics.tools, tftanalytics…) du même patch et, pour chacune de nos "
        f"{top} meilleures compos, note son tier", "chez eux (S / A / B / C, ou « absente »).", "",
        "Source consultée : _______  — date : _______  — patch : _______", "",
        "| # | notre tier | archétype (unité phare — traits) | noyau | top 4 | tier public | remarque |",
        "|---|---|---|---|---|---|---|", *rows, "", "## Résultat", "",
        "- Parmi nos 10 meilleures compos, ___ sont en tier S ou A dans la tier list publique.",
        f"- Compos fortes chez eux mais absentes de notre top {top} : ___", "",
        "Phrase pour le README : « ___ de nos 10 meilleures compos sont en tier S/A chez ___ ».", ""]))


def _patch_key(p: str) -> tuple[int, ...]:
    return tuple(int(x) for x in p.split("."))


def select_patch(df: pd.DataFrame, wanted: str) -> str | None:
    """Patch à analyser : celui demandé, ou le plus récent qui a au moins MIN_BOARDS_PER_PATCH compos."""
    if wanted == "all" or "patch" not in df or df["patch"].isna().all():
        return None
    counts = df["patch"].value_counts()
    if wanted != "latest":
        if wanted not in counts:
            raise SystemExit(f"aucune compo pour le patch {wanted} (patchs : {dict(counts)})")
        return wanted
    ok = [p for p, n in counts.items() if n >= MIN_BOARDS_PER_PATCH]
    if not ok:
        raise SystemExit(f"aucun patch n'a {MIN_BOARDS_PER_PATCH} compos : {dict(counts)}")
    return max(ok, key=_patch_key)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ks", default="20,30,40,50,60,80")
    ap.add_argument("--patch", default="latest",
                    help="patch à analyser ; 'latest' = le plus récent avec assez de compos ; 'all' = tout le set")
    ap.add_argument("--no-current", action="store_true",
                    help="archiver seulement (data/tierlists/<patch>.json), sans remplacer la tier list de l'agent")
    args = ap.parse_args()
    ks = [int(x) for x in args.ks.split(",")]

    df = load_features()
    set_n = int(df["set_number"].max())
    df = df[df["set_number"] == set_n].reset_index(drop=True)
    patch = select_patch(df, args.patch)
    if patch:
        df = df[df["patch"] == patch].reset_index(drop=True)
    print(f"Set {set_n}, patch {patch or 'tous'} : {len(df)} compos")
    unique = {t for t, v in load_traits().items() if v.get("unique")}

    X = board_matrix(df)
    placement = df["placement"].to_numpy(dtype=float)
    train = split_halves(df)
    everyone = np.ones(len(df), dtype=bool)
    top4 = df["top4"].to_numpy()

    results, k_scores = {}, {}
    lab = rule_labels(df)
    results["rule"] = {"labels": lab, "r2": oos_r2(placement, lab, train)}
    for name, fit_mask in (("kmeans_all", everyone), ("kmeans_top4", top4)):
        k, scores = choose_k(X, placement, train, fit_mask, ks)
        k_scores[name] = scores
        results[name] = {
            "labels": kmeans_fit_predict(X, k, fit_mask),
            "r2": kmeans_oos_r2(X, placement, train, fit_mask, k),
            "k": k,
            "stab": (stability_seeds(X, k, fit_mask), stability_halves(df, X, k, fit_mask)),
        }
    base = results["kmeans_top4"]
    merged = merge_variants(df, base["labels"])
    results["kmeans_top4_merged"] = {
        "labels": merged,
        "r2": kmeans_oos_r2(X, placement, train, top4, base["k"], df=df),
        "k": base["k"],
        "stab": (None, None),
    }
    for name, r in results.items():
        r["archetypes"] = describe(df, r["labels"], name, unique)
        r["metrics"] = method_metrics(df, r["labels"], r["archetypes"], r["r2"], *r.get("stab", (None, None)))

    dt = pd.to_datetime(df["game_datetime"], unit="ms")
    extra = {
        "n_boards": len(df),
        "set": set_n,
        "period": f"{dt.min():%d/%m} au {dt.max():%d/%m/%Y}",
        "ari_rule_top4": round(float(adjusted_rand_score(results["rule"]["labels"], results["kmeans_top4"]["labels"])), 3),
    }
    write_report(results, k_scores["kmeans_top4"], extra)

    chosen = results["kmeans_top4_merged"]
    payload = json.dumps(
        {"method": "kmeans_top4_merged", "k": chosen["k"], "set": set_n, "patch": patch, "n_boards": len(df),
         "period": extra["period"], "metrics": chosen["metrics"], "archetypes": chosen["archetypes"]},
        indent=1, ensure_ascii=False) + "\n"
    if patch:
        ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        (ARCHIVE_DIR / f"{patch}.json").write_text(payload)
        (REPORT_PATH.parent / f"tierlist_methods_{patch}.md").write_text(REPORT_PATH.read_text())
    if not args.no_current:
        TIERLIST_PATH.write_text(payload)
        write_public_comparison(json.loads(payload))
    for name in METHODS:
        print(f"{name:<12}", results[name]["metrics"], "k =", results[name].get("k"))
    print("k_scores top4:", k_scores["kmeans_top4"])
    print(f"-> {TIERLIST_PATH.relative_to(ROOT)}, {REPORT_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
