"""Mise en forme du résultat du pipeline pour l'interface (sans Streamlit, donc testable seule).

Tout vient du résultat réel de executer_pipeline : rapport, etape2, etape3, trace et journal.
Rien n'est inventé : sans journal (analyse enregistrée avant la phase 1), les heures et durées
valent None et l'interface écrit « non disponible ».
"""
from datetime import datetime

AGENTS = [
    {"cle": "superviseur", "numero": "1", "nom": "Agent superviseur",
     "role": "Orchestre le workflow, lit le log et décide de la prochaine étape",
     "noeuds": ("lire_log", "arret", "relance_note", "transmission")},
    {"cle": "agent2", "numero": "2", "nom": "Agent d'analyse et RAG",
     "role": "Regroupe les anomalies et cherche dans la documentation technique", "noeuds": ("agent2",)},
    {"cle": "agent3", "numero": "3", "nom": "Agent de diagnostic",
     "role": "Propose des causes probables et des actions à valider", "noeuds": ("agent3",)},
]
STATUTS = {"attente": "En attente", "en_cours": "En cours", "termine": "Terminé", "erreur": "Erreur"}
TON_STATUT = {"attente": "neutre", "en_cours": "info", "termine": "ok", "erreur": "danger"}
NOMS_NOEUDS = {"lire_log": "Lecture du log", "arret": "Arrêt (aucune anomalie)", "agent2": "Agent 2",
               "agent3": "Agent 3", "relance_note": "Décision de relance", "transmission": "Transmission à l'équipe réseau"}
SUIVANT = {"lire_log": "agent2", "agent2": "agent3", "agent3": "transmission", "relance_note": "agent2"}


def _t(iso):
    return datetime.fromisoformat(iso) if iso else None


def heure(iso):
    """'2026-11-22T10:00:05.123' -> '10:00:05' ; None -> None."""
    t = _t(iso)
    return t.strftime("%H:%M:%S") if t else None


def duree_texte(secondes):
    if secondes is None:
        return "non disponible"
    return f"{secondes * 1000:.0f} ms" if secondes < 1 else f"{secondes:.1f} s"


def _entrees(journal, noeuds):
    return [e for e in (journal or []) if e.get("noeud") in noeuds]


def _chrono(journal, noeuds):
    """(début, fin, durée cumulée, nombre de passages) pour les nœuds donnés ; None si pas de journal."""
    e = _entrees(journal, noeuds)
    if not e:
        return None, None, None, 0
    return e[0]["debut"], e[-1]["fin"], round(sum(x["duree_s"] for x in e), 3), len(e)


def etat_agent3_erreur(etape3):
    return bool(etape3) and str(etape3.get("source", "")).startswith("aucun (LLM échoué")


def statuts_agents(resultat, noeud_en_cours=None):
    """Les 3 agents avec statut, heures, durée, résumé et messages JSON réellement échangés.
    noeud_en_cours : nœud en train de tourner (affichage en direct), sinon None."""
    rapport, e2, e3 = resultat.get("rapport"), resultat.get("etape2"), resultat.get("etape3")
    journal = resultat.get("journal")
    sortie = []
    for a in AGENTS:
        debut, fin, duree, passages = _chrono(journal, a["noeuds"])
        a = dict(a)
        if a["cle"] == "superviseur":
            fait = rapport is not None
            statut = "termine" if fait else ("en_cours" if noeud_en_cours in a["noeuds"] else "attente")
            if fait:
                nb = sum(r["statut"] != "OK" for r in rapport["resultats"])
                resume = (f"Log du nœud {rapport['noeud']} lu : {len(rapport['resultats'])} commande(s), {nb} en anomalie, "
                          f"statut global {rapport['statut_global']}. "
                          + ("Aucune anomalie : agents 2 et 3 non appelés." if rapport["statut_global"] == "OK"
                             else "Workflow poursuivi vers les agents 2 et 3."))
            else:
                resume = "En attente du log."
            entrant = {"texte_log": "contenu du fichier importé (non enregistré)"}
            sortant = rapport
            mode = None
        elif a["cle"] == "agent2":
            fait = e2 is not None
            statut = "termine" if fait else ("en_cours" if noeud_en_cours == "agent2" else "attente")
            if fait:
                resume = (f"{len(e2['problemes'])} problème(s) regroupé(s) ; documentation : {e2['rag'].split(' (')[0]}.")
            else:
                resume = "Non appelé : aucune anomalie." if rapport and rapport["statut_global"] == "OK" else "En attente."
            entrant, sortant = rapport, e2
            mode = "LLM" if fait and str(e2["source"]).startswith("LLM") else ("Règles seules" if fait else None)
        else:
            fait = e3 is not None
            erreur = etat_agent3_erreur(e3)
            statut = "erreur" if erreur else ("termine" if fait else ("en_cours" if noeud_en_cours == "agent3" else "attente"))
            if fait:
                n_faible = sum(d["confiance"] == "faible" for d in e3["diagnostics"])
                resume = f"{len(e3['diagnostics'])} diagnostic(s), dont {n_faible} en confiance faible."
                if erreur:
                    resume += " Le LLM n'a pas répondu : diagnostics minimaux, à examiner manuellement."
            else:
                resume = "Non appelé : aucune anomalie." if rapport and rapport["statut_global"] == "OK" else "En attente."
            entrant, sortant = e2, e3
            mode = "LLM" if fait and str(e3["source"]) == "LLM" else ("Règles seules" if fait else None)
        a.update({"statut": statut, "libelle_statut": STATUTS[statut], "ton": TON_STATUT[statut], "debut": debut, "fin": fin,
                  "heure_debut": heure(debut), "heure_fin": heure(fin), "duree_s": duree, "passages": passages,
                  "resume": resume, "mode": mode, "message_entrant": entrant, "message_sortant": sortant})
        sortie.append(a)
    return sortie


def transitions(resultat):
    """Décisions du superviseur : [(de, vers, raison)] déduites du journal (ordre réel d'exécution).
    Sans journal : liste vide."""
    noeuds = [e["noeud"] for e in resultat.get("journal") or []]
    rapport, e3 = resultat.get("rapport"), resultat.get("etape3")
    sortie = []
    for i, n in enumerate(noeuds[:-1]):
        suivant = noeuds[i + 1]
        if n == "lire_log":
            nb = sum(r["statut"] != "OK" for r in rapport["resultats"]) if rapport else 0
            raison = (f"{nb} anomalie(s) détectée(s) : appel de l'agent 2" if suivant == "agent2"
                      else "Aucune anomalie : arrêt du workflow")
        elif n == "agent2":
            raison = "Regroupement et documentation prêts : appel de l'agent 3"
        elif n == "agent3":
            raison = ("Diagnostics en confiance faible : relance demandée" if suivant == "relance_note"
                      else "Diagnostics jugés suffisants : transmission à l'équipe réseau")
        elif n == "relance_note":
            raison = "Nouvelle tentative de l'agent 2"
        else:
            raison = ""
        sortie.append((NOMS_NOEUDS.get(n, n), NOMS_NOEUDS.get(suivant, suivant), raison))
    return sortie


def chronologie(resultat, analyse=None, decisions=None):
    """Événements d'une analyse, dans l'ordre : [{heure, titre, detail}] — les nœuds du pipeline, l'enregistrement
    de l'analyse, puis les décisions de l'équipe réseau. Les entrées du journal sont associées, dans l'ordre,
    aux lignes de la trace (un nœud = une ligne). « heure » vaut None quand elle n'a pas été enregistrée."""
    journal, trace = resultat.get("journal") or [], resultat.get("trace") or []
    ev = []
    for i, ligne in enumerate(trace):
        e = journal[i] if i < len(journal) else None
        ev.append({"heure": e["debut"] if e else None,
                   "titre": NOMS_NOEUDS.get(e["noeud"], e["noeud"]) if e else "Étape du pipeline",
                   "detail": ligne + (f" ({duree_texte(e['duree_s'])})" if e else "")})
    if analyse:
        ev.append({"heure": analyse["date"], "titre": "Analyse enregistrée",
                   "detail": f"Nœud {analyse['noeud']}" + (f", fichier {analyse['fichier']}" if analyse.get("fichier") else "")})
    for d in sorted(decisions or [], key=lambda x: x["date"]):
        ev.append({"heure": d["date"], "titre": f"Décision de l'équipe réseau : {d['decision']}",
                   "detail": d.get("commentaire") or ""})
    return ev
