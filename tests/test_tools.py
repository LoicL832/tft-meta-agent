import json

import pytest

from src import tools
from src.db import connect


def test_infos_unite_tolerates_spelling():
    for name in ("kaisa", "Kai'Sa", "KAISA "):
        assert tools.infos_unite(name)["unite"] == "Kai'Sa"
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
        return {"info": {"queue_id": queue, "tft_set_number": 19, "game_datetime": 1797465600000,  # 17/12/2026
                         "participants": [_participant("P1", 2, units), _participant("P2", 5, units)]}}


def test_style_joueur_with_fake_client(tmp_path):
    db = tmp_path / "t.db"
    connect(db).close()
    out = tools.style_joueur("Test#EUW", n_parties=5, client=FakeClient(), db=db)
    assert out["parties_analysees"] == 2  # la partie non classée est ignorée
    assert out["profil"]["strategies"] == {"reroll": 0.5, "fast9": 0.5}
    assert out["placement_moyen"] == 2 and out["top4"] == "100 %"


def test_style_joueur_rejects_bad_riot_id():
    assert "erreur" in tools.call_tool("style_joueur", {"riot_id": "#EUW"})


def test_riot_id_without_tag_defaults_to_euw(tmp_path):
    assert tools.parse_riot_id("Test") == ("Test", "EUW", True)
    assert tools.parse_riot_id(" Foo Bar # EUW1 ") == ("Foo Bar", "EUW1", False)
    db = tmp_path / "t.db"
    connect(db).close()
    client = FakeClient()
    out = tools.style_joueur("Test", n_parties=5, client=client, db=db)
    assert client.calls[0].endswith("/Test/EUW") and out["joueur"] == "Test#EUW"


def test_style_joueur_reports_patches_and_played_comps(tmp_path):
    db = tmp_path / "t.db"
    connect(db).close()
    out = tools.style_joueur("Test#EUW", n_parties=5, client=FakeClient(), db=db)
    assert out["parties_par_patch"] == {"19.2": 2}
    assert isinstance(out["compos_jouees"], list)


def test_played_archetypes_matches_boards_to_the_tier_list():
    a = max(tools._tierlist()["archetypes"], key=lambda x: x["n"])
    board = set(a["core_units"])
    out = tools.played_archetypes([board, board, {"DA_Inconnu19"}], [1, 3, 8])
    assert out[0]["compo"] == a["name"] and out[0]["tier"] == a["tier"]
    assert out[0]["resultats_du_joueur"] == {"parties": 2, "placement_moyen": 2, "top4": "100 %"}
    assert out[0]["stats_de_l_archetype"]["nb_compos"] == a["n"]


def test_patch_context_reads_release_dates():
    ctx = tools.patch_context("2026-12-16")
    tl_patch = tools._tierlist()["patch"]
    assert ctx["patch_actuel"] == "19.2" and ctx["patch_tier_list"] == tl_patch
    assert ctx["patchs_depuis_tier_list"] == ([] if tl_patch == "19.2" else ["19.2"])
    assert tools.patch_at("2026-12-14") == "19.1"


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


def test_tier_list_by_name_unit_and_tier():
    out = tools.tier_list(nom="Pyke Juggernaut / Trickshot")
    assert [c["compo"] for c in out["compos"]] == ["Pyke — Juggernaut / Trickshot"]
    best = tools.tier_list(k=1)
    tl = tools._tierlist()["archetypes"]
    assert best["compos"][0]["placement_moyen"] == min(a["avg_placement"] for a in tl)
    assert best["nb_compos_par_tier"]["S"] == sum(a["tier"] == "S" for a in tl)
    assert all(c["tier"] == "S" for c in tools.tier_list(tier="s")["compos"])
    with_pyke = {a["name"] for a in tl if a["carry"] == "DA_Pyke19" or "DA_Pyke19" in a["core_units"]}
    got = {c["compo"] for c in tools.tier_list(unite="pyke", k=50)["compos"]}
    assert got and got == with_pyke
    assert "erreur" in tools.tier_list(unite="Zzzz") and "erreur" in tools.tier_list(tri="hasard")
    assert tools.tier_list(nom="Garen Knight")["compos"] == []


def test_tier_list_rejects_ranks_as_tiers():
    out = tools.tier_list(tier="Platine")
    assert "erreur" in out and "Master" in out["niveau_des_joueurs"]


def _arch(name, carry, core, n, place, top4, tier="B"):
    return {"name": name, "carry": carry, "core_units": core, "n": n, "avg_placement": place,
            "top4_rate": top4, "tier": tier}


def test_evolution_meta_matches_comps_across_patches(tmp_path, monkeypatch):
    old = [_arch("Annie — A", "DA_Annie19", ["DA_Annie19", "DA_Zac19", "DA_Ashe19"], 300, 3.5, 0.72, "S"),
           _arch("Jinx — B", "DA_Jinx19", ["DA_Jinx19", "DA_Braum19"], 200, 4.5, 0.49)]
    new = [_arch("Annie — A", "DA_Annie19", ["DA_Annie19", "DA_Zac19", "DA_Lulu19"], 250, 4.3, 0.55, "B"),
           _arch("Vi — C", "DA_Vi19", ["DA_Vi19", "DA_Jax19"], 100, 3.0, 0.75, "S")]
    for patch, archs in (("19.1", old), ("19.2", new)):
        (tmp_path / f"{patch}.json").write_text(json.dumps(
            {"n_boards": 1000, "period": "x", "archetypes": archs}))
    monkeypatch.setattr(tools, "ARCHIVE_DIR", tmp_path)
    out = tools.evolution_meta()
    rows = {r["compo"]: r for r in out["compos"]}
    assert out["patchs"] == ["19.1", "19.2"]
    assert rows["Annie — A"]["statut"] == "baisse" and rows["Annie — A"]["evolution_placement"] == 0.8
    assert rows["Annie — A"]["evolution_top4_points"] == -17
    assert rows["Vi — C"]["statut"] == "nouvelle" and rows["Jinx — B"]["statut"] == "disparue"
    assert [r["compo"] for r in tools.evolution_meta(unite="Annie")["compos"]] == ["Annie — A"]


def test_select_patch_takes_latest_with_enough_boards():
    import pandas as pd
    from src.tierlist import MIN_BOARDS_PER_PATCH, select_patch
    df = pd.DataFrame({"patch": ["19.1"] * MIN_BOARDS_PER_PATCH + ["19.2"] * 10})
    assert select_patch(df, "latest") == "19.1"     # 19.2 trop jeune
    assert select_patch(df, "19.2") == "19.2" and select_patch(df, "all") is None
