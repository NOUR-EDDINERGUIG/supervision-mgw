"""Documents techniques utilisés par le RAG : liste, nombre de pages, consultation (sans Streamlit).

La lecture des PDF utilise PyMuPDF (pip install pymupdf) ; sans lui, le nombre de pages est lu avec pypdf
(déjà installé pour le RAG) et seule la consultation d'une page en image est indisponible.
Un document ne se choisit jamais par chemin : on le retrouve par son nom dans docs/.
"""
from datetime import datetime
from pathlib import Path

from .rag import DOCS_DIR, fichiers_documentation

TYPES = {".pdf": "PDF", ".txt": "Texte", ".md": "Markdown"}


class DocumentsIndisponible(Exception):
    """Une fonctionnalité de consultation manque (PyMuPDF absent, fichier illisible...)."""


def _fitz():
    try:
        import pymupdf as fitz  # PyMuPDF récent
    except ImportError:
        try:
            import fitz  # anciens noms d'import (avertissement d'obsolescence dans les versions récentes)
        except ImportError:
            raise DocumentsIndisponible("PyMuPDF n'est pas installé : pip install pymupdf") from None
    return fitz


def nb_pages(chemin):
    """Nombre de pages d'un PDF, ou None (texte, fichier illisible)."""
    chemin = Path(chemin)
    if chemin.suffix.lower() != ".pdf":
        return None
    try:
        with _fitz().open(str(chemin)) as doc:
            return doc.page_count
    except Exception:
        pass
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(chemin)).pages)
    except Exception:
        return None


def lister_documents(dossier=DOCS_DIR):
    return [{"nom": p.name, "chemin": p, "type": TYPES.get(p.suffix.lower(), p.suffix.lstrip(".").upper()),
             "taille_ko": round(p.stat().st_size / 1024), "pages": nb_pages(p),
             "modifie": datetime.fromtimestamp(p.stat().st_mtime).strftime("%d/%m/%Y")}
            for p in fichiers_documentation(dossier)]


def retrouver(nom, dossier=DOCS_DIR):
    """Le document de docs/ qui porte ce nom, ou None (jamais de chemin fourni par l'utilisateur)."""
    return next((p for p in fichiers_documentation(dossier) if p.name == nom), None)


def rendre_page(chemin, page, zoom=1.6):
    """Image PNG (octets) de la page `page` (à partir de 1) d'un PDF."""
    fitz = _fitz()
    try:
        with fitz.open(str(chemin)) as doc:
            if not 1 <= page <= doc.page_count:
                raise DocumentsIndisponible(f"page {page} hors du document ({doc.page_count} pages)")
            return doc[page - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom)).tobytes("png")
    except DocumentsIndisponible:
        raise
    except Exception as e:
        raise DocumentsIndisponible(f"lecture impossible : {e}") from None


def texte_page(chemin, page):
    """Texte de la page d'un PDF, ou contenu d'un fichier texte (page ignorée)."""
    chemin = Path(chemin)
    if chemin.suffix.lower() != ".pdf":
        return chemin.read_text(encoding="utf-8", errors="ignore")
    try:
        with _fitz().open(str(chemin)) as doc:
            return doc[page - 1].get_text()
    except DocumentsIndisponible:
        pass
    except Exception as e:
        raise DocumentsIndisponible(f"lecture impossible : {e}") from None
    try:
        from pypdf import PdfReader
        return PdfReader(str(chemin)).pages[page - 1].extract_text() or ""
    except Exception as e:
        raise DocumentsIndisponible(f"lecture impossible : {e}") from None
