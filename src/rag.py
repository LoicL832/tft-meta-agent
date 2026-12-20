"""Recherche dans les patch notes (RAG) : découpage, index d'embeddings, recherche.

Les patch notes sont copiées à la main depuis le site officiel dans
``data/patch_notes/<patch>.md`` (texte brut, français ou anglais). Elles sont découpées
**par sujet** (une unité, un trait, un objet ou un changement système), et chaque passage
garde son patch, sa section et, pour les mises à jour de mi-patch, sa date : c'est ce qui
permet à l'agent de citer sa source.

Pour environ 200 passages, un index numpy suffit (pas besoin d'une base vectorielle).
Embeddings locaux via Ollama.

    python -m src.rag build                  # (re)construit l'index
    python -m src.rag search "Jinx a-t-elle été nerf ?"
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from src.db import ROOT
from src.static_data import load_items, load_traits, load_units

NOTES_DIR = ROOT / "data" / "patch_notes"
INDEX_PATH = ROOT / "data" / "rag_index.npz"     # régénérable, non versionné
CHUNKS_PATH = ROOT / "data" / "rag_chunks.json"
EMBED_MODEL = "bge-m3"  # multilingue : question en français, notes en anglais (voir eval/rag_embeddings.md)
# préfixes attendus par certains modèles pour distinguer documents et questions
PREFIXES = {"nomic-embed-text": ("search_document: ", "search_query: ")}
DOC_PREFIX, QUERY_PREFIX = PREFIXES.get(EMBED_MODEL, ("", ""))

ARROW_RE = re.compile(r"→|⇒|->|>>>")
DATE_HEADER_RE = re.compile(
    r"^(\d{1,2}\s+(JANVIER|FÉVRIER|MARS|AVRIL|MAI|JUIN|JUILLET|AOÛT|SEPTEMBRE|OCTOBRE|NOVEMBRE|DÉCEMBRE)"
    r"|(JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\s+\d{1,2}(ST|ND|RD|TH)?)$"
)
MIDPATCH_START_RE = re.compile(r"MI-PATCH|MID-PATCH")
MIDPATCH_END_RE = re.compile(r"SYSTÈMES|SYSTEM|PROBLÈMES CONNUS|KNOWN ISSUES|PATCH HIGHLIGHTS")
SHORT = 45  # au-delà, une ligne est une phrase, pas un titre


@dataclass
class Chunk:
    patch: str
    section: str
    sujet: str
    type: str                       # unite | trait | objet | systeme
    lignes: list[str] = field(default_factory=list)
    mi_patch: str | None = None      # date d'une mise à jour de mi-patch, ex. « 8 décembre »

    @property
    def citation(self) -> str:
        quand = f"Patch {self.patch}" + (f" (mi-patch du {self.mi_patch})" if self.mi_patch else "")
        return f"{quand} — {self.section.title()} — {self.sujet}"

    @property
    def text(self) -> str:
        return f"{self.citation}\n" + "\n".join(self.lignes)


# --- noms connus (unités, traits, objets) -----------------------------------
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("’", "'"))


@lru_cache(maxsize=1)
def known_names() -> dict[str, tuple[str, str]]:
    """Nom normalisé -> (type, nom affiché)."""
    names: dict[str, tuple[str, str]] = {}
    for it in load_items().values():
        if it.get("kind") in ("completed", "artifact", "special"):
            names[_norm(it["name"])] = ("objet", it["name"])
    for t in load_traits().values():
        names[_norm(t["name"])] = ("trait", t["name"])
    for api, u in load_units().items():
        names[_norm(u["name"])] = ("unite", u["name"])
        names[_norm(re.sub(r"^DA_|19", "", api))] = ("unite", u["name"])
    # graphies des patch notes : « Akali (K/DA) », « Akali (True Damage) », « Nunu & Willump »
    names.update({"akalikda": ("unite", "Akali KDA"), "akalitruedamage": ("unite", "Akali True Damage"),
                  "nunuwillump": ("unite", "Nunu"), "drmundo": ("unite", "Dr. Mundo")})
    return names


def entity_of(line: str) -> tuple[str, str] | None:
    return known_names().get(_norm(line)) if len(line) <= SHORT else None


MONTHS_FR = {"JANUARY": "janvier", "FEBRUARY": "février", "MARCH": "mars", "APRIL": "avril", "MAY": "mai",
             "JUNE": "juin", "JULY": "juillet", "AUGUST": "août", "SEPTEMBER": "septembre",
             "OCTOBER": "octobre", "NOVEMBER": "novembre", "DECEMBER": "décembre"}


def date_label(header: str) -> str:
    """'DECEMBER 8TH' -> '8 décembre' ; '8 DÉCEMBRE' -> '8 décembre'."""
    m = re.match(r"^([A-Z]+)\s+(\d{1,2})", header)
    if m and m.group(1) in MONTHS_FR:
        return f"{int(m.group(2))} {MONTHS_FR[m.group(1)]}"
    return header.lower()


def _is_section(line: str) -> bool:
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 3 and not any(c.islower() for c in letters) and not ARROW_RE.search(line)


def entities_in_prefix(prefix: str) -> list[tuple[str, str]]:
    """« Lillia and Neeko » / « Ashe et Lulu » / « Jinx » -> sujets connus (tous, ou aucun)."""
    parts = [x.strip() for x in re.split(r",|\band\b|\bet\b|&", prefix) if x.strip()]
    ents = [entity_of(x) for x in parts]
    return ents if ents and all(ents) else []


# --- découpage --------------------------------------------------------------
def parse_patch_notes(text: str, patch: str) -> list[Chunk]:
    """Découpe des patch notes en passages, un par (patch, mi-patch, sujet)."""
    chunks: dict[tuple, Chunk] = {}
    order: list[tuple] = []
    section, mi_patch, in_midpatch = "général", None, False
    current: Chunk | None = None

    def get(sujet: str, typ: str) -> Chunk:
        key = (mi_patch, typ, sujet) if typ != "systeme" else (mi_patch, section, sujet)
        if key not in chunks:
            chunks[key] = Chunk(patch, section, sujet, typ, mi_patch=mi_patch)
            order.append(key)
        return chunks[key]

    def add(chunk: Chunk, line: str) -> None:
        if line not in chunk.lignes:  # les « points forts » répètent le détail : pas de doublon
            chunk.lignes.append(line)

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _is_section(line):
            if MIDPATCH_START_RE.search(line):
                in_midpatch = True
            elif DATE_HEADER_RE.match(line):
                if in_midpatch:
                    mi_patch = date_label(line)
                continue
            elif MIDPATCH_END_RE.search(line):
                in_midpatch, mi_patch = False, None
            section, current = line, None
            continue
        ent = entity_of(line)
        if ent:
            current = get(ent[1], ent[0])
            continue
        # « Arcanist: While several of our classes… » : justification rattachée au sujet
        m = re.match(r"^([^:]{2,60}):\s+(.{40,})$", line)
        if m and entities_in_prefix(m.group(1)):
            for typ, name in entities_in_prefix(m.group(1)):
                add(get(name, typ), m.group(2))
            continue
        if current is None or (len(line) <= SHORT and not ARROW_RE.search(line)
                               and current.type == "systeme" and current.lignes):
            # nouveau sujet système : ligne courte qui n'est pas un changement chiffré
            if len(line) <= SHORT and not ARROW_RE.search(line) and not line.endswith(":"):
                current = get(line, "systeme")
                continue
            current = current or get(section.title(), "systeme")
        add(current, line)
    return [chunks[k] for k in order if chunks[k].lignes]


def load_chunks(notes_dir: Path = NOTES_DIR) -> list[Chunk]:
    out = []
    for path in sorted(notes_dir.glob("*.md")):
        out += parse_patch_notes(path.read_text(encoding="utf-8"), path.stem)
    return out


# --- embeddings et index ----------------------------------------------------
Embedder = Callable[[Sequence[str]], np.ndarray]


def ollama_embedder(model: str = EMBED_MODEL) -> Embedder:
    import ollama

    def embed(texts: Sequence[str]) -> np.ndarray:
        vecs = np.asarray(ollama.embed(model=model, input=list(texts))["embeddings"], dtype=np.float32)
        return vecs / np.linalg.norm(vecs, axis=1, keepdims=True)

    return embed


def build_index(embed: Embedder | None = None, notes_dir: Path = NOTES_DIR,
                index_path: Path = INDEX_PATH, chunks_path: Path = CHUNKS_PATH) -> int:
    embed = embed or ollama_embedder()
    chunks = load_chunks(notes_dir)
    vecs = embed([DOC_PREFIX + c.text for c in chunks])
    np.savez(index_path, vectors=vecs)
    chunks_path.write_text(json.dumps([asdict(c) for c in chunks], ensure_ascii=False, indent=1))
    return len(chunks)


class PatchNotesIndex:
    def __init__(self, embed: Embedder | None = None, index_path: Path = INDEX_PATH,
                 chunks_path: Path = CHUNKS_PATH):
        self.embed = embed or ollama_embedder()
        self.vectors = np.load(index_path)["vectors"]
        self.chunks = [Chunk(**c) for c in json.loads(chunks_path.read_text())]

    def mentioned(self, question: str) -> set[str]:
        """Sujets connus cités dans la question (mots ou groupes de 1 à 3 mots)."""
        words = re.findall(r"[\w'’&/.-]+", question)
        found = set()
        for n in (3, 2, 1):
            for i in range(len(words) - n + 1):
                ent = entity_of(" ".join(words[i:i + n]))
                if ent and len(_norm(" ".join(words[i:i + n]))) >= 3:
                    found.add(ent[1])
        return found

    def search(self, question: str = "", sujets: Sequence[str] = (), patchs: Sequence[str] = (),
               k: int = 5) -> list[dict]:
        """Passages pertinents : d'abord ceux des sujets nommés, puis par similarité."""
        wanted = {entity_of(s)[1] for s in sujets if entity_of(s)} | self.mentioned(question)
        ok = [i for i, c in enumerate(self.chunks) if not patchs or c.patch in set(patchs)]
        exact = [i for i in ok if self.chunks[i].sujet in wanted]
        picked = list(exact)
        # un sujet nommé suffit : compléter par similarité n'apporterait que du bruit
        if question and not exact:
            q = self.embed([QUERY_PREFIX + question])[0]
            sims = self.vectors[ok] @ q
            for j in np.argsort(-sims):
                if ok[j] not in picked:
                    picked.append(ok[j])
                if len(picked) >= k:
                    break
        picked = sorted(picked, key=lambda i: (self.chunks[i].patch, self.chunks[i].mi_patch or ""))
        return [{"citation": self.chunks[i].citation, "patch": self.chunks[i].patch,
                 "mi_patch": self.chunks[i].mi_patch, "sujet": self.chunks[i].sujet,
                 "texte": "\n".join(self.chunks[i].lignes)[:1200],
                 "correspondance": "nom" if i in exact else "similarite"} for i in picked]


@lru_cache(maxsize=1)
def default_index() -> PatchNotesIndex:
    if not INDEX_PATH.exists():
        build_index()
    return PatchNotesIndex()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    s = sub.add_parser("search")
    s.add_argument("question")
    s.add_argument("-k", type=int, default=5)
    args = ap.parse_args()
    if args.cmd == "build":
        print(f"{build_index()} passages indexés -> {INDEX_PATH.relative_to(ROOT)}")
    else:
        for r in default_index().search(args.question, k=args.k):
            print(f"\n[{r['correspondance']}] {r['citation']}\n{r['texte'][:400]}")


if __name__ == "__main__":
    main()
