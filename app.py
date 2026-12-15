"""Démo Streamlit de TFT Meta Agent.

    .venv/bin/streamlit run app.py

Tout tourne en local : le LLM (Ollama), la tier list (data/tierlist.json) et l'index des
patch notes (data/rag_index.npz). La clé Riot (.env) ne sert que pour l'analyse d'un Riot ID.
"""
from __future__ import annotations

import json

import streamlit as st

from src import agent
from src.tools import TOOL_SPECS

st.set_page_config(page_title="TFT Meta Agent", page_icon="♟️", layout="wide")

TOOL_LABELS = {
    "style_joueur": "Analyse des dernières parties classées",
    "style_compo": "Calcul du style de la compo",
    "compos_meta_proches": "Recherche des compos méta les plus proches",
    "chercher_patch_notes": "Lecture des patch notes",
    "infos_unite": "Fiche d'une unité",
}
STRATEGY_LABELS = {"reroll": "Reroll", "fast8": "Fast 8", "fast9": "Fast 9"}
TIER_COLORS = {"S": "#e8590c", "A": "#f59f00", "B": "#37b24d", "C": "#1c7ed6", "D": "#868e96"}


@st.cache_data
def tierlist_info() -> dict:
    with open("data/tierlist.json", encoding="utf-8") as f:
        tl = json.load(f)
    return {"set": tl["set"], "n_boards": tl["n_boards"], "period": tl["period"],
            "n_archetypes": len(tl["archetypes"])}


def build_question(mode: str, riot_id: str, units: str, strategie: str, degats: str, extra: str) -> str:
    if mode == "Riot ID":
        q = f"Mon Riot ID est {riot_id.strip()}. Analyse mon style de jeu"
    else:
        q = f"Voici la compo que je joue d'habitude : {units.strip()}. Analyse son style"
    changes = []
    if strategie != "habitude":
        changes.append(f"une compo {STRATEGY_LABELS[strategie].lower()}")
    if degats != "habitude":
        changes.append(f"un carry {degats}")
    if changes:
        q += f", mais j'ai envie d'essayer autre chose que d'habitude : {' avec '.join(changes)}"
    q += ". Recommande-moi 3 compos de la méta actuelle et dis-moi ce que le dernier patch change pour elles."
    if extra.strip():
        q += " " + extra.strip()
    return q


def last_result(res: agent.AgentResult, *names: str) -> dict | None:
    for call in reversed(res.tool_calls):
        if call["name"] in names and isinstance(call.get("result"), dict) and "erreur" not in call["result"]:
            return call["result"]
    return None


def show_style(res: agent.AgentResult) -> None:
    out = last_result(res, "style_joueur", "style_compo")
    if not out:
        st.info("Aucun style calculé (pas de Riot ID ni d'unités reconnues).")
        return
    p = out["profil"]
    if "joueur" in out:
        st.caption(f"{out['joueur']} · {out['parties_analysees']} parties classées · "
                   f"placement moyen {out['placement_moyen']} · top 4 {out['top4']}")
    c1, c2, c3 = st.columns(3)
    c1.metric("Stratégie", STRATEGY_LABELS.get(p["strategie"], p["strategie"]),
              f"{round(p['part_strategie'] * 100)} % des parties" if "part_strategie" in p else None,
              delta_color="off")
    c2.metric("Dégâts du carry", p.get("carry_degats", "?"))
    carry = p.get("carry") or ", ".join(p.get("carrys_favoris") or []) or "?"
    c3.metric("Carry" if p.get("carry") else "Carrys favoris", carry)
    if p.get("traits_principaux"):
        st.caption("Traits principaux : " + ", ".join(p["traits_principaux"]))
    if out.get("inconnues"):
        st.warning("Unités non reconnues : " + ", ".join(out["inconnues"]))


def show_comps(res: agent.AgentResult) -> None:
    out = last_result(res, "compos_meta_proches")
    if not out or not out.get("compos"):
        st.info((out or {}).get("note", "Aucune compo recommandée."))
        return
    if out.get("filtres"):
        st.caption("Filtres demandés : " + ", ".join(f"{k} = {v}" for k, v in out["filtres"].items()))
    for c in out["compos"]:
        color = TIER_COLORS.get(c["tier"], "#868e96")
        with st.container(border=True):
            st.markdown(f"<span style='background:{color};color:white;padding:2px 8px;border-radius:4px;"
                        f"font-weight:700'>{c['tier']}</span> &nbsp;**{c['compo']}**", unsafe_allow_html=True)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Placement moyen", c["placement_moyen"])
            m2.metric("Top 4", c["top4"], f"IC 95 % : {c['top4_ic95'][0]} – {c['top4_ic95'][1]}", delta_color="off")
            m3.metric("Victoire", c["victoire"])
            m4.metric("Compos", c["nb_compos"])
            st.caption(f"{STRATEGY_LABELS.get(c['strategie'], c['strategie'])} · carry {c['carry_degats']} · "
                       f"noyau : {', '.join(c['noyau'])}")
    st.caption(f"Source : {out['source']}")


def show_sources(res: agent.AgentResult) -> None:
    passages = {}
    for call in res.tool_calls:
        for p in (call.get("result") or {}).get("passages", []) if isinstance(call.get("result"), dict) else []:
            passages.setdefault(p["citation"], p)
    if not passages:
        return
    with st.expander(f"Passages des patch notes consultés ({len(passages)})"):
        for cit, p in passages.items():
            st.markdown(f"**{cit}**")
            st.text(p.get("texte", ""))


def show_check(res: agent.AgentResult) -> None:
    parts = [f"{len(res.tool_calls)} appels d'outils", f"{res.seconds} s"]
    if res.rewrites:
        parts.append(f"{res.rewrites} réécriture{'s' if res.rewrites > 1 else ''} demandée{'s' if res.rewrites > 1 else ''}")
    if res.ok:
        st.success("Chiffres et citations vérifiés · " + " · ".join(parts))
    else:
        msg = []
        if res.unverified:
            msg.append("nombres absents des données : " + ", ".join(agent._fmt(x) for x in res.unverified))
        if res.bad_citations:
            msg.append("citations introuvables : " + " ; ".join(res.bad_citations))
        st.warning("À vérifier : " + " · ".join(msg) + "  \n" + " · ".join(parts))


# --- page -----------------------------------------------------------------
info = tierlist_info()
with st.sidebar:
    st.header("TFT Meta Agent")
    st.write(f"Tier list maison : **{info['n_archetypes']} compos** tirées de **{info['n_boards']:,} plateaux** "
             f"Challenger à Master (Set {info['set']}, {info['period']}).".replace(",", " "))
    st.write(f"Modèle local : `{agent.DEFAULT_MODEL}` (Ollama)")
    st.write("Outils de l'agent : " + ", ".join(f"`{t['function']['name']}`" for t in TOOL_SPECS))
    st.caption("TFT Meta Agent n'est pas approuvé par Riot Games et ne reflète pas les opinions de Riot Games. "
               "Projet personnel, non commercial.")

st.title("♟️ Quelle compo méta joue comme toi ?")
st.write("L'agent détecte ton style (reroll, fast 8, fast 9, carry AP ou AD), cherche les compos de la méta "
         "qui se jouent de la même façon et vérifie ce que le dernier patch a changé.")

with st.form("demande"):
    mode = st.radio("Point de départ", ["Riot ID", "Liste d'unités"], horizontal=True)
    riot_id = st.text_input("Riot ID", placeholder="Pseudo#EUW")
    units = st.text_input("Unités (si « Liste d'unités »)", placeholder="Annie*3, Zac, Taric, Leona")
    st.caption("Marque les unités 3 étoiles avec `*3` (ex. `Annie*3`) pour détecter un reroll.")
    with st.expander("Envie d'essayer autre chose que d'habitude ?"):
        col1, col2 = st.columns(2)
        strategie = col1.selectbox("Stratégie", ["habitude", "reroll", "fast8", "fast9"],
                                   format_func=lambda s: "comme d'habitude" if s == "habitude" else STRATEGY_LABELS[s])
        degats = col2.selectbox("Carry", ["habitude", "AD", "AP"],
                                format_func=lambda s: "comme d'habitude" if s == "habitude" else s)
        extra = st.text_input("Précision libre (optionnel)", placeholder="Je joue souvent Jinx…")
    submitted = st.form_submit_button("Analyser", type="primary")

if submitted:
    if mode == "Riot ID" and "#" not in riot_id:
        st.error("Un Riot ID s'écrit Pseudo#TAG.")
        st.stop()
    if mode == "Liste d'unités" and not units.strip():
        st.error("Donne au moins une unité.")
        st.stop()
    question = build_question(mode, riot_id, units, strategie, degats, extra)
    with st.status("L'agent réfléchit…", expanded=True) as status:
        def on_event(kind: str, data: dict) -> None:
            if kind == "tool_start":
                status.update(label=TOOL_LABELS.get(data["name"], data["name"]) + "…")
                st.write(f"🔧 {TOOL_LABELS.get(data['name'], data['name'])}")
            elif kind == "tool_end" and isinstance(data["result"], dict) and "erreur" in data["result"]:
                st.write(f"⚠️ {data['result']['erreur']}")
            elif kind == "rewrite":
                st.write("🔁 Réponse renvoyée à l'agent : " + data["hint"].split(" ;")[0][:160])
        try:
            res = agent.run(question, agent.ollama_chat(), on_event=on_event)
        except Exception as e:  # noqa: BLE001 - Ollama arrêté, modèle absent…
            status.update(label="Erreur", state="error")
            st.error(f"L'agent n'a pas pu répondre : {e}. Ollama est-il lancé (`ollama serve`) ?")
            st.stop()
        status.update(label=f"Terminé en {res.seconds} s", state="complete", expanded=False)
    st.session_state["last"] = (question, res)

if "last" in st.session_state:
    question, res = st.session_state["last"]
    st.subheader("Ton style")
    show_style(res)
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Compos recommandées")
        show_comps(res)
    with right:
        st.subheader("L'avis de l'agent")
        st.markdown(res.answer)
        show_check(res)
        show_sources(res)
    with st.expander("Question envoyée à l'agent"):
        st.write(question)
