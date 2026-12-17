import json

from src import eval_style
from src.features import load_features


def test_style_report_splits_sure_and_hesitant_cases():
    df = load_features()
    cases = json.loads(eval_style.CASES_PATH.read_text())[:4]
    for i, c in enumerate(cases):  # annotation = style calculé : le plateau complet doit faire 100 %
        r = eval_style._board_row(df, c)
        c["annotation"] = {"strategie": r["strategy"], "degats": r["carry_damage"],
                           "confiance": "sûr" if i < 3 else "hésitant"}
    out = eval_style.evaluate(cases, df)
    assert "| plateau complet (unités, étoiles, objets, niveau) — tous (4) | 100 % | 100 % | 100 % |" in out
    assert "— sûrs (3) |" in out and "(hésitant)" in out


def test_carry_is_the_offensive_item_holder_and_anchor_names_the_comp():
    from src.features import Unit, compute_style, pick_anchor, pick_carry
    tank = Unit("DA_Thresh19", 2, ["DA_SpiritVisage", "DA_GargoyleStoneplate", "DA_SpiritVisage"], 4, "tank", "AP")
    jhin = Unit("DA_Jhin19", 2, ["DA_InfinityEdge"], 4, "carry", "AD")
    assert pick_carry([tank, jhin]) is jhin           # un tank couvert d'objets défensifs n'est pas le carry
    assert pick_anchor([tank, jhin]) is tank          # mais c'est lui qui porte le plus d'objets
    bare = [Unit("DA_Annie19", 3, [], 2, "tank", "AP"), Unit("DA_Ziggs19", 1, [], 1, "carry", "AP")]
    assert pick_carry(bare).character_id == "DA_Annie19"  # sans objets : la plus étoilée
    assert compute_style([tank, jhin], 8, []).anchor == "DA_Thresh19"
