"""État général du système, pour l'indicateur du menu de gauche et la page Paramètres.

Aucun appel réseau : on vérifie seulement que les clés sont présentes, que la base s'ouvre et que
l'index documentaire correspond aux fichiers de docs/. Ce module ne dépend pas de Streamlit.
Les valeurs des clés ne sont jamais renvoyées, seulement leur présence.
"""
import os

from . import config, stockage
from .rag import DOCS_DIR, EMPREINTE, EXTENSIONS, empreinte, fichiers_documentation  # noqa: F401


def cle_presente(nom):
    return bool(os.getenv(nom, "").strip())


def etat_llm():
    """(ton, détail) : quels fournisseurs ont une clé, dans l'ordre configuré."""
    ordre = [n.strip() for n in os.getenv("LLM_ORDRE", "gemini,groq").split(",") if n.strip()]
    cles = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}
    prets = [n for n in ordre if n in cles and cle_presente(cles[n])]
    if not prets:
        return "danger", "aucune clé"
    return ("ok" if len(prets) == len(ordre) else "attention"), " → ".join(prets)


def etat_index_doc():
    """(ton, détail) sans ouvrir Chroma : présence des documents, de la clé Cohere et de l'empreinte."""
    fichiers = fichiers_documentation()
    if not fichiers:
        return "attention", "aucun document"
    if not cle_presente("COHERE_API_KEY"):
        return "danger", "clé Cohere absente"
    if not EMPREINTE.exists():
        return "attention", "à indexer"
    try:
        a_jour = EMPREINTE.read_text() == empreinte()
    except OSError:
        a_jour = False
    return ("ok", f"{len(fichiers)} doc.") if a_jour else ("attention", "index périmé")


def etat_base():
    try:
        n = stockage.statistiques()["nb_analyses"]
        return "ok", f"{n} analyse(s)"
    except Exception:
        return "danger", "inaccessible"


def etat_systeme():
    """{'global': (ton, libellé), 'composants': [(nom, détail, ton)]}."""
    llm, rag, base = etat_llm(), etat_index_doc(), etat_base()
    composants = [("LLM", llm[1], llm[0]), ("Documentation", rag[1], rag[0]), ("Historique", base[1], base[0])]
    tons = [c[2] for c in composants]
    if "danger" in tons:
        glob = ("danger", "Système dégradé")
    elif "attention" in tons:
        glob = ("attention", "Fonctionnel, à vérifier")
    else:
        glob = ("ok", "Système opérationnel")
    return {"global": glob, "composants": composants}


BIBLIOTHEQUES = ["streamlit", "langgraph", "plotly", "pymupdf", "pypdf", "langchain-chroma", "langchain-cohere"]


def dependances():
    """{nom: version ou None} des bibliothèques principales (None = non installée)."""
    from importlib import metadata
    sortie = {}
    for nom in BIBLIOTHEQUES:
        try:
            sortie[nom] = metadata.version(nom)
        except metadata.PackageNotFoundError:
            sortie[nom] = None
    return sortie


def configuration_llm():
    """Réglages du LLM sans aucune clé : ordre, modèles, présence des clés."""
    return {"ordre": [n.strip() for n in os.getenv("LLM_ORDRE", "gemini,groq").split(",") if n.strip()],
            "gemini_modele": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"), "groq_modele": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            "cles": {"GEMINI_API_KEY": cle_presente("GEMINI_API_KEY"), "GROQ_API_KEY": cle_presente("GROQ_API_KEY"),
                     "COHERE_API_KEY": cle_presente("COHERE_API_KEY")}}
