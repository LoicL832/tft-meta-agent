"""Agent de recommandation TFT : un LLM local (Ollama) qui appelle les outils de ``src.tools``.

    python -m src.agent "Je joue souvent reroll Annie, quelle compo de la méta me conviendrait ?"
    python -m src.agent "Analyse le style de Pseudo#EUW" -v

Garde-fou : chaque nombre de la réponse doit apparaître dans un résultat d'outil (ou dans la
question). Sinon, l'agent doit réécrire sa réponse ; si les nombres restent introuvables, la
réponse est renvoyée avec la liste des nombres non vérifiés.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from src.tools import TOOL_SPECS, call_tool

# Changer de modèle : cette ligne, ou la variable d'environnement TFT_AGENT_MODEL.
DEFAULT_MODEL = os.environ.get("TFT_AGENT_MODEL", "qwen3:30b-a3b-instruct-2507-q4_K_M")
MAX_STEPS = 8          # appels au LLM par question (outils compris)
SMALL_INTS = set(range(0, 11))  # « top 4 », « 3 compos », « niveau 8 » : pas des statistiques

SYSTEM_PROMPT = """Tu es un coach de Teamfight Tactics (TFT), Set 19. Tu recommandes des compos adaptées au \
style de jeu du joueur, à partir d'outils qui interrogent une base de parties classées de haut niveau \
(Challenger, Grandmaster, Master, serveur EUW) et les patch notes officielles.

Règles :
1. N'invente JAMAIS de chiffre. Toute statistique (placement moyen, taux de top 4, victoire, coût, \
nombre de parties) doit venir d'un résultat d'outil, recopiée telle quelle. Si un outil ne la donne pas, \
ne la donne pas.
2. Pour recommander une compo : détermine d'abord le style (style_joueur pour un Riot ID, style_compo \
pour une liste d'unités), puis appelle compos_meta_proches avec le champ « profil » renvoyé. \
Si le joueur veut essayer autre chose que d'habitude (« je veux tester de l'AD », « autre chose que \
du reroll »), passe aussi strategie (reroll, fast8, fast9) et/ou degats (AD, AP) à compos_meta_proches ; \
sans Riot ID ni unités, appelle-le directement avec ces filtres.
3. Pour toute question sur un changement d'équilibrage, appelle chercher_patch_notes et recopie la \
citation fournie en entier, entre parenthèses, mention du mi-patch comprise. Ne parle pas d'un \
changement que les passages ne contiennent pas, et n'affirme jamais qu'il n'y a « aucun changement » \
sans avoir appelé chercher_patch_notes. Un sujet sans passage renvoyé n'a pas changé : ne lui \
attribue aucun changement.
4. La tier list décrit le patch 19.1. Quand tu recommandes une compo, vérifie avec chercher_patch_notes \
(unités du noyau et traits, patch 19.2) si elle a été modifiée depuis, et dis-le.
5. Si les données manquent (joueur introuvable, unité inconnue, aucun passage), dis-le clairement.
6. Réponds en français, comme dans une conversation, de façon concise (une quinzaine de lignes au plus). \
Pour une recommandation : le style détecté en une phrase, puis pour chaque compo son nom, son tier, son \
placement moyen, son top 4 et sa victoire sur une ligne, puis seulement les changements de patch de ses \
unités et traits (pas les sujets inchangés). Ne recopie pas les champs techniques des outils (distance, \
intervalle de confiance, part du noyau) : l'interface les affiche à part.
7. C'est une conversation : appuie-toi sur les échanges précédents. Pour une question de suivi, ne rappelle \
un outil que si l'information n'a pas déjà été obtenue."""

NUMBER_RE = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?")
CITATION_RE = re.compile(r"Patch \d+\.\d+(?: \(mi-patch du [^)]+\))? — [^()\n]+?— [^()\n*]+")
MAX_CORRECTIONS = 2  # réécritures demandées au LLM par question


# --- vérification des nombres ---------------------------------------------
def numbers_in(text: str) -> set[float]:
    """Nombres d'un texte. '4,56' et '4.56' donnent 4.56 ; '19.2' (patch) donne 19.2."""
    out = set()
    for m in NUMBER_RE.findall(text):
        try:
            out.add(round(float(m.replace(",", ".")), 4))
        except ValueError:
            pass
    return out


def allowed_numbers(sources: list[str]) -> set[float]:
    """Nombres autorisés : ceux des sources, plus leurs formes en pourcentage (0.919 -> 91.9, 92)."""
    allowed: set[float] = set()
    for s in sources:
        for x in numbers_in(s):
            allowed |= {x, round(x * 100, 1), float(round(x * 100)), float(round(x)), round(x, 1)}
    return allowed


STAT_CONTEXT_RE = re.compile(r"\s*%|\s*pour ?cent")


def unverified_numbers(answer: str, sources: list[str]) -> list[float]:
    """Nombres de la réponse absents des sources. Un petit entier (« 3 compos ») est toléré, sauf
    s'il ressemble à une statistique : suivi de « % » ou précédé d'un signe (« +10 % »)."""
    allowed = allowed_numbers(sources)
    bad = set()
    for m in NUMBER_RE.finditer(answer):
        try:
            x = round(float(m.group().replace(",", ".")), 4)
        except ValueError:
            continue
        if x in allowed:
            continue
        stat_like = (STAT_CONTEXT_RE.match(answer, m.end())
                     or answer[max(0, m.start() - 1):m.start()] in ("+", "-", "−"))
        if x in SMALL_INTS and not stat_like:
            continue
        bad.add(x)
    return sorted(bad)


def unknown_citations(answer: str, citations: set[str]) -> list[str]:
    """Citations « Patch X — Section — Sujet » de la réponse qu'aucun passage renvoyé ne porte."""
    norm = lambda c: re.sub(r"\s+", " ", c).strip(" .,;:").lower()
    known = {norm(c) for c in citations}
    return [c.strip() for c in CITATION_RE.findall(answer) if norm(c) not in known]


def _subjects_to_check(tool_calls: list[dict]) -> list[str]:
    """Unités du noyau et traits des compos recommandées (dernier appel à compos_meta_proches)."""
    last = next((c for c in reversed(tool_calls) if c["name"] == "compos_meta_proches"), None)
    subjects: list[str] = []
    for compo in (last or {}).get("result", {}).get("compos", []):
        traits = compo["compo"].split(" — ", 1)[-1].split(" / ")
        for x in compo.get("noyau", [])[:5] + traits:
            if x not in subjects:
                subjects.append(x)
    return subjects


def review(answer: str, sources: list[str], citations: set[str], tool_calls: list[dict]) -> tuple[list[float], list[str], str | None]:
    """Contrôles d'une réponse finale : (nombres non vérifiés, citations inconnues, consigne de correction)."""
    bad_nums, bad_cits = unverified_numbers(answer, sources), unknown_citations(answer, citations)
    problems = []
    if bad_nums:
        problems.append(f"ces nombres n'apparaissent dans aucun résultat d'outil : {', '.join(map(_fmt, bad_nums))}")
    if bad_cits:
        problems.append(f"ces citations ne correspondent à aucun passage renvoyé : {'; '.join(bad_cits)}")
    called = [c["name"] for c in tool_calls]
    if "compos_meta_proches" in called and "chercher_patch_notes" not in called[called.index("compos_meta_proches"):]:
        problems.append("tu recommandes des compos sans avoir vérifié les patch notes : appelle chercher_patch_notes "
                        f"avec unites={json.dumps(_subjects_to_check(tool_calls), ensure_ascii=False)}")
    hint = ("Corrige ta réponse : " + " ; ".join(problems) + ". Puis réécris ta réponse COMPLÈTE (toutes ses "
            "parties, pas seulement la correction), en recopiant uniquement les chiffres "
            "et citations des outils.") if problems else None
    return bad_nums, bad_cits, hint


# --- boucle -----------------------------------------------------------------
ChatFn = Callable[[list[dict]], dict]   # messages -> {"content": str, "tool_calls": [{"name", "arguments"}]}


def ollama_chat(model: str = DEFAULT_MODEL, temperature: float = 0.0) -> ChatFn:
    import ollama

    def chat(messages: list[dict]) -> dict:
        r = ollama.chat(model=model, messages=messages, tools=TOOL_SPECS,
                        options={"temperature": temperature, "num_ctx": 16384})
        calls = [{"name": c.function.name, "arguments": dict(c.function.arguments or {})}
                 for c in (r.message.tool_calls or [])]
        content = re.sub(r"<think>.*?</think>", "", r.message.content or "", flags=re.S).strip()
        return {"content": content, "tool_calls": calls}

    return chat


@dataclass
class AgentResult:
    question: str
    answer: str
    tool_calls: list[dict] = field(default_factory=list)   # {"name", "arguments", "result"}
    unverified: list[float] = field(default_factory=list)
    bad_citations: list[str] = field(default_factory=list)
    rewrites: int = 0
    seconds: float = 0.0
    sources: list[str] = field(default_factory=list)      # textes qui justifient les chiffres
    citations: set[str] = field(default_factory=set)       # citations des passages renvoyés

    @property
    def ok(self) -> bool:
        return not self.unverified and not self.bad_citations


def run(question: str, chat: ChatFn | None = None, max_steps: int = MAX_STEPS, verbose: bool = False,
        on_event: Callable[[str, dict], None] | None = None,
        history: list[AgentResult] | None = None) -> AgentResult:
    """Boucle de l'agent. on_event(type, données) est appelé à chaque étape (« tool_start »,
    « tool_end », « rewrite »), pour un affichage en direct (démo Streamlit).

    history : tours précédents de la conversation. Leurs questions et réponses sont rejouées
    au modèle, et leurs résultats d'outils restent des sources valides pour les chiffres et
    les citations (on peut reparler d'une compo sans rappeler l'outil).
    """
    emit = on_event or (lambda kind, data: None)
    chat = chat or ollama_chat()
    t0 = time.time()
    history = history or []
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in history:
        messages += [{"role": "user", "content": turn.question}, {"role": "assistant", "content": turn.answer}]
    messages.append({"role": "user", "content": question})
    res = AgentResult(question, "")
    sources = [SYSTEM_PROMPT, question]  # « patch 19.1 », « Set 19 » viennent du prompt
    citations: set[str] = set()
    for turn in history:
        sources += turn.sources
        citations |= turn.citations
    answer = ""
    for _ in range(max_steps):
        reply = chat(messages)
        if reply["tool_calls"]:
            messages.append({"role": "assistant", "content": reply["content"], "tool_calls": [
                {"function": {"name": c["name"], "arguments": c["arguments"]}} for c in reply["tool_calls"]]})
            for c in reply["tool_calls"]:
                emit("tool_start", c)
                out = call_tool(c["name"], c["arguments"])
                emit("tool_end", {**c, "result": out})
                payload = json.dumps(out, ensure_ascii=False)
                sources.append(payload)
                citations |= {p["citation"] for p in out.get("passages", []) if isinstance(p, dict)}
                res.tool_calls.append({**c, "result": out})
                messages.append({"role": "tool", "content": payload, "tool_name": c["name"]})
                if verbose:
                    print(f"  -> {c['name']}({json.dumps(c['arguments'], ensure_ascii=False)[:120]})")
            continue
        answer = reply["content"]
        bad_nums, bad_cits, hint = review(answer, sources, citations, res.tool_calls)
        if hint and res.rewrites < MAX_CORRECTIONS:
            res.rewrites += 1
            emit("rewrite", {"hint": hint, "numbers": bad_nums, "citations": bad_cits})
            if verbose:
                print(f"  !! {hint[:200]}")
            messages += [{"role": "assistant", "content": answer}, {"role": "user", "content": hint}]
            continue
        res.unverified, res.bad_citations = bad_nums, bad_cits
        break
    else:
        answer = answer or "Je n'ai pas pu terminer l'analyse (trop d'étapes)."
    res.answer, res.seconds = answer, round(time.time() - t0, 1)
    res.sources, res.citations = sources, citations
    return res


def _fmt(x: float) -> str:
    return str(int(x)) if x == int(x) else str(x)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("-v", "--verbose", action="store_true", help="affiche les appels d'outils")
    args = ap.parse_args()
    res = run(args.question, ollama_chat(args.model), verbose=args.verbose)
    print("\n" + res.answer)
    print(f"\n[{len(res.tool_calls)} appels d'outils, {res.seconds} s"
          + (f", {res.rewrites} réécriture" if res.rewrites else "")
          + (f", NOMBRES NON VÉRIFIÉS : {', '.join(map(_fmt, res.unverified))}" if res.unverified else ", chiffres vérifiés")
          + (f", CITATIONS INCONNUES : {'; '.join(res.bad_citations)}" if res.bad_citations else "")
          + "]")


if __name__ == "__main__":
    main()
