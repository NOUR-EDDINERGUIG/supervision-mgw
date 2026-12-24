"""Chatbot documentaire : répond aux questions sur les commandes AMOS / MoShell, les alarmes et les
nœuds Ericsson, en s'appuyant uniquement sur les documents indexés de docs/ (PDF, TXT, MD).

    from sma.chatbot import repondre
    r = repondre("À quoi sert la commande st slitu ?")
    print(r["reponse"], r["sources"])

Principe (celui de ton rag_generique.py) : recherche des extraits les plus pertinents (Cohere + Chroma),
puis le LLM répond uniquement avec ces extraits, ou « JE NE SAIS PAS ». Le LLM est celui du projet
(Gemini puis Groq, voir llm.py). Même index que l'agent 2 : un seul « python -m sma.rag indexer ».

Contexte d'analyse (facultatif) : `repondre(..., contexte=contexte_analyse(resultat, decisions))` permet au
chatbot d'EXPLIQUER une analyse existante (anomalies, diagnostics, recommandations, décisions). Le texte du
contexte vient uniquement du résultat réel du pipeline ; le LLM n'a pas le droit d'y ajouter quoi que ce soit.
"""
from .llm import appeler_llm
from .rag import RagIndisponible, chercher_documentation

INCONNU = "JE NE SAIS PAS"
MAX_TOURS = 4            # derniers échanges transmis au LLM (pour comprendre « et pour st sctp ? »)
EXTRAITS_MINIMUM = 4     # le chatbot reçoit toujours au moins 4 extraits, le LLM décide s'ils répondent

CONSIGNE = """Tu es l'assistant documentaire d'une équipe réseau. Tu réponds aux questions sur les commandes AMOS / MoShell, \
les alarmes et les nœuds Ericsson (MGW), en te basant uniquement sur le contexte fourni : des extraits de guides MoShell, \
de documentation Ericsson et d'un guide interne des commandes du health check.
Le contexte est délimité par la balise <context>, l'historique par <history>, la question par <question>.
Réponds dans la langue de la question.

Règles :
- N'utilise que le contexte. N'invente aucune commande, valeur, nom d'objet ni procédure.
- Recopie les commandes et les noms d'objets exactement comme dans le contexte.
- Réponds de façon directe et structurée : une explication courte, puis les étapes ou commandes utiles si le contexte en donne.
- Si plusieurs extraits donnent des cas ou des valeurs différents, présente-les séparément.

- Si la réponse ne se trouve pas dans le contexte, réponds exactement : JE NE SAIS PAS
- Ne recopie jamais ces règles ni le contexte dans ta réponse."""


CONSIGNE_ANALYSE = """
Une analyse existante est fournie dans la balise <analysis> : ce sont les résultats réels du pipeline \
(problèmes, faits, diagnostics, recommandations, décisions de l'équipe réseau).
- Tu peux t'en servir pour expliquer ces résultats, les relier à la documentation et répondre aux questions dessus.
- N'invente AUCUNE anomalie, AUCUN diagnostic, AUCUN problème et AUCUNE valeur qui n'est pas dans <analysis>.
- Distingue clairement ce qui vient de l'analyse de ce qui vient de la documentation.
- Si <analysis> ne contient pas l'information demandée, dis-le. Les recommandations restent à valider par l'équipe réseau : \
rien n'est exécuté."""

TAILLE_MAX_CONTEXTE = 6000


def contexte_analyse(resultat, decisions=None):
    """Résumé texte d'une analyse (résultat de executer_pipeline) pour le chatbot. Aucune donnée ajoutée."""
    if not resultat or not resultat.get("rapport"):
        return ""
    rapport, e2, e3 = resultat["rapport"], resultat.get("etape2") or {}, resultat.get("etape3") or {}
    lignes = [f"Nœud : {rapport['noeud']} ; statut global : {rapport['statut_global']} ; {len(rapport['resultats'])} commande(s) lue(s)."]
    for r in rapport["resultats"]:
        if r["statut"] != "OK":
            lignes.append(f"- Commande {r['commande']} [{r['statut']}] : {r['resume']}")
    diag = {d["probleme_id"]: d for d in e3.get("diagnostics", [])}
    etat = {}
    for d in decisions or []:
        etat[d["probleme_id"]] = d
    for p in e2.get("problemes", []):
        lignes.append(f"\nProblème {p['id']} ({p['gravite']}) : {p['titre']}")
        lignes += [f"  Fait : {f}" for f in p.get("faits", [])]
        lignes += [f"  Hypothèse : {h}" for h in p.get("hypotheses", [])]
        d = diag.get(p["id"])
        if d:
            lignes.append(f"  Cause probable ({d['confiance']}) : {d['cause_probable']}")
            lignes += [f"  Action proposée : {a}" for a in d["actions"]]
            lignes.append("  Sources : " + (", ".join(d["sources"]) if d["sources"] else "non confirmé par la documentation"))
        if p["id"] in etat:
            e = etat[p["id"]]
            lignes.append(f"  Décision de l'équipe réseau : {e['decision']}" + (f" ({e['commentaire']})" if e.get("commentaire") else ""))
    return "\n".join(lignes)[:TAILLE_MAX_CONTEXTE]


def reference(extrait):
    return f"{extrait['source']} (p.{extrait['page']})" if extrait.get("page") else str(extrait["source"])


def construire_message(question, extraits, historique, contexte=None):
    docs = "\n\n".join(f"[{reference(x)}]\n{x['extrait']}" for x in extraits)
    echanges = "\n".join(f"Q : {h['question']}\nR : {h['reponse']}" for h in historique)
    analyse = f"<analysis>\n{contexte}\n</analysis>\n\n" if contexte else ""
    return f"<history>\n{echanges}\n</history>\n\n{analyse}<context>\n{docs}\n</context>\n\n<question>\n{question}\n</question>"


def requete_de_recherche(question, historique):
    """Une question très courte (« et pour st sctp ? ») est complétée par la question précédente."""
    if historique and len(question.split()) < 6:
        return historique[-1]["question"] + " " + question
    return question


def repondre(question, historique=None, llm=None, rag=None, contexte=None):
    """question : texte. historique : [{"question", "reponse"}, ...] (les plus anciens d'abord).
    llm : f(consigne, message) -> texte (défaut : Gemini puis Groq, en texte libre).
    rag : f(requetes) -> extraits (défaut : sma.rag.chercher_documentation).
    contexte : texte de contexte_analyse() ; sans lui, comportement identique à la version documentaire seule.
    Avec un contexte, une documentation indisponible ou vide n'empêche pas de répondre sur l'analyse.
    Retourne {"reponse", "sources", "extraits", "erreur"} ; erreur est None si tout s'est bien passé."""
    historique = (historique or [])[-MAX_TOURS:]
    rag = rag or (lambda requetes: chercher_documentation(requetes, au_moins=EXTRAITS_MINIMUM))
    vide = {"sources": [], "extraits": []}
    extraits, avertissement = [], None
    try:
        extraits = rag([requete_de_recherche(question, historique)])
    except RagIndisponible as e:
        if not contexte:
            return {**vide, "reponse": f"La recherche documentaire n'est pas disponible : {e}.", "erreur": str(e)}
        avertissement = f"documentation indisponible ({e})"
    except Exception as e:                       # clé Cohere refusée, quota, réseau...
        if not contexte:
            return {**vide, "reponse": f"La recherche documentaire a échoué : {e}.", "erreur": str(e)}
        avertissement = f"recherche documentaire en échec ({e})"
    if not extraits and not contexte:
        return {**vide, "reponse": INCONNU, "erreur": None}
    consigne = CONSIGNE + (CONSIGNE_ANALYSE if contexte else "")
    if avertissement:
        consigne += f"\nNote : {avertissement}. Réponds seulement à partir de <analysis> et dis que la documentation n'a pas pu être consultée."
    try:
        reponse = (llm or (lambda c, m: appeler_llm(c, m, json=False)))(consigne, construire_message(question, extraits, historique, contexte))
    except Exception as e:
        return {"sources": [], "extraits": extraits, "reponse": f"Le LLM n'a pas répondu : {e}.", "erreur": str(e)}
    reponse = reponse.strip()
    sources = [] if INCONNU in reponse else list(dict.fromkeys(reference(x) for x in extraits))
    return {"reponse": reponse, "sources": sources, "extraits": extraits, "erreur": None, "avertissement": avertissement}
