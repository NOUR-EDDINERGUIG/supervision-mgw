"""Recherche documentaire (RAG) pour l'agent 2 : Cohere (embeddings + reclassement) + Chroma.

C'est ton moteur rag_generique.py, réduit à la RECHERCHE : il renvoie les meilleurs extraits de
la documentation. La rédaction du diagnostic est faite par l'agent 3 (un seul appel LLM, avec la
chaîne Gemini -> Groq de llm.py), plus besoin d'un second LLM.

Mise en route :
    1. pip install -r requirements-rag.txt        et   COHERE_API_KEY=... dans le .env
    2. mets tes PDF / TXT / MD dans le dossier docs/
    3. python -m sma.rag indexer                  (une fois, et quand docs/ change)
    4. python -m sma.rag "route set unavailable"  (test d'une recherche)

Si quelque chose manque (clé, modules, index), RagIndisponible est levée avec un message clair :
l'agent 2 continue alors sans documentation, rien ne plante.
"""
import hashlib
import os
import shutil
import sys
import time
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from . import config

DOCS_DIR = config.RACINE / "docs"
STORE_DIR = config.RACINE / "store_rag"
EMPREINTE = STORE_DIR / "empreinte.txt"
COLLECTION = "documentation_mgw"
EXTENSIONS = {".pdf", ".txt", ".md"}

CHUNK_SIZE = 3000
CHUNK_OVERLAP = 400
TOP_K = 30                  # candidats récupérés dans l'index
TOP_N = 12                  # extraits gardés après reclassement
SEUIL_SCORE = 0.1           # score de reclassement minimal pour garder un extrait
MAX_TOKENS_PAR_MIN = 60000  # quota d'embeddings (clé d'essai Cohere)
MAX_PAR_DOCUMENT = 3 


class RagIndisponible(Exception):
    """Le RAG ne peut pas être utilisé (clé, modules, index...). Le message dit quoi faire."""


# ============================================================ OUTILS (chargés à la demande)
@lru_cache(maxsize=1)
def _outils():
    if not os.getenv("COHERE_API_KEY", "").strip():
        raise RagIndisponible("COHERE_API_KEY absente (ajoute-la dans le fichier .env)")
    try:
        from langchain_chroma import Chroma
        from langchain_cohere import CohereEmbeddings, CohereRerank
        from langchain_community.document_loaders import PyPDFLoader, TextLoader
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError as e:
        raise RagIndisponible(f"module manquant ({e.name}) : pip install -r requirements-rag.txt") from None
    return SimpleNamespace(
        Chroma=Chroma, PyPDFLoader=PyPDFLoader, TextLoader=TextLoader, Decoupeur=RecursiveCharacterTextSplitter,
        embeddings=CohereEmbeddings(model="embed-multilingual-v3.0"),
        reclasseur=CohereRerank(model="rerank-multilingual-v3.0", top_n=2 * TOP_N))


def fichiers_documentation(dossier=DOCS_DIR):
    return sorted(p for p in Path(dossier).rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONS)


def empreinte(dossier=DOCS_DIR):
    """Signature des fichiers de docs/ : si elle change, l'index doit être reconstruit."""
    h = hashlib.md5()
    for p in fichiers_documentation(dossier):
        s = p.stat()
        h.update(f"{p.name}-{s.st_size}-{int(s.st_mtime)}".encode())
    h.update(f"{CHUNK_SIZE}-{CHUNK_OVERLAP}-{COLLECTION}".encode())
    return h.hexdigest()


# ============================================================ INDEXATION
def _charger(fichiers, o):
    docs = []
    for chemin in fichiers:
        if chemin.suffix.lower() == ".pdf":
            pages = o.PyPDFLoader(str(chemin)).load()
            if not any(p.page_content.strip() for p in pages):
                print(f"ATTENTION : {chemin.name} ne contient pas de texte (PDF scanné ? OCR nécessaire)")
        else:
            pages = o.TextLoader(str(chemin), encoding="utf-8").load()
        for p in pages:
            p.metadata["source"] = chemin.name
        docs.extend(pages)
    return docs


def _ajouter(index, lot, prevenir):
    for _ in range(4):
        try:
            index.add_documents(lot)
            return
        except Exception as e:
            if "429" not in str(e) and "rate" not in str(e).lower():
                raise
            prevenir("Quota atteint, nouvelle tentative dans 65 s...")
            time.sleep(65)
    raise RuntimeError("Indexation impossible après 4 tentatives")


def construire_index(dossier=DOCS_DIR, prevenir=print):
    """Lit les documents, les découpe, calcule les embeddings et enregistre l'index. Retourne le nombre de morceaux."""
    o = _outils()
    fichiers = fichiers_documentation(dossier)
    if not fichiers:
        raise RagIndisponible(f"aucun PDF, TXT ou MD dans {dossier}")
    morceaux = o.Decoupeur(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP).split_documents(_charger(fichiers, o))
    if STORE_DIR.exists():
        shutil.rmtree(STORE_DIR)
    index = o.Chroma(collection_name=COLLECTION, embedding_function=o.embeddings, persist_directory=str(STORE_DIR))

    prevenir(f"Indexation de {len(morceaux)} morceaux ({len(fichiers)} fichier(s))...")
    lot, jetons, faits = [], 0, 0
    for m in morceaux:
        t = len(m.page_content) // 3            # estimation prudente du nombre de tokens
        if lot and jetons + t > MAX_TOKENS_PAR_MIN:
            _ajouter(index, lot, prevenir)
            faits += len(lot)
            prevenir(f"{faits}/{len(morceaux)} morceaux indexés (pause quota 61 s)...")
            time.sleep(61)
            lot, jetons = [], 0
        lot.append(m)
        jetons += t
    if lot:
        _ajouter(index, lot, prevenir)
    EMPREINTE.write_text(empreinte(dossier))
    prevenir("Indexation terminée.")
    return len(morceaux)


def _ouvrir_index():
    o = _outils()
    if not EMPREINTE.exists():
        raise RagIndisponible("index absent : mets tes documents dans docs/ puis lance « python -m sma.rag indexer »")
    if EMPREINTE.read_text() != empreinte():
        raise RagIndisponible("index périmé (docs/ a changé) : relance « python -m sma.rag indexer »")
    return o.Chroma(collection_name=COLLECTION, embedding_function=o.embeddings, persist_directory=str(STORE_DIR))


# ============================================================ RECHERCHE
def diversifier(passages, max_par_document=MAX_PAR_DOCUMENT):
    """passages : [(score, extrait)] du plus au moins pertinent. Garde au plus N extraits par document,
    puis les TOP_N premiers : un guide qui répète le nom de la commande ne cache plus les autres."""
    compte, gardes = {}, []
    for score, p in passages:
        if compte.get(p["source"], 0) < max_par_document:
            compte[p["source"]] = compte.get(p["source"], 0) + 1
            gardes.append((score, p))
    return gardes[:TOP_N]


def chercher_documentation(requetes, index=None, reclasseur=None, au_moins=0, max_par_document=MAX_PAR_DOCUMENT):
    """requetes : liste de textes courts (celles préparées par l'agent 2, ou la question du chatbot).
    Retourne [{"source", "page", "extrait", "score"}], les plus pertinents d'abord.
    au_moins : si moins de N extraits dépassent le seuil de pertinence, on renvoie quand même les N
    meilleurs (utile pour le chatbot : c'est le LLM qui dira « je ne sais pas » si rien ne répond).
    index / reclasseur : injectables pour les tests."""
    requete = " ; ".join(r.strip() for r in requetes if r and r.strip())[:500]
    if not requete:
        return []
    if index is None:
        index = _ouvrir_index()
    if reclasseur is None:
        reclasseur = _outils().reclasseur
    candidats = index.as_retriever(search_kwargs={"k": TOP_K}).invoke(requete)
    if not candidats:
        return []
    passages = []                                    # (score brut, extrait)
    for d in reclasseur.compress_documents(candidats, requete):
        score = float(d.metadata.get("relevance_score", 0))
        page = d.metadata.get("page")
        passages.append((score, {"source": Path(str(d.metadata.get("source", "?"))).name,

                                 "page": page + 1 if isinstance(page, int) else None,
                                 "extrait": d.page_content.strip(), "score": round(score, 3)}))
    passages = diversifier(passages, max_par_document)
    gardes = [p for s, p in passages if s > SEUIL_SCORE]
    if len(gardes) < au_moins:
        gardes = [p for _, p in passages[:au_moins]]
    return gardes


def etat_index():
    """None si l'index est prêt, sinon le message qui dit quoi faire (pour l'interface)."""
    try:
        _ouvrir_index()
        return None
    except RagIndisponible as e:
        return str(e)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        if sys.argv[1] == "indexer":
            print(f"{construire_index()} morceaux indexés.")
        else:
            for p in chercher_documentation([" ".join(sys.argv[1:])]):
                print(f"[{p['source']} p.{p['page']}] score {p['score']}\n{p['extrait'][:400]}\n")
    except RagIndisponible as e:
        sys.exit(f"RAG indisponible : {e}")
