"""Données statiques : objets (Community Dragon) et unités/traits du set courant.

Community Dragon n'a pas encore les champions du Set 19 : les unités et les
traits sont donc **déduits des parties collectées**, puis corrigeables à la
main dans ``data/static/units_overrides.json`` (prioritaire sur la déduction).
Les noms affichés des traits viennent de ``data/static/traits_overrides.json``.

    python -m src.static_data build     # régénère data/static/*.json
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from src.db import DEFAULT_DB, ROOT, connect

STATIC = ROOT / "data" / "static"
CDRAGON_URL = "https://raw.communitydragon.org/latest/cdragon/tft/en_us.json"
CDRAGON_CACHE = STATIC / "cdragon_en_us.json"  # ~25 Mo, non versionné

# Profil des composants : ce que chaque composant apporte à l'objet complet.
COMPONENT_PROFILE = {
    "BFSword": {"ad": 1.0},
    "RecurveBow": {"ad": 0.7, "ap": 0.3},
    "NeedlesslyLargeRod": {"ap": 1.0},
    "TearOfTheGoddess": {"ap": 0.6, "ad": 0.2},
    "SparringGloves": {"ad": 0.3, "ap": 0.3},
    "ChainVest": {"tank": 1.0},
    "NegatronCloak": {"tank": 1.0},
    "GiantsBelt": {"tank": 0.8},
    "Spatula": {},
    "FryingPan": {},
}

# Profil des objets finis, écrit à la main : un objet fini n'est pas la moyenne de ses
# composants (Épée + Larme donne Shojin, un objet de lanceur de sorts AP). Quatre axes :
# ad / ap (dégâts du porteur), tank (encaisser), bruiser (dégâts + survie : omnivamp,
# durabilité, bouclier). Un objet absent de la table retombe sur la moyenne des composants.
ITEM_PROFILE = {
    # carry AD
    "InfinityEdge": {"ad": 1.0}, "Deathblade": {"ad": 1.0}, "KrakensFury": {"ad": 1.0},
    "GiantSlayer": {"ad": 0.8, "ap": 0.2}, "LastWhisper": {"ad": 0.8, "ap": 0.2},
    "RedBuff": {"ad": 0.7, "ap": 0.3}, "StrikersFlail": {"ad": 0.6, "ap": 0.4},
    "Quicksilver": {"ad": 0.6, "ap": 0.4}, "GuinsoosRageblade": {"ad": 0.5, "ap": 0.5},
    # carry AP
    "RabadonsDeathcap": {"ap": 1.0}, "ArchangelsStaff": {"ap": 1.0}, "Morellonomicon": {"ap": 1.0},
    "NashorsTooth": {"ap": 1.0}, "VoidStaff": {"ap": 1.0}, "JeweledGauntlet": {"ap": 0.8, "ad": 0.2},
    "BlueBuff": {"ap": 0.8, "ad": 0.2}, "SpearOfShojin": {"ap": 0.7, "ad": 0.3},
    # bruiser
    "TitansResolve": {"bruiser": 1.0}, "SteraksGage": {"bruiser": 1.0},
    "Bloodthirster": {"bruiser": 0.6, "ad": 0.4}, "EdgeOfNight": {"bruiser": 0.6, "ad": 0.4},
    "HextechGunblade": {"bruiser": 0.6, "ap": 0.4}, "HandOfJustice": {"bruiser": 0.5, "ad": 0.25, "ap": 0.25},
    # tank
    "GargoyleStoneplate": {"tank": 1.0}, "WarmogsArmor": {"tank": 1.0}, "BrambleVest": {"tank": 1.0},
    "DragonsClaw": {"tank": 1.0}, "SunfireCape": {"tank": 1.0}, "Evenshroud": {"tank": 1.0},
    "SteadfastHeart": {"tank": 1.0}, "SpiritVisage": {"tank": 1.0}, "ProtectorsVow": {"tank": 1.0},
    "IonicSpark": {"tank": 1.0}, "AdaptiveHelm": {"tank": 0.6, "ap": 0.4}, "Crownguard": {"tank": 0.5, "ap": 0.5},
    # sans signal de rôle (objets aléatoires, objets de tacticien)
    "ThiefsGloves": {}, "TacticiansCrown": {}, "TacticiansCape": {}, "TacticiansShield": {},
}
AXES = ("ad", "ap", "tank", "bruiser")

# Repli pour les objets sans composants (artefacts, objets de soutien) : tags Community Dragon
TAG_PROFILE = {
    "AttackDamage": {"ad": 1.0}, "AttackSpeed": {"ad": 0.5, "ap": 0.2}, "CritChance": {"ad": 0.4, "ap": 0.2},
    "AbilityPower": {"ap": 1.0}, "Mana": {"ap": 0.5},
    "Armor": {"tank": 1.0}, "MagicResist": {"tank": 1.0}, "Health": {"tank": 0.8},
}
_RADIANT_RE = re.compile(r"_?Radiant$")

TRAIT_MEMBERSHIP_MIN = 0.99  # P(trait présent | unité présente) pour qu'un trait soit à l'unité


# --- noms lisibles ----------------------------------------------------------
def pretty(api_name: str) -> str:
    """'DA_RenataGlasc19' -> 'Renata Glasc' ; 'DA_Akali_TrueDamage19' -> 'Akali True Damage'."""
    s = re.sub(r"^(DA_|TFT\d*_)", "", api_name).replace("_UniqueTrait", "")
    s = re.sub(r"\d+(?=_|$)", "", s).replace("_", " ")
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# --- objets -----------------------------------------------------------------
def fetch_cdragon(force: bool = False) -> dict:
    STATIC.mkdir(parents=True, exist_ok=True)
    if force or not CDRAGON_CACHE.exists():
        r = httpx.get(CDRAGON_URL, timeout=120, follow_redirects=True)
        r.raise_for_status()
        CDRAGON_CACHE.write_bytes(r.content)
    return json.loads(CDRAGON_CACHE.read_text())


def _component_key(api_name: str) -> str:
    return re.sub(r"^(DA_Component_|DA_|TFT_Item_)", "", api_name)


def classify_item(api_name: str, cdragon_item: dict | None) -> dict:
    """Profil AD / AP / tank d'un objet à partir de ses composants."""
    out = {"apiName": api_name, "name": pretty(api_name), "kind": "other", **dict.fromkeys(AXES, 0.0)}
    if "Emblem" in api_name:
        out["kind"] = "emblem"
        out["trait"] = api_name.replace("_Emblem", "")
        return out
    if cdragon_item is None:
        return out
    out["name"] = cdragon_item.get("name") or out["name"]
    comps = cdragon_item.get("composition") or []
    if not comps:
        key = _component_key(api_name)
        if key in COMPONENT_PROFILE:
            out["kind"] = "component"
            out.update({k: float(v) for k, v in COMPONENT_PROFILE[key].items()})
            return out
        out["kind"] = "artifact" if "Artifact" in api_name else "special"
        tags = [t for t in cdragon_item.get("tags") or [] if t in TAG_PROFILE]
        for t in tags:
            for k, v in TAG_PROFILE[t].items():
                out[k] += v / len(tags)
        for k in AXES:
            out[k] = round(out[k], 2)
        return out
    out["kind"] = "completed"
    out["components"] = comps
    key = _component_key(api_name).replace("DA_", "")
    if key in ITEM_PROFILE:
        out.update({k: float(v) for k, v in ITEM_PROFILE[key].items()})
        out["profile_source"] = "table"
    else:
        for c in comps:
            for k, v in COMPONENT_PROFILE.get(_component_key(c), {}).items():
                out[k] += v / len(comps)
        out["profile_source"] = "components"
    for k in AXES:
        out[k] = round(out[k], 2)
    return out


def build_items(conn: sqlite3.Connection, cdragon: dict) -> list[dict]:
    by_name = {i["apiName"]: i for i in cdragon["items"]}
    used = conn.execute(
        "SELECT j.value, COUNT(*) FROM units, json_each(items_json) j GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()
    items = []
    for name, n in used:
        base = _RADIANT_RE.sub("", name)
        if base != name and base in by_name:  # un objet radiant a le profil de son objet de base
            it = {**classify_item(base, by_name[base]), "apiName": name, "kind": "radiant", "base": base}
            it["name"] = f"{it['name']} (radiant)"
        else:
            it = classify_item(name, by_name.get(name))
        it["n_seen"] = n
        items.append(it)
    return items


# --- unités et traits -------------------------------------------------------
def build_traits(conn: sqlite3.Connection) -> list[dict]:
    """Paliers d'activation observés : pour chaque tier_current, le minimum de num_units."""
    rows = conn.execute(
        "SELECT trait_name, tier_current, MIN(num_units), MAX(tier_total), COUNT(*) "
        "FROM traits WHERE tier_current>0 GROUP BY 1, 2 ORDER BY 1, 2"
    ).fetchall()
    by = defaultdict(lambda: {"breakpoints": [], "n_active": 0})
    for name, tier, min_units, tier_total, n in rows:
        t = by[name]
        t["breakpoints"].append(min_units)
        t["tier_total"] = tier_total
        t["n_active"] += n
    names = [r[0] for r in conn.execute("SELECT DISTINCT trait_name FROM traits")]
    return [
        {"apiName": n, "name": pretty(n), "unique": "UniqueTrait" in n or "Seraphine19_" in n,
         **by.get(n, {"breakpoints": [], "n_active": 0})}
        for n in sorted(names)
    ]


def _apply_overrides(rows: list[dict], file: Path, source_field: str | None = None) -> list[dict]:
    """Applique ``{apiName: {champ: valeur}}`` (les clés commençant par _ sont des commentaires)."""
    if not file.exists():
        return rows
    patches = {k: v for k, v in json.loads(file.read_text()).items() if not k.startswith("_")}
    out = []
    for r in rows:
        if r["apiName"] in patches:
            r = {**r, **patches[r["apiName"]]}
            if source_field:
                r[source_field] = "manual"
        out.append(r)
    return out


BRUISER_MIN = 0.25  # part des objets bruiser à partir de laquelle l'unité est bruiser
ROLES = ("carry", "bruiser", "tank")
FRONTLINE_ROLES = ("bruiser", "tank")


def infer_role(ad: float, ap: float, tank: float, bruiser: float) -> str:
    """tank si les objets tank dominent, bruiser si assez d'objets dégâts + survie, sinon carry."""
    total = ad + ap + tank + bruiser
    if total == 0:
        return "carry"
    if tank > max(ad + ap, bruiser):
        return "tank"
    if bruiser / total >= BRUISER_MIN or (tank + bruiser) > ad + ap:
        return "bruiser"
    return "carry"


def build_units(conn: sqlite3.Connection, items: list[dict]) -> list[dict]:
    item_profile = {i["apiName"]: i for i in items}
    boards: dict[tuple, set] = defaultdict(set)
    rarity: dict[str, Counter] = defaultdict(Counter)
    prof: dict[str, Counter] = defaultdict(Counter)  # somme des profils d'objets portés
    n_items: Counter = Counter()
    for m, p, u, r, items_json in conn.execute(
        "SELECT match_id, puuid, character_id, rarity, items_json FROM units"
    ):
        boards[(m, p)].add(u)
        rarity[u][r] += 1
        for it in json.loads(items_json):
            ip = item_profile.get(it)
            if ip and sum(ip.get(k, 0) for k in AXES) > 0:  # objets sans profil ignorés
                n_items[u] += 1
                for k in AXES:
                    prof[u][k] += ip.get(k, 0)

    traits_of: dict[tuple, set] = defaultdict(set)
    for m, p, t in conn.execute("SELECT match_id, puuid, trait_name FROM traits WHERE num_units>0"):
        traits_of[(m, p)].add(t)

    n_boards: Counter = Counter()
    co: Counter = Counter()
    for key, units in boards.items():
        for u in units:
            n_boards[u] += 1
            for t in traits_of.get(key, ()):
                co[(u, t)] += 1

    out = []
    for u in sorted(n_boards):
        traits = sorted(
            t for (uu, t), c in co.items() if uu == u and c / n_boards[u] >= TRAIT_MEMBERSHIP_MIN
        )
        p = prof[u]
        k = max(n_items[u], 1)
        ad, ap, tank, bruiser = (p[a] / k for a in AXES)
        out.append(
            {
                "apiName": u,
                "name": pretty(u),
                "rarity": rarity[u].most_common(1)[0][0],
                "cost": rarity[u].most_common(1)[0][0] + 1,  # hypothèse : rareté 0..4 -> coût 1..5
                "traits": traits,
                "damage": "AP" if ap > ad * 1.15 else "AD" if ad > ap * 1.15 else "hybride",
                "role": infer_role(ad, ap, tank, bruiser),
                "item_profile": {a: round(v, 2) for a, v in zip(AXES, (ad, ap, tank, bruiser))},
                "n_boards": n_boards[u],
                "items_per_board": round(n_items[u] / n_boards[u], 2),
                "source": "inferred",
            }
        )
    return out


# --- chargement (utilisé par features, tierlist, outils de l'agent) -------
def _read(name: str):
    return json.loads((STATIC / name).read_text())


def load_items() -> dict[str, dict]:
    return {i["apiName"]: i for i in _read("items.json")}


def load_traits() -> dict[str, dict]:
    traits = _apply_overrides(_read("traits.json"), STATIC / "traits_overrides.json")
    return {t["apiName"]: t for t in traits}


def trait_name(api_name: str) -> str:
    t = load_traits().get(api_name)
    return t["name"] if t else pretty(api_name)


def load_units() -> dict[str, dict]:
    """Unités déduites, corrigées par data/static/units_overrides.json si présent."""
    units = _apply_overrides(_read("units.json"), STATIC / "units_overrides.json", "source")
    return {u["apiName"]: u for u in units}


def write_review(units: list[dict], traits: list[dict], path: Path) -> None:
    """Fiche de relecture humaine : une table par coût supposé."""
    lines = [
        "# Unités du Set 19 : à relire",
        "",
        "Déduites des parties collectées (`python -m src.static_data build`), puis corrigées par",
        "`units_overrides.json` (coûts et traits relevés sur tftanalytics.com, patch 19.2).",
        "Rôle et dégâts sont déduits des objets portés. Pour corriger une unité :",
        '`"DA_Tibbers19": {"role": "tank"}`. Colonne « source » : `manual` = corrigée à la main.',
        "",
    ]
    tname = {t["apiName"]: t["name"] for t in traits}
    for cost in sorted({u["cost"] for u in units}):
        lines += [f"## Coût {cost}", "", "| unité | traits | rôle | dégâts | profil objets ad/ap/tank/bruiser | compos | source |", "|---|---|---|---|---|---|---|"]
        for u in sorted((u for u in units if u["cost"] == cost), key=lambda u: u["name"]):
            traits = ", ".join(tname.get(t, pretty(t)) for t in u["traits"]) or "?"
            prof = " / ".join(f"{u['item_profile'].get(a, 0):.2f}" for a in AXES)
            lines.append(f"| {u['name']} | {traits} | {u['role']} | {u['damage']} | {prof} | {u['n_boards']} | {u['source']} |")
        lines.append("")
    path.write_text("\n".join(lines))


def build(db: Path = DEFAULT_DB, refresh: bool = False) -> None:
    conn = connect(db)
    cdragon = fetch_cdragon(force=refresh)
    items = build_items(conn, cdragon)
    traits = build_traits(conn)
    traits = _apply_overrides(traits, STATIC / "traits_overrides.json")
    units = _apply_overrides(build_units(conn, items), STATIC / "units_overrides.json", "source")
    STATIC.mkdir(parents=True, exist_ok=True)
    for name, data in (("items.json", items), ("traits.json", traits), ("units.json", units)):
        (STATIC / name).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    write_review(units, traits, STATIC / "UNITS_REVIEW.md")
    overrides = STATIC / "units_overrides.json"
    if not overrides.exists():
        overrides.write_text(json.dumps({"_aide": "apiName -> champs à forcer (cost, role, damage, traits). Voir UNITS_REVIEW.md."}, indent=1, ensure_ascii=False) + "\n")
    kinds = Counter(i["kind"] for i in items)
    print(f"objets : {len(items)} {dict(kinds)}")
    print(f"traits : {len(traits)}")
    print(f"unités : {len(units)} | coûts {dict(sorted(Counter(u['cost'] for u in units).items()))}")
    print(f"         rôles {dict(Counter(u['role'] for u in units))} | dégâts {dict(Counter(u['damage'] for u in units))}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    ap.add_argument("--refresh", action="store_true", help="retélécharger Community Dragon")
    args = ap.parse_args()
    build(args.db, args.refresh)


if __name__ == "__main__":
    main()
