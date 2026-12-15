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


def test_completed_item_table_beats_component_average():
    # Épée + Larme : la moyenne des composants dirait AD, l'objet sert aux lanceurs de sorts AP
    shojin = sd.classify_item("DA_SpearOfShojin", {"composition": ["DA_Component_TearOfTheGoddess",
                              "DA_Component_BFSword"]})
    assert shojin["ap"] > shojin["ad"] and shojin["profile_source"] == "table"
    titans = sd.classify_item("DA_TitansResolve", {"composition": ["DA_Component_RecurveBow",
                              "DA_Component_ChainVest"]})
    assert titans["bruiser"] == 1.0 and titans["tank"] == 0


def test_infer_role():
    assert sd.infer_role(ad=0.1, ap=0.1, tank=0.8, bruiser=0.0) == "tank"
    assert sd.infer_role(ad=0.4, ap=0.1, tank=0.1, bruiser=0.4) == "bruiser"
    assert sd.infer_role(ad=0.8, ap=0.1, tank=0.05, bruiser=0.05) == "carry"
    assert sd.infer_role(0, 0, 0, 0) == "carry"


def test_trait_display_names(tmp_path, monkeypatch):
    monkeypatch.setattr(sd, "STATIC", tmp_path)
    (tmp_path / "traits.json").write_text(json.dumps([{"apiName": "DA_OceanSong19", "name": "Ocean Song"}]))
    (tmp_path / "traits_overrides.json").write_text(json.dumps({"DA_OceanSong19": {"name": "Beach Pop"}}))
    assert sd.trait_name("DA_OceanSong19") == "Beach Pop"
    assert sd.trait_name("DA_Unknown19") == "Unknown"
