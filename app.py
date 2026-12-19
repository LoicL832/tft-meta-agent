"""Démo Streamlit de TFT Meta Agent, en mode conversation.

    .venv/bin/streamlit run app.py

Tout tourne en local : le LLM (Ollama), la tier list (data/tierlist.json) et l'index des
patch notes (data/rag_index.npz). La clé Riot (.env) ne sert que pour l'analyse d'un Riot ID.
"""
from __future__ import annotations

import json

import streamlit as st

from src import agent
from src.tools import TOOL_SPECS

st.set_page_config(page_title="TFT Meta Agent", page_icon="♟️", layout="centered")

TOOL_LABELS = {
    "style_joueur": "Analyse des dernières parties classées",
    "style_compo": "Calcul du style de la compo",
    "compos_meta_proches": "Recherche des compos méta les plus proches",
    "chercher_patch_notes": "Lecture des patch notes",
    "infos_unite": "Fiche d'une unité",
    "tier_list": "Lecture de la tier list",
    "evolution_meta": "Comparaison de la méta entre deux patchs",
}
EXAMPLES = [
    "Je joue souvent Annie*3, Zac, Taric, Leona. Quelle compo me conseilles-tu ?",
    "Je joue toujours reroll, mais j'ai envie d'essayer une compo AD qui monte niveau 9.",
    "Smeech a-t-il été nerf pendant le Set 19 ?",
]


@st.cache_data
def tierlist_info() -> dict:
    with open("data/tierlist.json", encoding="utf-8") as f:
        tl = json.load(f)
    return {"set": tl["set"], "n_boards": tl["n_boards"], "period": tl["period"],
            "n_archetypes": len(tl["archetypes"])}


def short_args(args: dict | str) -> str:
    if isinstance(args, str):
        return args[:80]
    parts = []
    for k, v in args.items():
        if k == "profil":
            continue
        v = ", ".join(map(str, v)) if isinstance(v, list) else v
        parts.append(f"{k} = {v}")
    return " · ".join(parts)[:160]


def check_line(res: agent.AgentResult) -> str:
    parts = [f"{len(res.tool_calls)} outil{'s' if len(res.tool_calls) > 1 else ''}", f"{res.seconds} s"]
    if res.rewrites:
        parts.append(f"{res.rewrites} réécriture{'s' if res.rewrites > 1 else ''}")
    if res.added_citations:
        parts.append(f"{len(res.added_citations)} citation{'s' if len(res.added_citations) > 1 else ''} "
                     "ajoutée(s) par le code")
    if res.ok:
        return "✅ Chiffres et citations vérifiés · " + " · ".join(parts)
    issues = []
    if res.unverified:
        issues.append("nombres absents des données : " + ", ".join(agent._fmt(x) for x in res.unverified))
    if res.bad_citations:
        issues.append("citations introuvables : " + " ; ".join(res.bad_citations))
    if res.missing_citations:
        issues.append("citations manquantes : " + " ; ".join(res.missing_citations))
    if res.false_no_change:
        issues.append("« aucun changement » contredit par les patch notes : " + ", ".join(res.false_no_change))
    return "⚠️ À vérifier — " + " · ".join(issues) + " · " + " · ".join(parts)


def show_details(res: agent.AgentResult) -> None:
    with st.expander("Détails"):
        if not res.tool_calls:
            st.caption("Réponse sans appel d'outil.")
        for i, call in enumerate(res.tool_calls, 1):
            out = call.get("result") if isinstance(call.get("result"), dict) else {}
            st.markdown(f"**{i}. {TOOL_LABELS.get(call['name'], call['name'])}**  \n"
                        f"<span style='color:gray;font-size:0.85em'>{short_args(call['arguments'])}</span>",
                        unsafe_allow_html=True)
            if "erreur" in out:
                st.warning(out["erreur"])
            elif call["name"] in ("style_joueur", "style_compo"):
                p = out.get("profil", {})
                line = f"Stratégie **{p.get('strategie')}** · carry **{p.get('carry_degats')}**"
                if p.get("carry") or p.get("carrys_favoris"):
                    line += f" · {p.get('carry') or ', '.join(p['carrys_favoris'])}"
                if "parties_analysees" in out:
                    line += f" · {out['parties_analysees']} parties"
                st.markdown(line)
                if out.get("inconnues"):
                    st.caption("Unités non reconnues : " + ", ".join(
                        x["nom"] if isinstance(x, dict) else str(x) for x in out["inconnues"]))
            elif call["name"] in ("compos_meta_proches", "tier_list"):
                rows = [{"Tier": c["tier"], "Compo": c["compo"], "Placement": c["placement_moyen"],
                         "Top 4": c["top4"], "IC 95 % du top 4": f"{c['top4_ic95'][0]} – {c['top4_ic95'][1]}",
                         "Victoire": c["victoire"], "Compos": c["nb_compos"]} for c in out.get("compos", [])]
                if rows:
                    st.dataframe(rows, hide_index=True, use_container_width=True)
                    st.caption(f"{out.get('source', '')}. L'intervalle de confiance dit à quel point le top 4 "
                               "est fiable : plus il est large, moins la compo a été jouée.")
            elif call["name"] == "chercher_patch_notes":
                for p in out.get("passages", []):
                    st.markdown(f"<span style='font-size:0.9em'><b>{p['citation']}</b></span>",
                                unsafe_allow_html=True)
                    st.text(p.get("texte", ""))
                if not out.get("passages"):
                    st.caption("Aucun passage trouvé.")
            elif call["name"] == "infos_unite" and out:
                st.caption(", ".join(f"{k} : {v}" for k, v in out.items() if not isinstance(v, (dict, list))))


def show_turn(res: agent.AgentResult) -> None:
    with st.chat_message("user"):
        st.markdown(res.question)
    with st.chat_message("assistant", avatar="♟️"):
        st.markdown(res.answer)
        st.caption(check_line(res))
        show_details(res)


def answer(question: str) -> None:
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="♟️"):
        with st.status("L'agent réfléchit…", expanded=False) as status:
            def on_event(kind: str, data: dict) -> None:
                if kind == "tool_start":
                    label = TOOL_LABELS.get(data["name"], data["name"])
                    status.update(label=label + "…")
                    st.write(f"🔧 {label}")
                elif kind == "rewrite":
                    status.update(label="Vérification de la réponse…")
                    st.write("🔁 Réponse renvoyée à l'agent pour correction")
            try:
                res = agent.run(question, agent.ollama_chat(), on_event=on_event,
                                history=st.session_state.turns)
            except Exception as e:  # noqa: BLE001 - Ollama arrêté, modèle absent…
                status.update(label="Erreur", state="error")
                st.error(f"L'agent n'a pas pu répondre : {e}. Ollama est-il lancé (`ollama serve`) ?")
                return
            status.update(label=f"Terminé en {res.seconds} s", state="complete")
    st.session_state.turns.append(res)
    st.rerun()


# --- page -----------------------------------------------------------------
if "turns" not in st.session_state:
    st.session_state.turns = []

info = tierlist_info()
with st.sidebar:
    st.header("♟️ TFT Meta Agent")
    if st.button("Nouvelle conversation", use_container_width=True):
        st.session_state.turns = []
        st.rerun()
    st.write(f"Tier list maison : **{info['n_archetypes']} compos** tirées de **{info['n_boards']:,} plateaux** "
             f"Challenger à Master (Set {info['set']}, {info['period']}).".replace(",", " "))
    st.write(f"Modèle local : `{agent.DEFAULT_MODEL}` (Ollama)")
    st.write("Outils de l'agent : " + ", ".join(f"`{t['function']['name']}`" for t in TOOL_SPECS))
    st.caption("Chaque chiffre de la réponse est comparé aux résultats des outils, et chaque citation aux "
               "passages des patch notes réellement lus. Le détail est sous chaque réponse.")
    st.caption("TFT Meta Agent n'est pas approuvé par Riot Games et ne reflète pas les opinions de Riot Games. "
               "Projet personnel, non commercial.")

st.title("Quelle compo méta joue comme toi ?")

pending = None
if not st.session_state.turns:
    st.write("Donne ton **Riot ID** (`Pseudo#TAG`) ou **la compo que tu joues d'habitude**, et dis ce que tu "
             "cherches. Marque les unités 3 étoiles avec `*3` (ex. `Annie*3`). Tu peux aussi poser une question "
             "sur le dernier patch.")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            pending = ex

for turn in st.session_state.turns:
    show_turn(turn)

prompt = st.chat_input("Ton Riot ID, ta compo ou ta question…")
if prompt or pending:
    answer(prompt or pending)
