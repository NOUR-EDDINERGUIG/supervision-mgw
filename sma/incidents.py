"""Incidents = problèmes (P1, P2...) regroupés par l'agent 2 lors d'une analyse.

Identifiant : INC-<numéro d'analyse>-<P n>. Équipement = nœud analysé. Date = date de l'analyse.
Statut = état de la validation par l'équipe réseau (voir sma/validation.py).
Tout vient de l'historique SQLite (sma/stockage.py) ; ce module ne dépend pas de Streamlit.
"""
from datetime import date, datetime

from . import stockage
from . import validation as v

ORDRE_GRAVITE = {"critique": 0, "majeure": 1, "mineure": 2, "info": 3}
STATUTS = {v.EN_ATTENTE: "À valider", v.ACCEPTE: "Validé", v.MODIFIE: "Validé (modifié)", v.RELANCE: "Nouveau diagnostic à valider"}
A_TRAITER = (v.EN_ATTENTE, v.RELANCE)


def identifiant(analyse_id, probleme_id):
    return f"INC-{analyse_id}-{probleme_id}"


def depuis_base(chemin=None, limite_analyses=200):
    """Tous les incidents, les plus récents d'abord puis les plus graves."""
    analyses = stockage.lister_analyses(limite_analyses, chemin)
    decisions = stockage.lister_decisions(limite=100000, chemin=chemin)       # récentes d'abord
    derniere = {}
    for d in decisions:
        derniere.setdefault((d["analyse_id"], d["probleme_id"]), d)
    incidents = []
    for a in analyses:
        for p in a["problemes"]:
            d = derniere.get((a["id"], p["id"]))
            etat = {"accepte": v.ACCEPTE, "modifie": v.MODIFIE, "refuse": v.RELANCE}[d["decision"]] if d else v.EN_ATTENTE
            incidents.append({"id": identifiant(a["id"], p["id"]), "analyse_id": a["id"], "probleme_id": p["id"],
                              "titre": p["titre"], "gravite": p["gravite"], "confiance": p["confiance"],
                              "noeud": a["noeud"], "date": a["date"], "fichier": a.get("fichier"),
                              "etat": etat, "statut": STATUTS[etat]})
    return sorted(incidents, key=lambda i: (i["date"], -ORDRE_GRAVITE.get(i["gravite"], 9)), reverse=True)


def _jour(iso):
    return datetime.fromisoformat(iso).date()


def filtrer(incidents, gravites=None, etats=None, debut=None, fin=None, recherche=""):
    """gravites / etats : listes de valeurs à garder (None ou vide = tout). debut / fin : dates (incluses)."""
    texte = (recherche or "").strip().lower()
    sortie = []
    for i in incidents:
        if gravites and i["gravite"] not in gravites:
            continue
        if etats and i["etat"] not in etats:
            continue
        jour = _jour(i["date"])
        if isinstance(debut, date) and jour < debut:
            continue
        if isinstance(fin, date) and jour > fin:
            continue
        if texte and texte not in " ".join(str(i.get(k) or "") for k in ("id", "titre", "noeud", "fichier")).lower():
            continue
        sortie.append(i)
    return sortie


ANOMALIES = ("PROBLEM", "WARNING", "UNPARSED")        # INFO et OK ne sont pas des anomalies


def nb_anomalies(statuts):
    """Commandes en anomalie d'une analyse, d'après son dictionnaire de statuts de détection."""
    return sum(statuts.get(k, 0) for k in ANOMALIES)


def compter_par_gravite(incidents):
    return {g: sum(i["gravite"] == g for i in incidents) for g in ORDRE_GRAVITE}


def en_attente_de_validation(incidents):
    return sum(i["etat"] in A_TRAITER for i in incidents)


def decisions_chronologiques(analyse_id, chemin=None):
    """Décisions d'une analyse sous la forme attendue par validation.py : plus anciennes d'abord."""
    lignes = stockage.lister_decisions(limite=100000, analyse_id=analyse_id, chemin=chemin)
    return [{"probleme_id": d["probleme_id"], "decision": d["decision"], "commentaire": d["commentaire"] or "",
             "date": d["date"], "cause": d["cause"], "actions": d["actions"]} for d in reversed(lignes)]


def modifications(decisions):
    """{probleme_id: {"cause_probable", "actions"}} pour les problèmes dont la dernière décision est « modifie »."""
    dernieres = {}
    for d in decisions:
        dernieres[d["probleme_id"]] = d
    return {pid: {"cause_probable": d["cause"], "actions": list(d["actions"])}
            for pid, d in dernieres.items() if d["decision"] == "modifie"}


def diagnostics_refuses(decisions):
    """{probleme_id: [{"cause_probable", "actions", "commentaire"}]} : les diagnostics écartés, du plus ancien au plus récent."""
    sortie = {}
    for d in decisions:
        if d["decision"] == "refuse":
            sortie.setdefault(d["probleme_id"], []).append(
                {"cause_probable": d["cause"], "actions": list(d["actions"]), "commentaire": d["commentaire"]})
    return sortie


def charger(analyse_id, chemin=None):
    """Tout ce qu'il faut pour afficher une analyse : {analyse, resultat (ou None), decisions}.
    resultat['decisions'] est rempli à partir de la base."""
    analyse = stockage.lire_analyse(analyse_id, chemin)
    if analyse is None:
        return None
    resultat = stockage.charger_resultat(analyse_id, chemin)
    decisions = decisions_chronologiques(analyse_id, chemin)
    if resultat is not None:
        resultat["decisions"] = [{"probleme_id": d["probleme_id"], "decision": d["decision"], "commentaire": d["commentaire"]}
                                 for d in decisions]
    return {"analyse": analyse, "resultat": resultat, "decisions": decisions}


def trouver(resultat, probleme_id):
    """(problème de l'agent 2, diagnostic de l'agent 3) pour un identifiant P n ; None si absent."""
    e2, e3 = (resultat or {}).get("etape2") or {}, (resultat or {}).get("etape3") or {}
    p = next((x for x in e2.get("problemes", []) if x["id"] == probleme_id), None)
    d = next((x for x in e3.get("diagnostics", []) if x["probleme_id"] == probleme_id), None)
    return p, d
