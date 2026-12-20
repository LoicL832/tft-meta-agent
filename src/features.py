"""Profil de style de chaque compo (un participant d'une partie).

    python -m src.features      # écrit data/features.parquet

Features (section 7 du brief) :
- carry principal : unité qui porte le plus d'objets (puis la plus étoilée, puis la plus chère),
  avec son coût, son type de dégâts (AP/AD) et son rôle ;
- stratégie de niveau : ``reroll`` (carry de coût ≤ 3 en 3 étoiles, ou au moins deux
  unités de coût ≤ 3 en 3 étoiles), sinon ``fast9`` (carry à 5 coûts ou au moins deux
  unités à 5 coûts) ou ``fast8``. Le niveau final n'est volontairement pas utilisé : un
  joueur éliminé tôt n'a pas pu monter, ce qui confondrait style et résultat ;
- traits principaux actifs ; part de frontline (bruisers + tanks) ; niveau final ; coût moyen.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd

from src.db import DEFAULT_DB, ROOT, connect, patch_of, patch_starts
from src.static_data import FRONTLINE_ROLES, load_traits, load_units

FEATURES_PATH = ROOT / "data" / "features.parquet"
REROLL_MAX_COST = 3
MAX_COST = 7  # Baron Nashor, Rakan, Smeech, Sona


@dataclass
class Unit:
    character_id: str
    tier: int
    items: list[str]
    cost: int
    role: str
    damage: str


@dataclass
class Style:
    """Profil de style : ce que l'agent compare entre deux compos."""

    strategy: str            # reroll | fast8 | fast9
    carry: str | None
    carry_cost: int
    carry_damage: str        # AP | AD | hybride | ?
    carry_stars: int
    frontline_share: float
    level: int
    avg_cost: float
    main_traits: list[str] = field(default_factory=list)
    anchor: str | None = None  # unité phare (identité de la compo, pour nommer et regrouper)

    def vector(self) -> list[float]:
        """Vecteur numérique pour mesurer la proximité de style (toutes les valeurs dans [0, 1])."""
        dmg = {"AP": 1.0, "AD": 0.0}.get(self.carry_damage, 0.5)
        return [
            1.0 if self.strategy == "reroll" else 0.0,
            1.0 if self.strategy == "fast9" else 0.0,
            dmg,
            self.carry_cost / MAX_COST,
            self.frontline_share,
            self.avg_cost / MAX_COST,
            min(self.level, 10) / 10,
        ]


VECTOR_NAMES = ["reroll", "fast9", "carry_ap", "carry_cost", "frontline_share", "avg_cost", "level"]


CARRY_PLACEHOLDER = "carry"  # objet fictif : style_compo l'attribue au carry désigné par le joueur


def _item_profiles() -> dict[str, dict]:
    global _ITEMS
    if _ITEMS is None:
        from src.static_data import load_items
        _ITEMS = load_items()
    return _ITEMS


_ITEMS: dict[str, dict] | None = None


def offense(items: list[str]) -> float:
    """Poids offensif des objets portés : AD + AP, plus la moitié de la part « bruiser »."""
    total = 0.0
    for it in items:
        if it == CARRY_PLACEHOLDER:
            total += 1.0
            continue
        p = _item_profiles().get(it) or {}
        total += p.get("ad", 0.0) + p.get("ap", 0.0) + 0.5 * p.get("bruiser", 0.0)
    return round(total, 3)


def pick_carry(units: list[Unit]) -> Unit | None:
    """Le carry porte le plus d'objets offensifs. Sans aucun objet offensif sur le plateau
    (compo saisie à la main), on prend l'unité la plus étoilée, puis la plus chère.

    Avant le 17/12/2026, on prenait l'unité au plus grand nombre d'objets, quels qu'ils soient :
    un tank couvert d'objets défensifs pouvait devenir le carry (défaut trouvé en évaluation)."""
    candidates = [u for u in units if u.cost > 0]  # les invocations (coût 0) ne sont pas des carrys
    if not candidates:
        return None
    if any(offense(u.items) > 0 for u in candidates):
        return max(candidates, key=lambda u: (offense(u.items), u.tier, u.cost))
    return max(candidates, key=lambda u: (u.tier, u.cost))


BONUS_UNIT_COST = 7  # unités 7 coûts (Baron Nashor, Rakan, Smeech, Sona) : jamais unité phare


def pick_anchor(units: list[Unit]) -> Unit | None:
    """Unité phare : celle qui porte le plus d'objets, puis la plus étoilée, puis la plus chère.
    Elle donne son nom à la compo (Annie reroll reste « Annie » même si Annie porte des objets
    de tank), alors que le carry offensif dit si la compo fait des dégâts AD ou AP.
    Les unités 7 coûts sont exclues : c'est un bonus de fin de partie qu'on ajoute à sa compo, pas ce
    qui la définit, et ne les avoir que si l'on a survécu longtemps gonflerait les chiffres de la compo."""
    candidates = [u for u in units if 0 < u.cost < BONUS_UNIT_COST] or [u for u in units if u.cost > 0]
    return max(candidates, key=lambda u: (len(u.items), u.tier, u.cost)) if candidates else None


def compute_style(units: list[Unit], level: int, active_traits: list[tuple[str, int, int]]) -> Style:
    """active_traits : (trait, style, num_units) des traits actifs."""
    carry = pick_carry(units)
    shop_units = [u for u in units if u.cost > 0]
    low_3stars = [u for u in shop_units if u.tier >= 3 and u.cost <= REROLL_MAX_COST]
    if carry and ((carry.tier >= 3 and carry.cost <= REROLL_MAX_COST) or len(low_3stars) >= 2):
        strategy = "reroll"
    else:
        n_five = sum(u.cost >= 5 for u in shop_units)
        strategy = "fast9" if (carry and carry.cost >= 5) or n_five >= 2 else "fast8"
    frontline = sum(u.role in FRONTLINE_ROLES for u in shop_units)
    main = [t for t, _, _ in sorted(active_traits, key=lambda x: (-x[1], -x[2], x[0]))[:2]]
    return Style(
        strategy=strategy,
        carry=carry.character_id if carry else None,
        carry_cost=carry.cost if carry else 0,
        carry_damage=carry.damage if carry else "?",
        carry_stars=carry.tier if carry else 0,
        frontline_share=round(frontline / len(shop_units), 3) if shop_units else 0.0,
        level=level,
        avg_cost=round(sum(u.cost for u in shop_units) / len(shop_units), 3) if shop_units else 0.0,
        main_traits=main,
        anchor=(a.character_id if (a := pick_anchor(units)) else None),
    )


def build_features(conn: sqlite3.Connection, set_number: int | None = None) -> pd.DataFrame:
    units_static = load_units()
    traits_static = load_traits()
    starts = patch_starts()
    where = "WHERE m.queue_id=1100" + (f" AND m.set_number={int(set_number)}" if set_number else "")

    boards: dict[tuple, list[Unit]] = defaultdict(list)
    for m, p, cid, tier, items in conn.execute(
        f"SELECT u.match_id, u.puuid, u.character_id, u.tier, u.items_json "
        f"FROM units u JOIN matches m USING(match_id) {where}"
    ):
        st = units_static.get(cid, {})
        boards[(m, p)].append(
            Unit(cid, tier or 1, json.loads(items), st.get("cost", 0), st.get("role", "?"), st.get("damage", "?"))
        )

    traits: dict[tuple, list] = defaultdict(list)
    all_active: dict[tuple, dict] = defaultdict(dict)
    for m, p, t, style, n in conn.execute(
        f"SELECT t.match_id, t.puuid, t.trait_name, t.style, t.num_units "
        f"FROM traits t JOIN matches m USING(match_id) {where} AND t.tier_current>0"
    ):
        all_active[(m, p)][t] = style
        if not traits_static.get(t, {}).get("unique"):
            traits[(m, p)].append((t, style, n))

    rows = []
    for m, p, placement, level, patch, set_n, dt in conn.execute(
        f"SELECT pa.match_id, pa.puuid, pa.placement, pa.level, m.patch, m.set_number, m.game_datetime "
        f"FROM participants pa JOIN matches m USING(match_id) {where}"
    ):
        units = boards.get((m, p), [])
        if not units:
            continue  # joueur inactif ou éliminé sans plateau : exclu
        s = compute_style(units, level or 0, traits.get((m, p), []))
        rows.append(
            {
                "match_id": m,
                "puuid": p,
                "placement": placement,
                "top4": placement <= 4,
                "win": placement == 1,
                # déduit de la date (data/patches.json) ; jour de sortie d'un patch exclu (mélange des deux)
                "patch": patch_of(dt, starts, skip_release_day=True),
                "set_number": set_n,
                "game_datetime": dt,
                **asdict(s),
                "units": sorted({u.character_id for u in units}),
                "active_traits": all_active.get((m, p), {}),
                "style_vector": s.vector(),
            }
        )
    df = pd.DataFrame(rows)
    df["active_traits"] = df["active_traits"].map(json.dumps)  # parquet n'aime pas les dicts hétérogènes
    return df


def load_features(path: Path = FEATURES_PATH) -> pd.DataFrame:
    df = pd.read_parquet(path)
    df["active_traits"] = df["active_traits"].map(json.loads)
    return df


def main() -> None:
    conn = connect(DEFAULT_DB)
    df = build_features(conn)
    FEATURES_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(FEATURES_PATH, index=False)
    print(f"{len(df)} compos -> {FEATURES_PATH.relative_to(ROOT)}")
    print("stratégies :", df["strategy"].value_counts().to_dict())
    print("dégâts du carry :", df["carry_damage"].value_counts().to_dict())
    print(df.groupby("strategy")["placement"].agg(["mean", "count"]).round(2).to_string())


if __name__ == "__main__":
    main()
