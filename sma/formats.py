"""Formats d'affichage communs : une seule façon d'écrire une date dans toute l'application."""
from datetime import datetime


def date_fr(iso):
    """'2026-12-01T01:26:40' -> '01/12/2026 01:26'. Chaîne vide si pas de date ; texte inchangé s'il n'est pas une date."""
    if not iso:
        return ""
    try:
        return datetime.fromisoformat(str(iso)).strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return str(iso)


def date_courte(iso):
    """'2026-12-01T01:26:40' -> '01/12 01:26' (axes de graphiques)."""
    try:
        return datetime.fromisoformat(str(iso)).strftime("%d/%m %H:%M")
    except ValueError:
        return str(iso)


def est_admin(utilisateur):
    return bool(utilisateur) and utilisateur.get("role") == "admin"


def message_erreur(erreur, admin=False):
    """Message lisible pour l'équipe ; le détail technique n'est montré qu'à l'administrateur."""
    texte = str(erreur)
    bas = texte.lower()
    if "llm" in bas or "clé" in bas or "api" in bas or "quota" in bas or "429" in bas:
        court = "Le service d'analyse intelligente est momentanément indisponible. Réessayez dans quelques minutes, ou décochez « Utiliser le LLM »."
    else:
        court = "L'opération n'a pas pu aboutir. Réessayez ; si le problème continue, contactez l'administrateur."
    return f"{court}\n\nDétail technique : {texte}" if admin else court