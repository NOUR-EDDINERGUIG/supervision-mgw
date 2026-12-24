"""Agent 3 — Diagnostic et recommandations, appuyés sur la documentation trouvée par l'agent 2.

Entrée  : la sortie de l'agent 2 (problèmes regroupés).
Sortie  : {"noeud", "statut_global", "diagnostics": [...], "source"} — à valider par l'équipe réseau.

Le LLM propose, il ne décide rien seul : identifiants vérifiés, confiance limitée à trois niveaux
(illisible -> « faible »), sources citées vérifiées par Python (une source inventée est écartée),
confiance « forte » refusée sans source documentaire, recommandation marquée « non confirmée par la
documentation » quand aucune source ne la soutient, et diagnostic minimal si le LLM échoue.
"""
import json

from ..llm import appeler_llm
from ..messages import en_liste, lire_json

CONFIANCES = ["faible", "moyenne", "forte"]
MAX_EXTRAITS = 4          # extraits de documentation envoyés au LLM, par problème
MAX_CARACTERES = 1200     # longueur maximale de chaque extrait

CONSIGNE = """Tu es un ingénieur d'exploitation d'un réseau télécom Ericsson (passerelles média MGW).
On te donne des PROBLÈMES déjà regroupés, chacun avec des faits observés et des hypothèses.
Pour chaque problème, propose :
1. Une cause probable (une phrase), construite SEULEMENT à partir des faits et hypothèses donnés.
2. Un niveau de confiance : "faible", "moyenne" ou "forte".
3. Une liste d'actions concrètes à faire valider par l'équipe réseau avant toute exécution
   (vérifications, commandes à relancer, équipes à contacter). N'inclus aucune action destructive
   (reset, restart, suppression) sans dire explicitement qu'elle doit être validée avant exécution.
4. Si des extraits de DOCUMENTATION sont fournis pour un problème, appuie-toi dessus et recopie dans
   "sources" la référence exacte (champ "reference") de chaque extrait réellement utilisé.

Règles :
- N'invente aucun fait, aucune valeur, aucun nom qui n'est pas déjà dans le problème fourni.
- Si l'information est insuffisante pour une cause fiable, dis-le et mets confiance "faible".
- Sans extrait de documentation pour un problème, "sources" est une liste vide et la confiance n'est jamais "forte".
- N'utilise que les extraits fournis ; n'invente aucune référence.
- Réponds UNIQUEMENT par du JSON valide, sans texte autour, de la forme :
{"diagnostics": [{"probleme_id": "P1", "cause_probable": "...", "confiance": "faible|moyenne|forte",
 "actions": ["...", "..."], "sources": ["..."]}]}"""


# ============================================================ 1. PRÉPARER LES DONNÉES
def reference(extrait):
    """Référence d'un extrait de documentation : « fichier.pdf p.12 »."""
    return f"{extrait['source']} p.{extrait['page']}" if extrait.get("page") else str(extrait["source"])


def resume_probleme(p):
    """Ce qu'on envoie au LLM pour un problème : pas les lignes brutes du log, juste les faits,
    les hypothèses et les extraits de documentation."""
    docs = [{"reference": reference(x), "extrait": x["extrait"][:MAX_CARACTERES]}
            for x in p.get("documentation", [])[:MAX_EXTRAITS]]
    return {"id": p["id"], "titre": p["titre"], "gravite": p["gravite"],
            "commandes_concernees": [a["commande"] for a in p["anomalies"]],
            "faits": p["faits"], "hypotheses": p["hypotheses"], "documentation": docs}


def construire_message(etape2):
    resumes = [resume_probleme(p) for p in etape2["problemes"]]
    return f"Nœud : {etape2['noeud']}\n\nPROBLÈMES :\n" + json.dumps(resumes, ensure_ascii=False, indent=1)


# ============================================================ 2. VÉRIFIER ET ASSEMBLER
def diagnostic_minimal(p, raison):
    """Plan B pour un problème : pas de cause inventée, juste une invitation à investiguer."""
    return {"probleme_id": p["id"], "titre": p["titre"], "cause_probable": raison, "confiance": "faible",
            "actions": ["Examiner les preuves du problème dans l'interface.",
                        "Consulter la documentation Ericsson ou une personne référente avant toute action.",
                        "Comparer avec un log antérieur du même nœud si disponible."],
            "sources": [], "non_confirme_par_doc": True}


def assembler(problemes, donnees):
    """Transforme la réponse du LLM en diagnostics fiables. Lève ValueError si inutilisable."""
    if not isinstance(donnees, dict) or not isinstance(donnees.get("diagnostics"), list):
        raise ValueError("réponse sans liste 'diagnostics'")
    index = {p["id"]: p for p in problemes}
    diagnostics, traites = [], set()

    for d in donnees["diagnostics"]:
        if not isinstance(d, dict):
            continue
        pid = d.get("probleme_id")
        if pid not in index:                      # identifiant inventé ou absent : ignoré
            continue
        traites.add(pid)
        confiance = d.get("confiance") if d.get("confiance") in CONFIANCES else "faible"
        actions = en_liste(d.get("actions")) or ["Aucune action proposée : à examiner manuellement."]
        fournies = {reference(x).lower(): reference(x) for x in index[pid].get("documentation", [])[:MAX_EXTRAITS]}
        sources = list(dict.fromkeys(fournies[s.strip().lower()] for s in en_liste(d.get("sources"))
                                     if s.strip().lower() in fournies))      # sources inventées : écartées
        if not sources and confiance == "forte":
            confiance = "moyenne"                  # pas de preuve documentaire : jamais « forte »
        diagnostics.append({
            "probleme_id": pid, "titre": index[pid]["titre"],
            "cause_probable": str(d.get("cause_probable") or "Cause non déterminée."),
            "confiance": confiance, "actions": actions,
            "sources": sources, "non_confirme_par_doc": not sources,
        })

    for p in problemes:                            # problèmes oubliés par le LLM
        if p["id"] not in traites:
            diagnostics.append(diagnostic_minimal(p, "Non traité par le LLM : à examiner manuellement."))
    return trier(diagnostics)


def diagnostics_sans_llm(problemes, raison):
    return trier([diagnostic_minimal(p, raison) for p in problemes])


def trier(diagnostics):
    """Les diagnostics les plus sûrs en dernier, les moins sûrs en premier (à vérifier en priorité)."""
    return sorted(diagnostics, key=lambda d: CONFIANCES.index(d["confiance"]))


# ============================================================ 3. FONCTION PRINCIPALE
def analyser_agent3(etape2, llm=None):
    """etape2 : le résultat de analyser_agent2(). llm : fonction f(consigne, message) -> texte."""
    base = {"noeud": etape2["noeud"], "statut_global": etape2["statut_global"]}
    problemes = etape2["problemes"]
    if not problemes:                              # rien à diagnostiquer : pas d'appel au LLM
        return {**base, "diagnostics": [], "source": "aucun problème"}
    try:
        reponse = (llm or appeler_llm)(CONSIGNE, construire_message(etape2))
        return {**base, "diagnostics": assembler(problemes, lire_json(reponse)), "source": "LLM"}
    except Exception as e:
        raison = f"Diagnostic automatique indisponible (LLM échoué : {type(e).__name__}: {e})."
        return {**base, "diagnostics": diagnostics_sans_llm(problemes, raison), "source": f"aucun (LLM échoué : {e})"}
