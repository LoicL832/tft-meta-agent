"""Outils de l'agent : des fonctions Python pures qui renvoient du JSON simple.

Le LLM ne calcule rien lui-même : tous les chiffres qu'il cite viennent d'ici.

    infos_unite("kaisa")
    style_compo(["Jinx", "Vi", "Zac", "Yorick"], carry="Jinx")
    compos_meta_proches(style_compo([...])["profil"], k=3)
    style_joueur("Pseudo#EUW", n_parties=20)        # appelle l'API Riot
    chercher_patch_notes("Jinx a-t-elle été nerf ?")  # RAG sur data/patch_notes

``TOOL_SPECS`` décrit les outils au format attendu par Ollama, ``call_tool`` les exécute.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from functools import lru_cache
from statistics import mean
from typing import Any
from urllib.parse import quote

from src.db import DEFAULT_DB, ROOT, connect, load_raw
from src.features import VECTOR_NAMES, Unit, compute_style
from src.static_data import load_traits, load_units
from src.tierlist import ARCHIVE_DIR, TIERLIST_PATH

RANKED_QUEUE = 1100
UNIT_OVERLAP_WEIGHT = 1.0  # poids des unités en commun avec le noyau, quand le profil les donne
TIER_ORDER = "SABCD"

# Poids de chaque dimension du style dans la distance entre deux compos. La stratégie et le
# type de dégâts du carry comptent le plus ; le niveau final compte peu, car il dépend aussi
# du résultat (un joueur éliminé tôt n'a pas pu monter).
STYLE_WEIGHTS = {"reroll": 2.0, "fast9": 2.0, "carry_ap": 1.5, "carry_cost": 1.0,
                 "frontline_share": 0.7, "avg_cost": 0.7, "level": 0.3}


# --- données chargées une fois ----------------------------------------------
@lru_cache(maxsize=1)
def _units() -> dict[str, dict]:
    return load_units()


@lru_cache(maxsize=1)
def _traits() -> dict[str, dict]:
    return load_traits()


@lru_cache(maxsize=1)
def _tierlist() -> dict:
    return json.loads(TIERLIST_PATH.read_text())


PATCHES_PATH = ROOT / "data" / "patches.json"


@lru_cache(maxsize=1)
def _patch_starts() -> tuple[tuple[str, str], ...]:
    """((date ISO de sortie, patch), ...) triés ; vide si data/patches.json manque."""
    if not PATCHES_PATH.exists():
        return ()
    return tuple(sorted((d, p) for p, d in json.loads(PATCHES_PATH.read_text()).items()))


def patch_at(day: str) -> str | None:
    """Patch en ligne à une date ISO (AAAA-MM-JJ)."""
    cur = None
    for start, patch in _patch_starts():
        if start <= day[:10]:
            cur = patch
    return cur


def patch_context(today: str | None = None) -> dict:
    """Patch actuel, patch des données de la tier list et patchs sortis depuis."""
    from datetime import date

    today = today or date.today().isoformat()
    cur = patch_at(today)
    tl = _tierlist().get("patch")
    if not tl:  # tier list d'avant le filtre par patch : patch déduit de la fin de la période
        m = re.search(r"(\d{2})/(\d{2})/(\d{4})\s*$", _tierlist().get("period", ""))
        tl = patch_at(f"{m[3]}-{m[2]}-{m[1]}") if m else None
    depuis = next((d for d, p in _patch_starts() if p == cur), None)
    after = [p for d, p in _patch_starts() if tl and cur and _patch_key(tl) < _patch_key(p) <= _patch_key(cur)]
    return {"patchs_connus": [p for _, p in _patch_starts()],
            "patch_actuel": cur, "depuis": depuis, "patch_tier_list": tl, "patchs_depuis_tier_list": after}


def _patch_key(p: str) -> tuple[int, ...]:
    return tuple(int(x) for x in p.split("."))


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


@lru_cache(maxsize=1)
def _name_index() -> dict[str, str]:
    """Nom normalisé -> apiName (nom affiché, apiName sans préfixe, alias courants)."""
    idx = {}
    for api, u in _units().items():
        idx[_norm(u["name"])] = api
        idx[_norm(re.sub(r"^DA_|19", "", api))] = api
    idx.update({"akali": "DA_AkaliKDA19", "kdaakali": "DA_AkaliKDA19", "akalikda": "DA_AkaliKDA19",
                "nunuwillump": "DA_Nunu19", "mundo": "DA_DrMundo19", "baron": "DA_BaronNashor19",
                "mf": "DA_MissFortune19", "tf": "DA_TwistedFate19"})
    return idx


def resolve_unit(name: str) -> tuple[str | None, list[str]]:
    """apiName d'une unité écrite librement, ou (None, suggestions)."""
    key = _norm(name)
    idx = _name_index()
    if key in idx:
        return idx[key], []
    close = difflib.get_close_matches(key, idx.keys(), n=3, cutoff=0.75)
    if len(close) >= 1 and (len(close) == 1 or idx[close[0]] == idx[close[-1]]):
        return idx[close[0]], []
    return None, sorted({_units()[idx[c]]["name"] for c in close})


def unit_name(api: str) -> str:
    return _units().get(api, {}).get("name", api)


def trait_name(api: str) -> str:
    return _traits().get(api, {}).get("name", api)


# --- infos_unite -------------------------------------------------------------
def infos_unite(nom: str) -> dict:
    """Coût, traits, rôle et type de dégâts d'une unité du set courant."""
    api, suggestions = resolve_unit(nom)
    if api is None:
        return {"erreur": f"unité inconnue : {nom!r}", "suggestions": suggestions}
    u = _units()[api]
    return {
        "unite": u["name"],
        "cout": u["cost"],
        "traits": [trait_name(t) for t in u["traits"]],
        "role": u["role"],
        "degats": u["damage"],
        "compos_observees": u.get("n_boards"),
    }


# --- style d'une compo ------------------------------------------------------
_STARS_RE = re.compile(r"^\s*(.+?)\s*(?:[\*x]\s*([1-4])|([1-4])\s*\*|\s([1-4])\s*(?:etoiles?|étoiles?|stars?))\s*$",
                       re.IGNORECASE)


def _parse_unit_spec(spec: str) -> tuple[str, int]:
    """'Jinx*3', 'Jinx 3*', 'Jinx 3 étoiles' -> ('Jinx', 3) ; 'Jinx' -> ('Jinx', 2)."""
    m = _STARS_RE.match(spec)
    if not m:
        return spec.strip(), 2
    return m.group(1), int(next(g for g in m.groups()[1:] if g))


def _active_traits(apis: list[str]) -> list[tuple[str, int, int]]:
    """(trait, palier atteint, nombre d'unités) des traits actifs, hors emblèmes."""
    counts = Counter(t for a in set(apis) for t in _units()[a]["traits"])
    out = []
    for t, n in counts.items():
        bps = _traits().get(t, {}).get("breakpoints") or [1]
        tier = sum(n >= b for b in bps)
        if tier and not _traits().get(t, {}).get("unique"):
            out.append((t, tier, n))
    return out


def _style_dict(style, apis: list[str]) -> dict:
    vec = dict(zip(VECTOR_NAMES, (round(v, 3) for v in style.vector())))
    return {
        "strategie": style.strategy,
        "carry": unit_name(style.carry) if style.carry else None,
        "carry_cout": style.carry_cost,
        "carry_degats": style.carry_damage,
        "carry_etoiles": style.carry_stars,
        "part_frontline": style.frontline_share,
        "cout_moyen": style.avg_cost,
        "niveau": style.level,
        "traits_principaux": [trait_name(t) for t in style.main_traits],
        "unites": [unit_name(a) for a in apis],
        "vecteur": vec,
    }


def style_compo(unites: list[str], carry: str | None = None, niveau: int | None = None) -> dict:
    """Profil de style d'une compo décrite par le joueur.

    unites : noms libres, étoiles optionnelles ('Jinx*3', 'Vi 2*'). Sans objets connus,
    le carry est celui donné par ``carry``, sinon l'unité la plus étoilée puis la plus chère.
    niveau : par défaut, le nombre d'unités (une unité par emplacement).
    """
    apis, inconnues, units = [], [], []
    carry_api = resolve_unit(carry)[0] if carry else None
    for spec in unites:
        name, stars = _parse_unit_spec(spec)
        api, sugg = resolve_unit(name)
        if api is None:
            inconnues.append({"nom": name, "suggestions": sugg})
            continue
        u = _units()[api]
        items = ["carry"] * 3 if api == carry_api else []  # le carry désigné porte les objets
        units.append(Unit(api, stars, items, u["cost"], u["role"], u["damage"]))
        apis.append(api)
    if not units:
        return {"erreur": "aucune unité reconnue", "inconnues": inconnues}
    level = niveau or min(max(len(units), 1), 10)
    style = compute_style(units, level, _active_traits(apis))
    out = {"profil": _style_dict(style, apis)}
    if carry and carry_api is None:
        out["avertissement"] = f"carry {carry!r} non reconnu : carry déduit des étoiles et du coût"
    if inconnues:
        out["inconnues"] = inconnues
    return out


# --- compos de la méta proches d'un profil --------------------------------
def _vector(profil: dict) -> dict[str, float]:
    """Vecteur de style à partir d'un profil (celui de style_compo / style_joueur, ou partiel)."""
    vec = profil.get("vecteur") or profil.get("vector")
    if isinstance(vec, list):
        vec = dict(zip(VECTOR_NAMES, vec))
    if isinstance(vec, dict) and all(k in vec for k in VECTOR_NAMES):
        return {k: float(vec[k]) for k in VECTOR_NAMES}
    # profil partiel donné à la main : on complète avec des valeurs moyennes
    strat = profil.get("strategie") or profil.get("strategy")
    dmg = profil.get("carry_degats") or profil.get("carry_damage")
    return {
        "reroll": 1.0 if strat == "reroll" else 0.0,
        "fast9": 1.0 if strat == "fast9" else 0.0,
        "carry_ap": {"AP": 1.0, "AD": 0.0}.get(dmg, 0.5),
        "carry_cost": float(profil.get("carry_cout", 4)) / 7,
        "frontline_share": float(profil.get("part_frontline", 0.45)),
        "avg_cost": float(profil.get("cout_moyen", 3.2)) / 7,
        "level": float(profil.get("niveau", 8)) / 10,
    }


def style_distance(a: dict[str, float], b: dict[str, float]) -> float:
    return sum(STYLE_WEIGHTS[k] * (a[k] - b[k]) ** 2 for k in VECTOR_NAMES) ** 0.5


def _archetype_summary(a: dict) -> dict:
    return {
        "compo": a["name"],
        "tier": a["tier"],
        "placement_moyen": a["avg_placement"],
        "top4": f"{round(a['top4_rate'] * 100)} %",
        "top4_ic95": [f"{round(x * 100)} %" for x in a["top4_ci95"]],
        "victoire": f"{round(a['win_rate'] * 100)} %",
        "nb_compos": a["n"],
        "strategie": a["style"]["strategy"],
        "carry_degats": a["style"]["carry_damage"],
        "noyau": [unit_name(u) for u in a["core_units"][:7]],
    }


def _overlap(units: set[str], core: list[str]) -> float:
    """Part du noyau de l'archétype présente dans la compo (0 à 1)."""
    return len(units & set(core)) / len(core) if core else 0.0


STRATEGIES = ("reroll", "fast8", "fast9")


def compos_meta_proches(profil: dict | None = None, k: int = 3, tier_min: str = "B",
                        strategie: str | None = None, degats: str | None = None) -> dict:
    """Les k archétypes de la tier list les plus proches, parmi ceux de tier ≥ tier_min.

    Score = distance de style, moins un bonus pour les unités du noyau déjà présentes dans
    la compo (si le profil liste ses unités). Pour une compo d'un ancien set, aucune unité
    ne correspond et seul le style compte.

    `strategie` et `degats` servent quand le joueur veut essayer autre chose que d'habitude :
    seuls les archétypes qui les respectent sont gardés, la cible prend ces valeurs, et le
    bonus des unités déjà jouées est retiré. Le reste du profil sert toujours au classement.
    """
    profil = profil or {}
    strategie = (strategie or "").strip().lower() or None
    degats = (degats or "").strip().upper() or None
    if strategie and strategie not in STRATEGIES:
        return {"erreur": f"strategie inconnue : {strategie}", "valeurs": list(STRATEGIES)}
    if degats and degats not in ("AD", "AP"):
        return {"erreur": f"degats inconnus : {degats}", "valeurs": ["AD", "AP"]}
    tl = _tierlist()
    target = _vector(profil)
    if strategie:
        target["reroll"] = 1.0 if strategie == "reroll" else 0.0
        target["fast9"] = 1.0 if strategie == "fast9" else 0.0
    if degats:
        target["carry_ap"] = 1.0 if degats == "AP" else 0.0
    changement = bool(strategie or degats)
    units = set() if changement else {
        a for a in (resolve_unit(u)[0] for u in profil.get("unites") or []) if a}

    def keep(a: dict) -> bool:
        return ((not strategie or a["style"]["strategy"] == strategie)
                and (not degats or a["style"]["carry_damage"] == degats))

    def score(a: dict) -> float:
        return style_distance(target, a["style"]["vector"]) - UNIT_OVERLAP_WEIGHT * _overlap(units, a["core_units"])

    tier_min = (tier_min or "D").upper()[:1]
    allowed = TIER_ORDER[: TIER_ORDER.index(tier_min) + 1] if tier_min in TIER_ORDER else TIER_ORDER
    scored = sorted(
        ((score(a), a) for a in tl["archetypes"] if a["tier"] in allowed and keep(a)),
        key=lambda x: (x[0], x[1]["avg_placement"]),
    )
    return {
        "source": f"tier list maison, Set {tl['set']}, {tl['n_boards']} compos ({tl['period']})",
        "tiers_retenus": list(allowed),
        "filtres": {k: v for k, v in (("strategie", strategie), ("degats", degats)) if v},
        "nb_resultats": len(scored[: max(1, int(k))]),
        "compos": [
            {**_archetype_summary(a), "distance_style": round(style_distance(target, a["style"]["vector"]), 3),
             "unites_du_noyau_deja_jouees": round(_overlap(units, a["core_units"]), 2)}
            for _, a in scored[: max(1, int(k))]
        ],
        **({"note": "aucune compo de la tier list ne respecte ces filtres à ce tier : "
                    "essaie un tier_min plus bas"} if not scored else {}),
    }


# --- tier list --------------------------------------------------------------
PLAYER_LEVEL = "Challenger, Grandmaster et Master (EUW) uniquement"
TRIS = {"placement": lambda a: a["avg_placement"], "top4": lambda a: -a["top4_rate"],
        "victoire": lambda a: -a["win_rate"], "popularite": lambda a: -a["n"]}


def _tokens(s: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9&]+", s.lower()) if len(t) > 1}


def tier_list(tier: str | None = None, unite: str | None = None, nom: str | None = None,
              tri: str = "placement", k: int = 10) -> dict:
    """Compos de la tier list maison, filtrées par tier, par unité ou par nom, avec leurs stats."""
    tl = _tierlist()
    archs = list(tl["archetypes"])
    if tri not in TRIS:
        return {"erreur": f"tri inconnu : {tri}", "valeurs": list(TRIS)}
    filtres = {}
    if tier:
        if tier.strip().upper() not in ("S", "A", "B", "C", "D"):
            return {"erreur": f"tier inconnu : {tier} (S, A, B, C ou D)", "niveau_des_joueurs": PLAYER_LEVEL}
        archs = [a for a in archs if a["tier"] == tier.strip().upper()]
        filtres["tier"] = tier.strip().upper()
    if unite:
        api, sugg = resolve_unit(unite)
        if api is None:
            return {"erreur": f"unité inconnue : {unite}", "suggestions": sugg}
        archs = [a for a in archs if a["carry"] == api or api in a["core_units"]]
        filtres["unite"] = unit_name(api)
    ranked = sorted(archs, key=TRIS[tri])
    if nom:
        q = _tokens(nom)
        scored = [(len(q & _tokens(a["name"])) / len(q), a) for a in ranked] if q else []
        best = max((x for x, _ in scored), default=0)
        ranked = [a for x, a in scored if x == best and best >= 0.5]
        filtres["nom"] = nom
    tiers = Counter(a["tier"] for a in tl["archetypes"])
    return {
        "source": f"tier list maison, Set {tl['set']}, {tl['n_boards']} compos ({tl['period']})",
        "patch_des_donnees": patch_context().get("patch_tier_list"),
        "niveau_des_joueurs": PLAYER_LEVEL,
        "nb_compos_par_tier": {t: tiers[t] for t in sorted(tiers)},
        "nb_archetypes": len(tl["archetypes"]),
        "filtres": filtres, "tri": tri, "nb_resultats": len(ranked),
        "compos": [_archetype_summary(a) for a in ranked[: max(1, int(k))]],
        **({"note": "aucune compo de la tier list ne correspond"} if not ranked else {}),
    }


# --- évolution de la méta entre deux patchs ---------------------------------
MATCH_MIN_JACCARD = 0.4  # deux archétypes de patchs différents sont « la même compo » : même unité phare, noyaux proches


def _archive(patch: str) -> dict | None:
    path = ARCHIVE_DIR / f"{patch}.json"
    return json.loads(path.read_text()) if path.exists() else None


def _archived_patches() -> list[str]:
    return sorted((p.stem for p in ARCHIVE_DIR.glob("*.json")), key=lambda p: tuple(int(x) for x in p.split(".")))


def match_archetypes(old: list[dict], new: list[dict]) -> list[tuple[dict | None, dict | None]]:
    """Paires (ancien, nouveau) : même unité phare et noyaux les plus proches (Jaccard >= 0,4).
    Une compo sans partenaire est apparue (None, a) ou a disparu (a, None)."""
    pairs, used = [], set()
    for a in sorted(new, key=lambda x: -x["n"]):
        best, score = None, MATCH_MIN_JACCARD
        for i, b in enumerate(old):
            if i in used or b["carry"] != a["carry"]:
                continue
            ua, ub = set(a["core_units"]), set(b["core_units"])
            j = len(ua & ub) / len(ua | ub) if ua | ub else 0
            if j >= score:
                best, score = i, j
        if best is None:
            pairs.append((None, a))
        else:
            used.add(best)
            pairs.append((old[best], a))
    pairs += [(b, None) for i, b in enumerate(old) if i not in used]
    return pairs


def _evo_stats(a: dict) -> dict:
    return {"tier": a["tier"], "placement_moyen": a["avg_placement"], "top4": f"{round(a['top4_rate'] * 100)} %",
            "nb_compos": a["n"]}


def evolution_meta(unite: str | None = None, nom: str | None = None, avant: str | None = None,
                   apres: str | None = None, k: int = 8) -> dict:
    """Ce qui a changé dans la tier list entre deux patchs (par défaut les deux derniers archivés)."""
    patches = _archived_patches()
    if len(patches) < 2 and not (avant and apres):
        return {"erreur": "une seule tier list archivée : pas de comparaison possible", "patchs": patches}
    avant, apres = avant or patches[-2], apres or patches[-1]
    old, new = _archive(avant), _archive(apres)
    if not old or not new:
        return {"erreur": f"tier list introuvable pour {avant if not old else apres}", "patchs": patches}
    pairs = match_archetypes(old["archetypes"], new["archetypes"])
    if unite:
        api, sugg = resolve_unit(unite)
        if api is None:
            return {"erreur": f"unité inconnue : {unite}", "suggestions": sugg}
        pairs = [(o, n) for o, n in pairs if any(x and (x["carry"] == api or api in x["core_units"]) for x in (o, n))]
    if nom:
        q = _tokens(nom)
        pairs = [(o, n) for o, n in pairs
                 if q and any(x and len(q & _tokens(x["name"])) / len(q) >= 0.5 for x in (o, n))]
    rows = []
    for o, n in pairs:
        row = {"compo": (n or o)["name"], "noyau": [unit_name(u) for u in (n or o)["core_units"][:5]]}
        if o:
            row[avant] = _evo_stats(o)
        if n:
            row[apres] = _evo_stats(n)
        if o and n:
            row["evolution_placement"] = round(n["avg_placement"] - o["avg_placement"], 2)
            row["evolution_top4_points"] = round((n["top4_rate"] - o["top4_rate"]) * 100)
            row["statut"] = "monte" if row["evolution_placement"] <= -0.2 else (
                "baisse" if row["evolution_placement"] >= 0.2 else "stable")
        else:
            row["statut"] = "nouvelle" if n else "disparue"
        rows.append(row)
    rows.sort(key=lambda r: -abs(r.get("evolution_placement", 0)) if r["statut"] in ("monte", "baisse", "stable")
              else -((r.get(apres) or r.get(avant))["nb_compos"]) / 1000)
    return {
        "patchs": [avant, apres],
        "sources": {avant: f"{old['n_boards']} compos ({old['period']})", apres: f"{new['n_boards']} compos ({new['period']})"},
        "note": "placement moyen : plus bas = mieux ; une compo « nouvelle » n'a pas d'équivalent au patch précédent",
        "nb_compos_par_statut": dict(Counter(r["statut"] for r in rows)),
        "compos": rows[: max(1, int(k))],
    }


# --- style d'un joueur (API Riot) -------------------------------------------
def style_from_participant(p: dict) -> tuple[Any, list[str]]:
    """Style d'un participant tel que renvoyé par tft-match-v1."""
    units, apis = [], []
    for u in p.get("units", []):
        st = _units().get(u["character_id"], {})
        units.append(Unit(u["character_id"], u.get("tier") or 1, u.get("itemNames", []),
                          st.get("cost", 0), st.get("role", "?"), st.get("damage", "?")))
        apis.append(u["character_id"])
    traits = [(t["name"], t.get("style", 0), t.get("num_units", 0)) for t in p.get("traits", [])
              if t.get("tier_current", 0) > 0 and not _traits().get(t["name"], {}).get("unique")]
    return compute_style(units, p.get("level", 0), traits), apis


DEFAULT_TAG = "EUW"


def parse_riot_id(riot_id: str) -> tuple[str, str, bool]:
    """(pseudo, tag, tag_ajouté). Sans #TAG, on suppose #EUW (serveur de la base)."""
    name, _, tag = riot_id.strip().partition("#")
    name, tag = name.strip(), tag.strip()
    if not name:
        raise ValueError("Riot ID attendu au format Pseudo#TAG")
    return name, tag or DEFAULT_TAG, not tag


def _account(client, riot_id: str) -> dict | None:
    name, tag, _ = parse_riot_id(riot_id)
    return client._get(client.region, f"/riot/account/v1/accounts/by-riot-id/{quote(name)}/{quote(tag)}",
                       "account-by-riot-id")


def style_joueur(riot_id: str, n_parties: int = 20, client=None, db=DEFAULT_DB) -> dict:
    """Style dominant d'un joueur sur ses dernières parties classées (API Riot).

    Les parties déjà en base sont relues sans requête ; les autres sont téléchargées
    mais pas enregistrées (elles fausseraient la tier list, construite sur le haut niveau).
    """
    own_client = client is None
    if own_client:
        from src.riot_client import RiotClient
        client = RiotClient()
    try:
        name, tag, tag_added = parse_riot_id(riot_id)
        acc = _account(client, riot_id)
        if not acc:
            return {"erreur": f"joueur introuvable : {name}#{tag}"
                    + (f" (tag #{tag} ajouté par défaut : demande au joueur son tag exact)" if tag_added else "")}
        puuid = acc["puuid"]
        conn = connect(db)
        games = []
        for mid in client.match_ids(puuid, count=min(int(n_parties) * 2, 60)):
            data = load_raw(conn, mid) or client.match(mid)
            if not data or data["info"].get("queue_id") != RANKED_QUEUE:
                continue
            p = next((x for x in data["info"]["participants"] if x["puuid"] == puuid), None)
            if p:
                games.append((p, data["info"]))
            if len(games) >= n_parties:
                break
    finally:
        if own_client:
            client.close()
    if not games:
        return {"erreur": "aucune partie classée récente pour ce joueur"}

    parsed = [style_from_participant(p) for p, _ in games]
    styles = [(st, p) for (st, _), (p, _) in zip(parsed, games)]
    strat = Counter(s.strategy for s, _ in styles)
    dmg = Counter(s.carry_damage for s, _ in styles)
    carries = Counter(unit_name(s.carry) for s, _ in styles if s.carry)
    vec = {k: round(mean(s.vector()[i] for s, _ in styles), 3) for i, k in enumerate(VECTOR_NAMES)}
    n = len(styles)
    dominant = strat.most_common(1)[0]
    return {
        "joueur": f"{acc.get('gameName', riot_id.split('#')[0])}#{acc.get('tagLine', riot_id.split('#')[-1])}",
        "parties_analysees": n,
        "profil": {
            "strategie": dominant[0],
            "part_strategie": round(dominant[1] / n, 2),
            "strategies": {k: round(v / n, 2) for k, v in strat.most_common()},
            "carry_degats": dmg.most_common(1)[0][0],
            "degats": {k: round(v / n, 2) for k, v in dmg.most_common()},
            "carrys_favoris": [c for c, _ in carries.most_common(3)],
            "vecteur": vec,
        },
        "placement_moyen": round(mean(p["placement"] for _, p in styles), 2),
        "top4": f"{round(100 * sum(p['placement'] <= 4 for _, p in styles) / n)} %",
        "sets": sorted({info.get("tft_set_number") for _, info in games}),
        "parties_par_patch": dict(Counter(_game_patch(info) for _, info in games).most_common()),
        "compos_jouees": played_archetypes([set(apis) for _, apis in parsed], [p["placement"] for p, _ in games]),
    }


def _game_patch(info: dict) -> str:
    from datetime import datetime, timezone

    ts = info.get("game_datetime")
    day = datetime.fromtimestamp(ts / 1000, timezone.utc).date().isoformat() if ts else ""
    return patch_at(day) or "inconnu"


MIN_ARCHETYPE_OVERLAP = 0.5  # part du noyau à avoir sur le plateau pour rattacher une partie à un archétype


def played_archetypes(boards: list[set[str]], placements: list[int], k: int = 3) -> list[dict]:
    """Archétypes de la tier list les plus joués par un joueur, avec ses résultats dessus."""
    by_arch: dict[str, list[int]] = {}
    archs = {a["id"]: a for a in _tierlist()["archetypes"]}
    for units, place in zip(boards, placements):
        best = max(archs.values(), key=lambda a: _overlap(units, a["core_units"]), default=None)
        if best and _overlap(units, best["core_units"]) >= MIN_ARCHETYPE_OVERLAP:
            by_arch.setdefault(best["id"], []).append(place)
    out = []
    for aid, places in sorted(by_arch.items(), key=lambda kv: -len(kv[1]))[:k]:
        a = archs[aid]
        summ = _archetype_summary(a)
        out.append({
            "compo": summ["compo"], "tier": summ["tier"], "strategie": summ["strategie"],
            "carry_degats": summ["carry_degats"], "noyau": summ["noyau"],
            "stats_de_l_archetype": {k2: summ[k2] for k2 in ("placement_moyen", "top4", "victoire", "nb_compos")},
            "resultats_du_joueur": {"parties": len(places), "placement_moyen": round(mean(places), 2),
                                    "top4": f"{round(100 * sum(x <= 4 for x in places) / len(places))} %"},
        })
    return out


# --- patch notes (RAG) ------------------------------------------------------
def chercher_patch_notes(question: str = "", unites: list[str] | None = None,
                         patchs: list[str] | None = None, k: int = 5) -> dict:
    """Passages des patch notes, chacun avec sa citation (patch, mi-patch, section, sujet)."""
    from src.rag import default_index

    passages = default_index().search(question, sujets=unites or [], patchs=patchs or [], k=int(k))
    if not passages:
        return {"passages": [], "remarque": "aucun passage trouvé dans les patch notes disponibles"}
    return {"patchs_disponibles": sorted({c.patch for c in default_index().chunks}), "passages": passages}


# --- description pour Ollama ------------------------------------------------
TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "evolution_meta",
        "description": "Ce qui a changé dans la tier list entre deux patchs, mesuré sur les parties : compos qui "
                       "montent, baissent, apparaissent ou disparaissent. Par défaut, les deux derniers patchs.",
        "parameters": {"type": "object", "properties": {
            "unite": {"type": "string", "description": "seulement les compos avec cette unité"},
            "nom": {"type": "string", "description": "seulement la compo de ce nom"},
            "avant": {"type": "string", "description": "patch de départ, ex. 19.1"},
            "apres": {"type": "string", "description": "patch d'arrivée, ex. 19.2"},
            "k": {"type": "integer", "description": "nombre de compos (défaut 8)"}}}}},
    {"type": "function", "function": {
        "name": "tier_list",
        "description": "Compos de la tier list maison avec leurs stats (tier, placement moyen, top 4, victoire, "
                       "nombre de compos), et le nombre de compos par tier. Pour une question sur une compo "
                       "nommée, sur une unité dans la méta ou sur les meilleures compos.",
        "parameters": {"type": "object", "properties": {
            "tier": {"type": "string", "enum": ["S", "A", "B", "C", "D"]},
            "unite": {"type": "string", "description": "unité présente dans le noyau ou carry de la compo"},
            "nom": {"type": "string", "description": "nom de la compo, ex. « Pyke Juggernaut / Trickshot »"},
            "tri": {"type": "string", "enum": list(TRIS), "description": "défaut : placement moyen"},
            "k": {"type": "integer", "description": "nombre de compos (défaut 10)"}}}}},
    {"type": "function", "function": {
        "name": "infos_unite",
        "description": "Coût, traits, rôle (carry/bruiser/tank) et type de dégâts (AP/AD) d'une unité du set courant.",
        "parameters": {"type": "object", "required": ["nom"], "properties": {
            "nom": {"type": "string", "description": "nom de l'unité, ex. 'Kai'Sa'"}}}}},
    {"type": "function", "function": {
        "name": "style_compo",
        "description": "Profil de style (reroll / fast8 / fast9, carry AP ou AD, frontline) d'une compo décrite "
                       "par une liste d'unités, par exemple une ancienne compo du joueur.",
        "parameters": {"type": "object", "required": ["unites"], "properties": {
            "unites": {"type": "array", "items": {"type": "string"},
                       "description": "unités, étoiles optionnelles : ['Jinx*3', 'Vi', 'Zac']. Si le joueur dit "
                                      "jouer reroll une unité, marque-la 3 étoiles (ex. 'Annie*3')"},
            "carry": {"type": "string", "description": "unité qui porte les objets, si connue"},
            "niveau": {"type": "integer", "description": "niveau du joueur, si connu"}}}}},
    {"type": "function", "function": {
        "name": "style_joueur",
        "description": "Style dominant d'un joueur sur ses dernières parties classées, à partir de son Riot ID. Renvoie aussi les compos de la tier list qu'il a le plus jouées (compos_jouees, avec ses résultats dessus) et le patch de ses parties (parties_par_patch).",
        "parameters": {"type": "object", "required": ["riot_id"], "properties": {
            "riot_id": {"type": "string", "description": "format Pseudo#TAG ; sans tag, #EUW est ajouté"},
            "n_parties": {"type": "integer", "description": "nombre de parties (défaut 20)"}}}}},
    {"type": "function", "function": {
        "name": "compos_meta_proches",
        "description": "Les k compos de la tier list maison les plus proches d'un profil de style, avec leurs "
                       "statistiques (placement moyen, top 4, victoire). Passe le 'profil' renvoyé par "
                       "style_compo ou style_joueur. Si le joueur veut essayer un autre style que "
                       "d'habitude, donne aussi 'strategie' et/ou 'degats' : seules les compos qui les "
                       "respectent sont proposées.",
        "parameters": {"type": "object", "properties": {
            "profil": {"type": "object", "description": "profil de style (champ 'profil' d'un autre outil)"},
            "k": {"type": "integer", "description": "nombre de compos (défaut 3)"},
            "tier_min": {"type": "string", "description": "tier minimum S, A, B, C ou D (défaut B)"},
            "strategie": {"type": "string", "enum": list(STRATEGIES),
                          "description": "stratégie voulue, seulement si le joueur veut changer de style"},
            "degats": {"type": "string", "enum": ["AD", "AP"],
                       "description": "type de dégâts du carry voulu, seulement si le joueur veut changer"}}}}},
    {"type": "function", "function": {
        "name": "chercher_patch_notes",
        "description": "Cherche dans les patch notes officielles (patchs du set courant). Renvoie des passages, "
                       "chacun avec sa citation (patch, mi-patch, section). À utiliser pour savoir si une unité, "
                       "un trait ou un objet a été modifié, et pour citer le patch.",
        "parameters": {"type": "object", "properties": {
            "question": {"type": "string", "description": "question en langage naturel"},
            "unites": {"type": "array", "items": {"type": "string"},
                       "description": "unités, traits ou objets visés, ex. ['Jinx', 'Jazz']"},
            "patchs": {"type": "array", "items": {"type": "string"}, "description": "ex. ['19.2']"},
            "k": {"type": "integer", "description": "nombre de passages sans sujet nommé (défaut 5)"}}}}},
]

TOOLS = {"infos_unite": infos_unite, "style_compo": style_compo, "style_joueur": style_joueur,
         "compos_meta_proches": compos_meta_proches, "chercher_patch_notes": chercher_patch_notes,
         "tier_list": tier_list, "evolution_meta": evolution_meta}


def call_tool(name: str, arguments: dict | str | None) -> dict:
    """Exécute un outil ; toute erreur est renvoyée au LLM sous forme de JSON."""
    if name not in TOOLS:
        return {"erreur": f"outil inconnu : {name}", "outils": sorted(TOOLS)}
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            return {"erreur": "arguments JSON invalides"}
    try:
        return TOOLS[name](**(arguments or {}))
    except TypeError as e:
        return {"erreur": f"arguments invalides pour {name} : {e}"}
    except Exception as e:  # noqa: BLE001 - l'agent doit voir l'erreur, pas planter
        return {"erreur": f"{type(e).__name__} : {e}"}
