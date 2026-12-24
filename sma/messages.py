"""Messages structurés (JSON) échangés avec le LLM et entre les agents : lecture sûre."""
import json
import re


def lire_json(reponse, ouvrant="{"):
    """Extrait le JSON d'une réponse de LLM (même s'il ajoute ```json ou du texte autour).
    ouvrant : "{" pour un objet, "[" pour une liste."""
    reponse = re.sub(r"^```(?:json)?|```$", "", reponse.strip(), flags=re.M)
    debut = reponse.find(ouvrant)
    if debut < 0:
        raise ValueError("pas de JSON dans la réponse")
    donnees, _ = json.JSONDecoder().raw_decode(reponse[debut:])
    return donnees


def en_liste(valeur):
    """Force une liste de textes (le LLM peut renvoyer un texte seul ou autre chose)."""
    if isinstance(valeur, str):
        return [valeur]
    return [str(v) for v in valeur] if isinstance(valeur, list) else []
