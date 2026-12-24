"""Configuration : lit le fichier .env à la racine du projet (clés API, modèles).

Importer ce module suffit : le .env est chargé une fois. Les variables déjà présentes
dans l'environnement du système ne sont jamais écrasées.

Variables reconnues (toutes optionnelles sauf au moins une clé si tu veux le LLM) :
    GEMINI_API_KEY, GROQ_API_KEY
    GEMINI_MODEL   (défaut : gemini-3.8-flash)
    GROQ_MODEL     (défaut : openai/gpt-oss-120b)
    LLM_ORDRE      (défaut : gemini,groq — le premier qui répond est utilisé)
"""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def charger_env(chemin=None):
    """Lit les lignes CLE=valeur d'un fichier .env (commentaires # et guillemets acceptés)."""
    chemin = Path(chemin) if chemin else RACINE / ".env"
    if not chemin.is_file():
        return
    for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, valeur = ligne.split("=", 1)
        os.environ.setdefault(cle.strip(), valeur.strip().strip("'\""))


charger_env()
