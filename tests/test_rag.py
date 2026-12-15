import numpy as np

from src import rag

NOTES = """TEAMFIGHT TACTICS PATCH 19.2
MID-PATCH UPDATES
DECEMBER 8
CHAMPIONS
Smeech
AoE Damage: 315/475 → 225/350
SYSTEM CHANGES
Gold Subscription
Bugfixed to grant gold every Stage instead of every odd Stage.
TRAITS
Arcanist: While several of our classes have seen vertical play, Arcanist hasn't had the same level of inclusion.
Lillia and Neeko: While K/DA has a few strong comps, Lillia and Neeko tend to be more of star-bots than stars.
Arcanist
6-Piece Teamwide AP: 30% → 35%
AR & MR: 10 → 15
CHAMPIONS: TIER 4
Jinx
Damage Per Missile: 43/65 AD → 45/68 AD
Jinx
Damage Per Missile: 43/65 AD → 45/68 AD
"""


def by_subject(chunks):
    return {(c.sujet, c.mi_patch): c for c in chunks}


def test_parse_subjects_sections_and_midpatch():
    chunks = by_subject(rag.parse_patch_notes(NOTES, "19.2"))
    smeech = chunks[("Smeech", "8 décembre")]
    assert smeech.lignes == ["AoE Damage: 315/475 → 225/350"]
    assert smeech.citation == "Patch 19.2 (mi-patch du 8 décembre) — Champions — Smeech"
    assert rag.DATE_HEADER_RE.match("DECEMBER 8TH") and rag.DATE_HEADER_RE.match("8 DÉCEMBRE")
    jinx = chunks[("Jinx", None)]
    assert jinx.lignes == ["Damage Per Missile: 43/65 AD → 45/68 AD"]  # doublon retiré
    assert jinx.section == "CHAMPIONS: TIER 4"


def test_rationale_and_change_lines_are_attached():
    chunks = by_subject(rag.parse_patch_notes(NOTES, "19.2"))
    arcanist = chunks[("Arcanist", None)]
    assert arcanist.lignes[0].startswith("While several") and "6-Piece Teamwide AP: 30% → 35%" in arcanist.lignes
    assert "AR & MR: 10 → 15" in arcanist.lignes  # ligne en majuscules avec flèche : pas un titre
    assert chunks[("Lillia", None)].lignes == chunks[("Neeko", None)].lignes
    assert chunks[("Gold Subscription", None)].type == "systeme"


def fake_embed(texts):
    """Embedding jouet : sac de lettres, normalisé."""
    vecs = np.array([[t.lower().count(ch) for ch in "abcdefghijklmnopqrstuvwxyz"] for t in texts], dtype=np.float32)
    return vecs / np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-9)


def test_search_named_subject_then_similarity(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "19.2.md").write_text(NOTES)
    idx, chk = tmp_path / "i.npz", tmp_path / "c.json"
    assert rag.build_index(fake_embed, notes, idx, chk) >= 5
    index = rag.PatchNotesIndex(fake_embed, idx, chk)

    res = index.search("Est-ce que Jinx a été modifiée ?")
    assert [r["sujet"] for r in res] == ["Jinx"] and res[0]["correspondance"] == "nom"

    res = index.search("", sujets=["smeech"])
    assert res[0]["mi_patch"] == "8 décembre" and "315/475" in res[0]["texte"]

    res = index.search("gold every stage", k=2)
    assert len(res) == 2 and all(r["correspondance"] == "similarite" for r in res)
    assert index.search("Jinx", patchs=["19.1"]) == []
