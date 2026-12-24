"""Fonctions de décision du superviseur (agent 1), SANS dépendance à LangGraph.

Elles sont utilisées par les nœuds et les arêtes conditionnelles de superviseur.py,
mais elles ne font qu'inspecter l'état (un dict) et renvoyer un résultat simple :
elles se testent donc seules, sans installer LangGraph.
"""
SEUIL_PEU_FIABLE = 0.5     # si la moitié ou plus des diagnostics sont "faible", on retente


def a_des_anomalies(rapport):
    return rapport["statut_global"] != "OK"


def part_peu_fiable(etape3):
    if not etape3["diagnostics"]:
        return 0.0
    n = sum(d["confiance"] == "faible" for d in etape3["diagnostics"])
    return n / len(etape3["diagnostics"])


def vaut_la_peine_de_relancer(etape3):
    """On ne relance que si le LLM a répondu (sinon il échouera probablement encore pour la
    même raison : pas de clé, pas de réseau) ET que trop de diagnostics restent peu fiables."""
    return etape3["source"] == "LLM" and part_peu_fiable(etape3) >= SEUIL_PEU_FIABLE


def route_apres_lecture(etat) -> str:
    """etat : dict avec au moins la clé 'rapport'. Renvoie 'anomalie' ou 'rien'."""
    return "anomalie" if a_des_anomalies(etat["rapport"]) else "rien"


def route_apres_diagnostic(etat) -> str:
    """etat : dict avec 'tentative', 'max_relances', 'etape3'. Renvoie 'relancer' ou 'fin'.
    'tentative' compte les passages de l'agent 2 (1 après le premier) : relances déjà faites = tentative - 1."""
    relances_faites = etat["tentative"] - 1
    if relances_faites < etat["max_relances"] and vaut_la_peine_de_relancer(etat["etape3"]):
        return "relancer"
    return "fin"
