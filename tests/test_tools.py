import json

import pytest

from src import tools
from src.db import connect


def test_infos_unite_tolerates_spelling():
    for name in ("kaisa", "Kai'Sa", "KAISA "):
        assert tools.infos_unite(name)["unite"] == "Kaisa"
    assert tools.infos_unite("dr mundo")["cout"] == 5
    assert tools.infos_unite("Baron Nashor")["cout"] == 7
    assert "erreur" in tools.infos_unite("zzzz")


@pytest.mark.parametrize("spec,expected", [
    ("Jinx*3", ("Jinx", 3)), ("Jinx 3*", ("Jinx", 3)), ("Jinx x2", ("Jinx", 2)),
    ("Jinx 3 étoiles", ("Jinx", 3)), ("Jinx", ("Jinx", 2)), ("Miss Fortune", ("Miss Fortune", 2)),
])
def test_parse_unit_spec(spec, expected):
    assert tools._parse_unit_spec(spec) == expected


def test_style_compo_reroll_and_fast9():
    reroll = tools.style_compo(["Annie*3", "Zac", "Taric", "Ashe", "Ziggs", "Lulu", "Zoe", "Syndra"])["profil"]
    assert reroll["strategie"] == "reroll" and reroll["carry"] == "Annie" and reroll["carry_degats"] == "AP"
    fast9 = tools.style_compo(["Rakan", "Kayle", "Swain", "Yorick", "Galio"], carry="Rakan", niveau=9)["profil"]
    assert fast9["strategie"] == "fast9" and fast9["carry"] == "Rakan"
    assert set(fast9["vecteur"]) == set(tools.VECTOR_NAMES)


def test_style_compo_reports_unknown_units():
    out = tools.style_compo(["Jinx", "Pikachu"])
    assert out["inconnues"][0]["nom"] == "Pikachu" and out["profil"]["unites"] == ["Jinx"]
    assert "erreur" in tools.style_compo(["Pikachu"])


def test_compos_meta_proches_prefers_same_comp():
    profil = tools.style_compo(["Annie*3", "Zac", "Taric", "Ashe", "Ziggs", "Lulu", "Zoe", "Syndra"])["profil"]
    out = tools.compos_meta_proches(profil, k=3)
    assert out["compos"][0]["compo"].startswith("Annie")
    assert len(out["compos"]) == 3 and all(c["tier"] in "SAB" for c in out["compos"])


def test_compos_meta_proches_accepts_partial_profile():
    out = tools.compos_meta_proches({"strategie": "reroll", "carry_degats": "AD"}, k=2, tier_min="A")
    assert len(out["compos"]) == 2 and all(c["tier"] in "SA" for c in out["compos"])


def _participant(puuid, placement, units, level=8):
    return {"puuid": puuid, "placement": placement, "level": level, "traits": [],
            "units": [{"character_id": c, "tier": t, "itemNames": ["x"] * n} for c, t, n in units]}


class FakeClient:
    region = "europe"

    def __init__(self):
        self.calls = []

    def _get(self, host, path, key, params=None):
        self.calls.append(path)
        return {"puuid": "P1", "gameName": "Test", "tagLine": "EUW"}

    def match_ids(self, puuid, count=20, start=0):
        return ["EUW1_1", "EUW1_2", "EUW1_3"]

    def match(self, mid):
        reroll = [("DA_Annie19", 3, 3), ("DA_Zac19", 2, 0)]
        fast9 = [("DA_Rakan19", 2, 3), ("DA_Kayle19", 2, 0)]
        units = fast9 if mid == "EUW1_3" else reroll
        queue = 1100 if mid != "EUW1_2" else 1090  # la 2e partie n'est pas classée
        return {"info": {"queue_id": queue, "tft_set_number": 19,
                         "participants": [_participant("P1", 2, units), _participant("P2", 5, units)]}}


def test_style_joueur_with_fake_client(tmp_path):
    db = tmp_path / "t.db"
    connect(db).close()
    out = tools.style_joueur("Test#EUW", n_parties=5, client=FakeClient(), db=db)
    assert out["parties_analysees"] == 2  # la partie non classée est ignorée
    assert out["profil"]["strategies"] == {"reroll": 0.5, "fast9": 0.5}
    assert out["placement_moyen"] == 2 and out["top4"] == "100 %"


def test_style_joueur_rejects_bad_riot_id():
    assert "erreur" in tools.call_tool("style_joueur", {"riot_id": "sans-tag"})


def test_call_tool_handles_json_and_errors():
    assert tools.call_tool("infos_unite", json.dumps({"nom": "Vi"}))["cout"] == 5
    assert "erreur" in tools.call_tool("infos_unite", {"name": "Vi"})
    assert "erreur" in tools.call_tool("inconnu", {})
    assert {s["function"]["name"] for s in tools.TOOL_SPECS} == set(tools.TOOLS)


def test_compos_meta_proches_filters_force_a_new_style():
    profil = tools.style_compo(["Annie*3", "Zac", "Taric"])["profil"]
    out = tools.compos_meta_proches(profil, k=3, tier_min="D", strategie="fast9", degats="AD")
    assert out["filtres"] == {"strategie": "fast9", "degats": "AD"}
    assert out["compos"]
    assert all(c["strategie"] == "fast9" and c["carry_degats"] == "AD" for c in out["compos"])
    assert all(c["unites_du_noyau_deja_jouees"] == 0 for c in out["compos"])


def test_compos_meta_proches_filters_without_profile_and_bad_values():
    out = tools.compos_meta_proches(strategie="reroll", tier_min="D")
    assert out["compos"] and all(c["strategie"] == "reroll" for c in out["compos"])
    assert "erreur" in tools.compos_meta_proches(strategie="fast7")
    assert "erreur" in tools.compos_meta_proches(degats="magique")
