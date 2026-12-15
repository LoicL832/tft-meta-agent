import json

from src import static_data as sd


def test_pretty_names():
    assert sd.pretty("DA_RenataGlasc19") == "Renata Glasc"
    assert sd.pretty("DA_Akali_TrueDamage19") == "Akali True Damage"
    assert sd.pretty("DA_Seraphine19_Indie") == "Seraphine Indie"
    assert sd.pretty("DA_Janna19_UniqueTrait") == "Janna"
    assert sd.pretty("DA_RnB19") == "Rn B"


def test_classify_item_from_components():
    ie = sd.classify_item("DA_InfinityEdge", {"name": "Infinity Edge",
                          "composition": ["DA_Component_BFSword", "DA_Component_SparringGloves"]})
    assert ie["kind"] == "completed" and ie["ad"] > ie["ap"] and ie["tank"] == 0
    gargoyle = sd.classify_item("DA_GargoyleStoneplate", {"composition": ["DA_Component_ChainVest",
                                "DA_Component_NegatronCloak"]})
    assert gargoyle["tank"] == 1.0
    assert sd.classify_item("DA_Pentakill19_Emblem", None)["kind"] == "emblem"


def test_overrides_win(tmp_path, monkeypatch):
    monkeypatch.setattr(sd, "STATIC", tmp_path)
    (tmp_path / "units.json").write_text(json.dumps([{"apiName": "DA_X19", "cost": 5, "role": "carry"}]))
    (tmp_path / "units_overrides.json").write_text(json.dumps({"_aide": "...", "DA_X19": {"cost": 0}}))
    u = sd.load_units()["DA_X19"]
    assert u["cost"] == 0 and u["role"] == "carry" and u["source"] == "manual"
