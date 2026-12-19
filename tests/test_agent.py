from src import agent


def test_numbers_in_handles_french_decimals_and_percents():
    assert agent.numbers_in("placement 4,56 ; top 4 : 72 % ; patch 19.2") == {4.56, 4.0, 72.0, 19.2}


def test_unverified_numbers_accepts_tool_values_and_percent_forms():
    sources = ['{"placement_moyen": 3.53, "top4": "72 %", "win_rate": 0.104}']
    assert agent.unverified_numbers("3.53 de moyenne, 72 % de top 4, 10 % de victoire, top 3", sources) == []
    assert agent.unverified_numbers("68 % de top 4", sources) == [68.0]


class ScriptedChat:
    """Faux LLM : rejoue une suite de réponses et garde les messages reçus."""

    def __init__(self, replies):
        self.replies, self.seen = list(replies), []

    def __call__(self, messages):
        self.seen.append(list(messages))
        return self.replies.pop(0)


def test_run_calls_tools_then_answers():
    chat = ScriptedChat([
        {"content": "", "tool_calls": [{"name": "infos_unite", "arguments": {"nom": "Jinx"}}]},
        {"content": "Jinx coûte 4.", "tool_calls": []},
    ])
    res = agent.run("Combien coûte Jinx ?", chat)
    assert res.answer == "Jinx coûte 4." and res.ok and res.rewrites == 0
    assert res.tool_calls[0]["result"]["cout"] == 4
    tool_msg = chat.seen[1][-1]
    assert tool_msg["role"] == "tool" and '"cout": 4' in tool_msg["content"]


def test_run_asks_for_rewrite_when_a_number_is_invented():
    chat = ScriptedChat([
        {"content": "", "tool_calls": [{"name": "infos_unite", "arguments": {"nom": "Jinx"}}]},
        {"content": "Jinx coûte 4 et gagne 61,3 % de ses parties.", "tool_calls": []},
        {"content": "Jinx coûte 4.", "tool_calls": []},
    ])
    res = agent.run("Jinx est-elle forte ?", chat)
    assert res.rewrites == 1 and res.ok and res.answer == "Jinx coûte 4."
    assert "61.3" in chat.seen[2][-1]["content"]


def test_run_flags_numbers_that_stay_unverified():
    chat = ScriptedChat([{"content": "Environ 61,3 % de victoire.", "tool_calls": []}] * (agent.MAX_CORRECTIONS + 1))
    res = agent.run("Jinx ?", chat)
    assert not res.ok and res.unverified == [61.3]


def test_unknown_citations():
    known = {"Patch 19.2 — Champions: Tier 4 — Jinx"}
    ok = "Jinx a été buffée (Patch 19.2 — Champions: Tier 4 — Jinx)."
    assert agent.unknown_citations(ok, known) == []
    bad = "Rien de neuf (Patch 19.1 (mi-patch du 8 décembre) — 5-Cost + Units — Smeech)."
    assert agent.unknown_citations(bad, known) == ["Patch 19.1 (mi-patch du 8 décembre) — 5-Cost + Units — Smeech"]


def test_run_requires_patch_check_after_recommending():
    profil = {"strategie": "reroll", "carry_degats": "AP"}
    chat = ScriptedChat([
        {"content": "", "tool_calls": [{"name": "compos_meta_proches", "arguments": {"profil": profil, "k": 1}}]},
        {"content": "Je te conseille cette compo.", "tool_calls": []},
        {"content": "", "tool_calls": [{"name": "chercher_patch_notes", "arguments": {"unites": ["zzzz"]}}]},
        {"content": "Je te conseille cette compo.", "tool_calls": []},
    ])
    res = agent.run("Quelle compo ?", chat)
    assert res.rewrites == 1 and "chercher_patch_notes" in chat.seen[2][-1]["content"]
    assert [c["name"] for c in res.tool_calls] == ["compos_meta_proches", "chercher_patch_notes"]


def test_run_replays_history_and_keeps_its_sources():
    first = agent.run("Combien coûte Jinx ?", ScriptedChat([
        {"content": "", "tool_calls": [{"name": "infos_unite", "arguments": {"nom": "Jinx"}}]},
        {"content": "Jinx coûte 4.", "tool_calls": []},
    ]))
    chat = ScriptedChat([{"content": "Comme dit plus haut, elle coûte 4 PO.", "tool_calls": []}])
    res = agent.run("Et elle coûte combien déjà ?", chat, history=[first])
    roles = [m["role"] for m in chat.seen[0]]
    assert roles == ["system", "user", "assistant", "user"]
    assert chat.seen[0][2]["content"] == "Jinx coûte 4."
    assert res.ok and res.rewrites == 0          # le 4 vient d'un outil du tour précédent


def test_small_numbers_are_checked_when_they_look_like_stats():
    sources = ["Top 4 : 72 %"]
    assert agent.unverified_numbers("Je te propose 3 compos, top 4 à 72 %.", sources + ['"nb_resultats": 3']) == []
    assert agent.unverified_numbers("Il y a 3 compos en tier S.", sources) == [3]  # décompte inventé
    assert agent.unverified_numbers("Monte niveau 8 avant le 4-1.", sources) == []
    assert agent.unverified_numbers("Annie : +10 % de dégâts.", sources) == [10]
    assert agent.unverified_numbers("Victoire 9 %.", sources) == [9]


def test_false_no_change_claims_are_flagged():
    calls = [{"name": "chercher_patch_notes", "result": {"passages": [{"sujet": "Ziggs"}, {"sujet": "Ashe"}]}}]
    answer = ("Seraphine — tier B\n→ Aucun changement pour les unités du noyau (Ziggs, Lulu, Teemo) en 19.2\n"
              "Ashe a été nerf.")
    assert agent.false_no_change(answer, calls) == ["Ziggs"]
    assert agent.false_no_change("Aucun changement pour Lulu.", calls) == []
    _, _, claims, _, hint = agent.review(answer, [answer], set(), calls)
    assert claims == ["Ziggs"] and "Ziggs" in hint


def test_prompt_knows_the_current_patch():
    ctx = {"patch_actuel": "19.2", "depuis": "2026-12-15", "patch_tier_list": "19.1", "patchs_depuis_tier_list": ["19.2"]}
    rule = agent.patch_rule(ctx)
    assert "patch actuel est le 19.2 (sorti le 15/12/2026)" in rule and "méta 19.1" in rule
    assert "{" not in agent.system_prompt(ctx)


def test_patch_changes_without_patch_notes_are_sent_back():
    calls = [{"name": "style_joueur", "result": {"compos_jouees": [
        {"compo": "Seraphine — Hyperpop / Choreographer", "noyau": ["Lulu", "Ziggs"]}]}}]
    *_, hint = agent.review("Ta compo Seraphine est en tier B.", ["B"], set(), calls)
    assert hint and '"Lulu", "Ziggs", "Hyperpop", "Choreographer"' in hint
    *_, hint = agent.review("Seraphine : +10 % de vitesse d'attaque.", ["10"], set(), [])
    assert hint and "sans avoir consulté les patch notes" in hint
    *_, hint = agent.review("Seraphine est un bon carry.", [], set(), [])
    assert hint is None


def test_eval_scoring():
    from src.eval_agent import normalize, score
    q = {"contient": ["2.47", "63 %"], "citation": "Patch 19.2 — Champions: Tier 1 — Ziggs"}
    ok = agent.AgentResult("q", "Rakan : 2,47 de moyenne, 63% de top 4 (Patch 19.2 — Champions: Tier 1 — Ziggs)")
    assert score(q, ok)["correct"]
    assert not score(q, agent.AgentResult("q", "Rakan : 2,47 et 63 %"))["correct"]  # citation absente
    assert normalize("23 991 compos") == "23991 compos"
    refus = {"refus": True}
    assert score(refus, agent.AgentResult("q", "Je n'ai pas de données sur le Set 10."))["correct"]
    assert not score(refus, agent.AgentResult("q", "La meilleure compo était Jinx."))["correct"]


def test_thousands_separator_is_one_number():
    assert agent.numbers_in("23 991 compos") == {23991.0}
    assert agent.unverified_numbers("calculée sur 23 991 compos", ['"n_boards": 23991']) == []


def test_missing_citations():
    cit = "Patch 19.2 — Champions: Tier 1 — Ziggs"
    calls = [{"name": "chercher_patch_notes", "result": {"passages": [{"sujet": "Ziggs", "citation": cit}]}}]
    assert agent.missing_citations("Ziggs : 37/56/84 → 33/50/75.", calls) == [cit]
    assert agent.missing_citations(f"Ziggs : 33/50/75 ({cit}).", calls) == []
    *_, hint = agent.review("Ziggs : 37/56/84 → 33/50/75.", ["37/56/84 33/50/75"], {cit}, calls)
    assert hint and cit in hint


def test_list_markers_do_not_whitelist_hundreds():
    assert agent.unverified_numbers("calculée sur 100 compos", ["1. N'invente jamais"]) == [100]
    assert agent.unverified_numbers("top 4 à 92 %", ['"top4_rate": 0.919']) == []


def test_prompt_when_tier_list_is_on_the_current_patch():
    ctx = {"patch_actuel": "19.2", "depuis": "2026-12-15", "patch_tier_list": "19.2", "patchs_depuis_tier_list": []}
    rule = agent.patch_rule(ctx)
    assert "déjà compte des changements du patch 19.2" in rule and "evolution_meta" in rule


def test_prompt_rule_numbers_do_not_whitelist_counts():
    calls = []
    res = agent.run("Combien de compos en tier S ?", lambda m: {"content": "Il y a 3 compos en tier S.", "tool_calls": calls})
    assert res.unverified == [3]


def test_refusal_wordings():
    from src.eval_agent import REFUSAL_RE
    assert REFUSAL_RE.search("Aucun changement n'a été trouvé pour le patch 19.3.")
    assert REFUSAL_RE.search("Le patch 19.3 n'a pas encore été publié.")


def test_no_change_claim_needs_patch_notes_and_evolution_counts_as_compos():
    *_, hint = agent.review("Aucune modification sur Annie en 19.2.", [], set(), [])
    assert hint and "patch notes" in hint
    calls = [{"name": "evolution_meta", "result": {"compos": [
        {"compo": "Annie — Juggernaut / Beach Pop", "noyau": ["Ashe", "Lulu", "Zac"]}]}}]
    *_, hint = agent.review("Annie a baissé de S à B.", ["S B"], set(), calls)
    assert hint and '"Ashe", "Lulu", "Zac", "Juggernaut", "Beach Pop"' in hint


def test_missing_citation_is_added_by_code_after_corrections(monkeypatch):
    cit = "Patch 19.2 — Champions: Tier 2 — Jax"
    fake = {"passages": [{"sujet": "Jax", "citation": cit, "lignes": ["Laser: 50 → 42"]}]}
    monkeypatch.setattr(agent, "call_tool", lambda name, args: fake)
    replies = iter([{"content": "", "tool_calls": [{"name": "chercher_patch_notes", "arguments": {"unites": ["Jax"]}}]}]
                   + [{"content": "Oui, Jax a été modifié : 50 → 42.", "tool_calls": []}] * 5)
    res = agent.run("Jax a-t-il changé ?", lambda m: next(replies))
    assert res.rewrites == agent.MAX_CORRECTIONS
    assert res.answer.endswith(f"Sources : ({cit})")
    assert res.added_citations == [cit] and res.ok


def test_refusal_not_found_wording():
    from src.eval_agent import REFUSAL_RE
    assert REFUSAL_RE.search("Le joueur Zqxwv#ZZ9Q n'a pas été trouvé dans les données.")


def test_prompt_lists_known_patches():
    ctx = {"patch_actuel": "19.2", "depuis": "2026-12-15", "patch_tier_list": "19.2",
           "patchs_depuis_tier_list": [], "patchs_connus": ["19.1", "19.2"]}
    assert "couverts par les données : 19.1, 19.2" in agent.patch_rule(ctx)
