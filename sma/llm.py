"""Appels LLM : Gemini puis Groq en secours, clés lues dans le .env (voir config.py).

Une seule forme de fonction partout dans le projet :  f(consigne, message) -> texte.
Pour brancher un autre LLM (modèle local...), écris une fonction de cette forme et ajoute-la
à FOURNISSEURS, ou passe-la directement aux agents (paramètre `llm`).
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from . import config  # noqa: F401  (charge le .env)
from .messages import lire_json

TIMEOUT = 120
CODES_TEMPORAIRES = {429, 500, 502, 503, 504}   # surcharge : on réessaie
PAUSES_REESSAI = [2, 5, 10]                      # secondes d'attente avant chaque nouvel essai


def _cle(nom):
    cle = os.getenv(nom, "").strip()
    if not cle:
        raise RuntimeError(f"{nom} absente (ajoute-la dans le fichier .env)")
    return cle


def _post(url, corps, entetes):
    """POST JSON. Réessaie quelques fois si le service est surchargé (429, 500, 502, 503, 504)."""
    entetes = {"Content-Type": "application/json", "User-Agent": "sma-projet/1.0", **entetes}
    donnees = json.dumps(corps).encode()
    for essai, pause in enumerate(PAUSES_REESSAI + [None]):
        requete = urllib.request.Request(url, donnees, entetes)
        try:
            with urllib.request.urlopen(requete, timeout=TIMEOUT) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            corps_erreur = e.read().decode("utf-8", "ignore")
            try:                               # message court plutôt que tout le JSON d'erreur
                corps_erreur = json.loads(corps_erreur)["error"]["message"]
            except Exception:
                pass
            if e.code in CODES_TEMPORAIRES and pause is not None:
                time.sleep(pause)
                continue
            raise RuntimeError(f"HTTP {e.code} : {' '.join(str(corps_erreur).split())[:150]}") from None


# ============================================================ FOURNISSEURS
def appeler_gemini(consigne, message, json=True):
    modele = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent"
    corps = {"systemInstruction": {"parts": [{"text": consigne}]},
             "contents": [{"role": "user", "parts": [{"text": message}]}],
             "generationConfig": {"maxOutputTokens": 16384}}     # Gemini 3.x : pas de temperature
    if json:
        corps["generationConfig"]["responseMimeType"] = "application/json"
    donnees = _post(url, corps, {"x-goog-api-key": _cle("GEMINI_API_KEY")})
    return "".join(p.get("text", "") for p in donnees["candidates"][0]["content"]["parts"])


def appeler_groq(consigne, message, json=True):
    modele = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    corps = {"model": modele, "temperature": 0, "max_tokens": 8000,
             "messages": [{"role": "system", "content": consigne}, {"role": "user", "content": message}]}
    donnees = _post("https://api.groq.com/openai/v1/chat/completions", corps,
                    {"Authorization": f"Bearer {_cle('GROQ_API_KEY')}"})
    return donnees["choices"][0]["message"]["content"]


FOURNISSEURS = {"gemini": appeler_gemini, "groq": appeler_groq}


def appeler_llm(consigne, message, json=True):
    """Essaie les fournisseurs dans l'ordre de LLM_ORDRE ; lève RuntimeError si tous échouent
    (les agents savent alors continuer sans LLM). json=False : réponse en texte libre (chatbot)."""
    ordre = [n.strip() for n in os.getenv("LLM_ORDRE", "gemini,groq").split(",") if n.strip() in FOURNISSEURS]
    erreurs = []
    for nom in ordre:
        try:
            return FOURNISSEURS[nom](consigne, message, json=json)
        except Exception as e:
            erreurs.append(f"{nom} : {e}")
    raise RuntimeError("aucun LLM disponible — " + " | ".join(erreurs or ["LLM_ORDRE vide ou inconnu"]))


# ============================================================ REPLI DE LECTURE (detection.py)
LIGNES_PAR_APPEL = 120          # les grands tableaux sont envoyés par morceaux
CHAMPS = {
    "alarmes": 'liste de {"sev": "C|M|m|w (Critical/Major/minor/warning)", "probleme": "...", "mo": "objet géré"}',
    "etats": 'liste de {"etat": "ENABLED|DISABLED|LOCKED...", "adm": "état administratif ou null", "mo": "..."}',
    "compteurs": 'liste de {"mo": "...", "compteur": "nom", "valeur": entier}',
    "cartes": 'liste de {"fault": "ON|OFF", "oper": "ON|OFF", "maint": "ON|OFF"}',
    "pools": 'liste de {"lock": nombre, "dis": nombre}  (colonnes %Lock et %Dis)',
    "systemcheck": 'objet {"status": "...", "NrOfHC": n, "NrOfCC": n, "NrOfFailedHC": n, "NrOfFailedCC": n, '
                   '"NrOfFailedFullSC": n, "TotalNrOfSC": n}',
    "healthcheck": 'objet {"code": entier, "label": "texte entre parenthèses"}',
    "kpi": 'objet {"nom": "nom du KPI", "valeur": nombre, "seuil": seuil minimal sain ou null}',
}
UN_OBJET = {"systemcheck", "healthcheck", "kpi"}
CONSIGNE_LECTURE = ("Tu extrais des données de sorties de commandes Ericsson AMOS. Réponds UNIQUEMENT par du JSON valide. "
                    "Copie les valeurs telles quelles, n'invente rien, n'oublie aucune ligne de données.")
BRUIT = re.compile(r"^\s*\.+\s*$|^\s*(put|get|gzip)\s|^\s*[=-]{5,}\s*$")


def extraire_llm(famille, sortie, llm=None):
    """Lit la sortie d'une commande avec le LLM. Retourne une liste de lignes (dict) ou un dict.
    Les règles de detection.py vérifient ensuite cette lecture avant de l'utiliser."""
    if famille not in CHAMPS:
        raise ValueError("pas de repli LLM pour cette commande")
    appeler = llm or appeler_llm
    lignes = [l for l in sortie.splitlines() if l.strip() and not BRUIT.match(l)]
    objet = famille in UN_OBJET
    morceaux = [lignes] if objet else [lignes[i:i + LIGNES_PAR_APPEL] for i in range(0, len(lignes), LIGNES_PAR_APPEL)]
    resultat = {} if objet else []
    for m in morceaux:
        reponse = appeler(CONSIGNE_LECTURE, f"Format attendu : {CHAMPS[famille]}\n\nTEXTE :\n" + "\n".join(m))
        donnees = lire_json(reponse, "{" if objet else "[")
        if objet:
            resultat = donnees
        else:
            resultat += donnees
    return resultat
