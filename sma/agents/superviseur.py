"""Agent 1 — Superviseur, construit avec LangGraph (pip install langgraph).

Il ne lit pas les logs et ne diagnostique pas : il décide QUAND appeler quoi, selon les résultats.

    START -> lire_log --(rien)--> arret -> END
                 \\--(anomalie)--> agent2 -> agent3 --(fin)--> transmission -> END
                                      ^                 \\
                                      \\--(relancer)-- relance_note

Décisions prises par les arêtes conditionnelles (visibles dans "trace") :
  1. Aucune anomalie -> "arret" : les agents 2 et 3 ne sont jamais appelés.
  2. Sinon -> agent 2 (regroupement) puis agent 3 (diagnostic), toujours dans cet ordre.
  3. Trop de diagnostics en confiance « faible » ET LLM qui a répondu -> on reboucle vers l'agent 2.
  4. Sinon -> "transmission" : le résultat part vers l'équipe réseau, dans l'interface.

Chaque nœud est chronométré : l'état porte un « journal » (une entrée par passage : nœud, début, fin,
durée) que l'interface affiche dans la page Pipeline. La « trace » (texte) reste inchangée.

Le refus d'une recommandation par l'équipe réseau est un événement externe (un clic dans
l'interface), géré hors du graphe par `relancer_apres_refus`.

Utilisation :
    from sma.agents.superviseur import executer_pipeline, enregistrer_decision, relancer_apres_refus

    resultat = executer_pipeline(texte_du_log)       # llm=... pour injecter un autre LLM
    resultat["decisions"] = enregistrer_decision(resultat["decisions"], "P1", "refuse", "pas la bonne cause")
    resultat = relancer_apres_refus(resultat, "P1", "pas la bonne cause")   # relance seulement P1
"""
import functools
import operator
import time
from datetime import datetime
from typing import Annotated, Optional

from typing_extensions import TypedDict

from langgraph.graph import END, START, StateGraph

from ..detection import analyser_log
from .analyse import analyser_agent2
from .diagnostic import analyser_agent3
from .routage import part_peu_fiable, route_apres_diagnostic, route_apres_lecture

DECISIONS = ("accepte", "modifie", "refuse")


class EtatPipeline(TypedDict):
    texte_log: str
    llm: Optional[object]          # fonction f(consigne, message) -> texte, ou None (Gemini puis Groq)
    rag: Optional[object]          # fonction f(requetes) -> extraits de documentation, ou None
    max_relances: int
    tentative: int
    rapport: Optional[dict]
    etape2: Optional[dict]
    etape3: Optional[dict]
    trace: Annotated[list[str], operator.add]   # chaque nœud AJOUTE ses lignes, il ne les remplace pas
    journal: Annotated[list[dict], operator.add]  # une entrée chronométrée par passage dans un nœud


def chronometre(nom):
    """Décorateur : ajoute au retour du nœud une entrée de journal {noeud, debut, fin, duree_s}."""
    def decorateur(fonction):
        @functools.wraps(fonction)
        def enveloppe(etat):
            debut, t0 = datetime.now().isoformat(timespec="milliseconds"), time.perf_counter()
            maj = fonction(etat)
            entree = {"noeud": nom, "debut": debut, "fin": datetime.now().isoformat(timespec="milliseconds"),
                      "duree_s": round(time.perf_counter() - t0, 3)}
            return {**maj, "journal": [entree]}
        return enveloppe
    return decorateur


# ============================================================ 1. NŒUDS DU GRAPHE
# Les fonctions de décision (route_apres_lecture, route_apres_diagnostic...) viennent de routage.py,
# testées à part, sans LangGraph.
# Chaque nœud reçoit l'état et renvoie SEULEMENT ce qu'il change (LangGraph fusionne le reste).
@chronometre("lire_log")
def noeud_lire_log(etat: EtatPipeline) -> dict:
    rapport = analyser_log(etat["texte_log"])
    return {"rapport": rapport,
            "trace": [f"Agent 1 : log lu, nœud {rapport['noeud']}, statut global {rapport['statut_global']}."]}


@chronometre("arret")
def noeud_arret(etat: EtatPipeline) -> dict:
    return {"trace": ["Agent 1 : aucune anomalie détectée -> arrêt, agents 2 et 3 non appelés."]}


@chronometre("agent2")
def noeud_agent2(etat: EtatPipeline) -> dict:
    etape2 = analyser_agent2(etat["rapport"], etat["llm"], etat["rag"])
    tentative = etat["tentative"] + 1
    return {"etape2": etape2, "tentative": tentative,
            "trace": [f"Agent 2 (tentative {tentative}) : {len(etape2['problemes'])} problème(s) "
                      f"regroupé(s) (source : {etape2['source']}) ; documentation : {etape2['rag']}."]}


@chronometre("agent3")
def noeud_agent3(etat: EtatPipeline) -> dict:
    etape3 = analyser_agent3(etat["etape2"], etat["llm"])
    n_faible = sum(d["confiance"] == "faible" for d in etape3["diagnostics"])
    return {"etape3": etape3,
            "trace": [f"Agent 3 (tentative {etat['tentative']}) : {len(etape3['diagnostics'])} diagnostic(s), "
                      f"dont {n_faible} en confiance faible (source : {etape3['source']})."]}


@chronometre("relance_note")
def noeud_relance_note(etat: EtatPipeline) -> dict:
    part = round(part_peu_fiable(etat["etape3"]) * 100)
    return {"trace": [f"Agent 1 : {part}% des diagnostics en confiance faible -> nouvelle tentative "
                      f"des agents 2 et 3 (#{etat['tentative']})."]}


@chronometre("transmission")
def noeud_transmission(etat: EtatPipeline) -> dict:
    return {"trace": ["Agent 1 : résultat transmis à l'équipe réseau pour validation dans l'interface."]}


# ============================================================ 2. CONSTRUCTION DU GRAPHE
def construire_graphe():
    g = StateGraph(EtatPipeline)
    g.add_node("lire_log", noeud_lire_log)
    g.add_node("arret", noeud_arret)
    g.add_node("agent2", noeud_agent2)
    g.add_node("agent3", noeud_agent3)
    g.add_node("relance_note", noeud_relance_note)
    g.add_node("transmission", noeud_transmission)

    g.add_edge(START, "lire_log")
    g.add_conditional_edges("lire_log", route_apres_lecture, {"anomalie": "agent2", "rien": "arret"})
    g.add_edge("arret", END)
    g.add_edge("agent2", "agent3")
    g.add_conditional_edges("agent3", route_apres_diagnostic, {"relancer": "relance_note", "fin": "transmission"})
    g.add_edge("relance_note", "agent2")             # la boucle : confiance faible -> on retente
    g.add_edge("transmission", END)
    return g.compile()


GRAPHE = construire_graphe()


# ============================================================ 3. FONCTION PRINCIPALE
def fusionner(etat, maj):
    """Applique la mise à jour d'un nœud à l'état : « trace » et « journal » s'ajoutent, le reste remplace."""
    for cle, valeur in maj.items():
        etat[cle] = etat[cle] + valeur if cle in ("trace", "journal") else valeur
    return etat


def executer_pipeline(texte_log, llm=None, max_relances=1, rag="auto", rappel=None):
    """Lance le graphe sur un log et renvoie rapport + étape2 + étape3 + trace + journal + decisions.
    rag : "auto" = recherche documentaire du projet (sma.rag), None = sans RAG, ou ta propre fonction.
    rappel : fonction facultative f(noeud, maj) appelée APRÈS chaque nœud (maj = ce que le nœud a produit),
    pour afficher l'avancement en direct. Le résultat est le même avec ou sans rappel."""
    if rag == "auto":
        from ..rag import chercher_documentation as rag
    etat = {"texte_log": texte_log, "llm": llm, "rag": rag, "max_relances": max_relances, "tentative": 0,
            "rapport": None, "etape2": None, "etape3": None, "trace": [], "journal": []}
    if rappel is None:
        etat = GRAPHE.invoke(etat)
    else:
        for morceau in GRAPHE.stream(etat, stream_mode="updates"):
            for noeud, maj in morceau.items():
                etat = fusionner(etat, maj or {})
                rappel(noeud, maj)
    return {"rapport": etat["rapport"], "etape2": etat["etape2"], "etape3": etat["etape3"],
            "trace": etat["trace"], "journal": etat["journal"], "decisions": []}


# ============================================================ 4. RETOUR DE L'ÉQUIPE RÉSEAU
# Déclenché par un clic dans l'interface, pas par le graphe : on ne relance que le problème visé.
def enregistrer_decision(decisions, probleme_id, decision, commentaire=""):
    """decision : 'accepte', 'modifie' ou 'refuse'. À appeler depuis l'interface."""
    if decision not in DECISIONS:
        raise ValueError(f"décision inconnue : {decision!r} (attendu : {DECISIONS})")
    return decisions + [{"probleme_id": probleme_id, "decision": decision, "commentaire": commentaire}]


def relancer_apres_refus(resultat, probleme_id, commentaire, llm=None):
    """Agent 1 : l'équipe réseau a refusé le diagnostic de `probleme_id`. On relance l'Agent 3
    UNIQUEMENT pour ce problème, avec le commentaire comme indication. Les autres diagnostics
    ne bougent pas, ce qui évite de perdre un travail déjà validé."""
    etape2, etape3, trace = resultat["etape2"], resultat["etape3"], resultat["trace"]
    probleme = next((p for p in etape2["problemes"] if p["id"] == probleme_id), None)
    if probleme is None:
        trace = trace + [f"Agent 1 : refus reçu pour {probleme_id}, mais ce problème est introuvable."]
        return {**resultat, "trace": trace}

    trace = trace + [f"Agent 1 : {probleme_id} refusé par l'équipe réseau (« {commentaire} ») -> "
                     f"relance ciblée de l'agent 3 pour ce seul problème."]
    probleme_avec_retour = {**probleme, "hypotheses": probleme["hypotheses"]
                            + [f"Retour de l'équipe réseau sur une proposition précédente : {commentaire}"]}
    sous_etape2 = {"noeud": etape2["noeud"], "statut_global": etape2["statut_global"], "problemes": [probleme_avec_retour]}
    nouveau = analyser_agent3(sous_etape2, llm)

    diagnostics = [d for d in etape3["diagnostics"] if d["probleme_id"] != probleme_id] + nouveau["diagnostics"]
    etape3 = {**etape3, "diagnostics": sorted(diagnostics, key=lambda d: ("faible", "moyenne", "forte").index(d["confiance"]))}
    trace = trace + [f"Agent 1 : nouveau diagnostic reçu pour {probleme_id} (source : {nouveau['source']})."]
    return {**resultat, "etape3": etape3, "trace": trace}
