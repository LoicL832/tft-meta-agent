from src.features import Unit, compute_style, pick_carry


def U(cid, tier=2, n_items=0, cost=1, role="carry", damage="AD"):
    return Unit(cid, tier, ["x"] * n_items, cost, role, damage)


def test_carry_is_most_itemized_and_ignores_summons():
    units = [U("tank", n_items=1, role="frontline"), U("main", n_items=3, cost=2), U("summon", n_items=3, cost=0)]
    assert pick_carry(units).character_id == "main"


def test_reroll_detection():
    units = [U("c", tier=3, n_items=3, cost=2, damage="AP"), U("f", role="frontline", cost=1)]
    s = compute_style(units, level=7, active_traits=[("A", 2, 4), ("B", 1, 2)])
    assert s.strategy == "reroll" and s.carry_damage == "AP" and s.frontline_share == 0.5
    assert s.main_traits == ["A", "B"]


def test_fast9_does_not_depend_on_final_level():
    units = [U("c", n_items=3, cost=5), U("f", cost=4, role="frontline")]
    assert compute_style(units, level=7, active_traits=[]).strategy == "fast9"
    units = [U("c", n_items=3, cost=4), U("f", cost=4)]
    assert compute_style(units, level=10, active_traits=[]).strategy == "fast8"


def test_vector_is_normalized():
    s = compute_style([U("c", n_items=3, cost=4, damage="AP")], level=11, active_traits=[])
    assert len(s.vector()) == 7 and all(0 <= v <= 1 for v in s.vector())
