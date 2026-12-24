"""Agent 2 — Analyse, regroupement des anomalies et recherche documentaire (RAG).

Entrée  : le rapport de detection.analyser_log().
Sortie  : {"noeud", "statut_global", "problemes": [...], "source", "rag"} — message JSON pour l'agent 3.
          Chaque problème porte "documentation" : les extraits trouvés par le RAG (vide si indisponible).

Le LLM regroupe les anomalies liées en problèmes et sépare faits/hypothèses ; il prépare aussi
des requêtes de recherche pour le RAG. Python vérifie sa réponse, retrouve les preuves lui-même,
ne laisse jamais baisser une gravité et regroupe sans LLM si l'appel échoue.
"""
import json

from ..llm import appeler_llm
from ..messages import en_liste, lire_json

MAX_PREUVES = 15                       # lignes de preuve envoyées au LLM, par anomalie
GRAVITES = ["info", "mineure", "majeure", "critique"]
GRAVITE_DU_STATUT = {"PROBLEM": "majeure", "WARNING": "mineure", "UNPARSED": "mineure", "INFO": "info"}

CONSIGNE = """Tu es un ingénieur d'exploitation d'un réseau télécom Ericsson (passerelles média MGW).
On te donne des anomalies détectées automatiquement dans un log AMOS. Tu dois :
1. Regrouper les anomalies qui ont probablement la même cause en UN problème.
2. Séparer les FAITS (ce qui est écrit dans les anomalies) des HYPOTHÈSES (ce que tu supposes).
3. Proposer des requêtes de recherche courtes pour retrouver la documentation technique.

Règles :
- Utilise uniquement les informations fournies. N'invente aucun nom, valeur ou numéro.
- Chaque anomalie (A1, A2...) doit apparaître dans au moins un problème.
- Une hypothèse doit être formulée comme une hypothèse (« peut venir de... »), jamais comme un fait.
- Réponds UNIQUEMENT par du JSON valide, sans texte autour, de la forme :
{"problemes": [{"titre": "...", "gravite": "info|mineure|majeure|critique", "anomalies": ["A1", "A3"],
 "faits": ["..."], "hypotheses": ["..."], "requetes_documentation": ["..."]}]}"""


# ============================================================ 1. PRÉPARER LES DONNÉES
def preparer_anomalies(rapport):
    """Anomalies = résultats qui ne sont pas OK. Chacune reçoit un identifiant A1, A2..."""
    anomalies = []
    for r in rapport["resultats"]:
        if r["statut"] != "OK":
            anomalies.append({"id": f"A{len(anomalies) + 1}", "commande": r["commande"], "statut": r["statut"],
                              "resume": r["resume"], "preuves": [p[:220] for p in r["preuves"][:MAX_PREUVES]]})
    return anomalies


def construire_message(rapport, anomalies):
    """Message envoyé au LLM : les anomalies, plus ce qui va bien (utile pour raisonner)."""
    contexte_ok = [f"{r['commande']} : {r['resume']}" for r in rapport["resultats"] if r["statut"] == "OK"]
    return ("Nœud : " + str(rapport["noeud"]) + "\n\nANOMALIES :\n" + json.dumps(anomalies, ensure_ascii=False, indent=1)
            + "\n\nCOMMANDES SANS ANOMALIE (contexte) :\n" + "\n".join(contexte_ok))


# ============================================================ 2. VÉRIFIER ET ASSEMBLER
def gravite_max(gravites):
    return max(gravites, key=GRAVITES.index)


def assembler(anomalies, donnees):
    """Transforme la réponse du LLM en problèmes fiables. Lève ValueError si elle est inutilisable."""
    if not isinstance(donnees, dict) or not isinstance(donnees.get("problemes"), list):
        raise ValueError("réponse sans liste 'problemes'")
    index = {a["id"]: a for a in anomalies}
    problemes, couvertes = [], set()

    for p in donnees["problemes"]:
        if not isinstance(p, dict):
            continue
        ids = [i for i in en_liste(p.get("anomalies")) if i in index]      # on ignore les ids inventés
        if not ids:
            continue
        couvertes.update(ids)
        liees = [index[i] for i in ids]
        gravite_llm = p.get("gravite") if p.get("gravite") in GRAVITES else "info"
        gravite_regles = gravite_max([GRAVITE_DU_STATUT[a["statut"]] for a in liees])
        problemes.append({
            "titre": str(p.get("titre") or "Problème sans titre"),
            "gravite": gravite_max([gravite_llm, gravite_regles]),         # le LLM ne peut pas minimiser
            "anomalies": liees,                                            # preuves récupérées par Python
            "faits": en_liste(p.get("faits")),
            "hypotheses": en_liste(p.get("hypotheses")),
            "requetes_documentation": en_liste(p.get("requetes_documentation")),
        })

    for a in anomalies:                                                    # anomalies oubliées par le LLM
        if a["id"] not in couvertes:
            problemes.append(probleme_simple(a, "Non regroupée par le LLM"))
    return numeroter(problemes)


def probleme_simple(anomalie, note=""):
    return {"titre": f"{anomalie['commande']} : {anomalie['resume']}", "gravite": GRAVITE_DU_STATUT[anomalie["statut"]],
            "anomalies": [anomalie], "faits": [anomalie["resume"]] + ([note] if note else []),
            "hypotheses": [], "requetes_documentation": []}


def regrouper_sans_llm(anomalies):
    """Plan B : un problème par anomalie, sans interprétation."""
    return numeroter([probleme_simple(a) for a in anomalies])


def numeroter(problemes):
    """Trie du plus grave au moins grave et donne les identifiants P1, P2..."""
    problemes = sorted(problemes, key=lambda p: -GRAVITES.index(p["gravite"]))
    for n, p in enumerate(problemes, start=1):
        p["id"] = f"P{n}"
    return problemes


# ============================================================ 3. DOCUMENTATION (RAG)
def documenter(problemes, rag):
    """Ajoute à chaque problème les extraits de documentation trouvés (clé "documentation").
    rag : fonction f(requetes) -> liste d'extraits, ou None. Retourne un état lisible.
    Au premier échec on s'arrête : le diagnostic se fera simplement sans documentation."""
    for p in problemes:
        p["documentation"] = []
    if rag is None:
        return "désactivé"
    for p in problemes:
        try:
            p["documentation"] = rag(p["requetes_documentation"] or [p["titre"]])
        except Exception as e:
            return f"indisponible ({e})"
    return f"{sum(len(p['documentation']) for p in problemes)} extrait(s) trouvé(s)"


# ============================================================ 4. FONCTION PRINCIPALE
def analyser_agent2(rapport, llm=None, rag=None):
    """rapport : le résultat de analyser_log(). llm : fonction f(consigne, message) -> texte
    (défaut : sma.llm.appeler_llm, Gemini puis Groq). rag : fonction f(requetes) -> extraits
    (par ex. sma.rag.chercher_documentation) ; None = pas de recherche documentaire."""
    base = {"noeud": rapport["noeud"], "statut_global": rapport["statut_global"]}
    anomalies = preparer_anomalies(rapport)
    if not anomalies:                      # rien à analyser : pas d'appel au LLM
        return {**base, "problemes": [], "source": "aucune anomalie", "rag": "sans objet"}
    try:
        reponse = (llm or appeler_llm)(CONSIGNE, construire_message(rapport, anomalies))
        problemes, source = assembler(anomalies, lire_json(reponse)), "LLM"
    except Exception as e:                 # réseau, clé absente, JSON invalide...
        problemes, source = regrouper_sans_llm(anomalies), f"règles seulement (LLM échoué : {type(e).__name__}: {e})"
    return {**base, "problemes": problemes, "source": source, "rag": documenter(problemes, rag)}
