"""Détection d'anomalies par règles sur un log AMOS/MoShell (santé d'un MGW Ericsson).

Étapes : 1) nettoyer/anonymiser  2) découper par commande  3) lire les données
         4) vérifier la lecture  5) appliquer les règles

Point d'entrée : analyser_log(texte, llm=None) -> {"noeud", "statut_global", "resultats": [...]}
`llm` (optionnel) est un repli qui lit une sortie dont le format a changé : sma.llm.extraire_llm.
Ce sont toujours les règles Python qui décident.
"""
import re
from collections import Counter


# ======================================================== 1. NETTOYAGE
def nettoyer(texte):
    """Retire les caractères parasites et anonymise (utilisateur, IP, e-mail, mot de passe)."""
    texte = texte.replace("\r", "")
    texte = re.sub(r"\x1b\[[0-9;?]*[ -/]*[@-~]", "", texte)  # séquences de couleur du terminal
    utilisateurs = re.findall(r"\b(\w+)@\d{1,3}(?:\.\d{1,3}){3}", texte) + re.findall(r"/moshell_logfiles/(\w+)/", texte)
    for u in set(utilisateurs):
        texte = re.sub(rf"\b{re.escape(u)}\b", "USER", texte)
    texte = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b", "EMAIL", texte)
    ips = {}
    texte = re.sub(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])",
                   lambda m: ips.setdefault(m[0], f"IP_{len(ips) + 1}"), texte)
    return re.sub(r"(?i)(password|passwd|mot de passe)([ \t]*[:=][ \t]*)\S+", r"\1\2***", texte)


# ======================================================== 2. DÉCOUPAGE
PROMPT = re.compile(r"^([A-Za-z][\w-]*)> (\S.*?)\s*$")     # ex. "MGW01> altk"


def decouper(texte):
    """Retourne (nom du nœud, {commande: sortie}). Si une commande est relancée, la dernière gagne."""
    noeud, sections, commande = None, {}, None
    for ligne in texte.split("\n"):
        m = PROMPT.match(ligne)
        if m:
            noeud, commande = m[1], m[2]
            sections[commande] = []
        elif commande:
            sections[commande].append(ligne)
    return noeud, {c: "\n".join(l) for c, l in sections.items()}


# ======================================================== 3. LECTURE
# Chaque fonction transforme le texte d'une commande en données :
# une liste de lignes (dict) ou un dict. Elle lève ValueError si le texte est incompréhensible.
ALARME = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) ([A-Za-z]) (.+?)\s+(\w+=\S.*)$")
ETAT = re.compile(r"^\s*\d+\s+(.*?\(\w+\))\s+(\w+=\S.*)$")
COMPTEUR = re.compile(r"^(\w+=\S+)\s+(\w+)\s+(-?\d+)\s*$")


def lire_alarmes(t):
    lignes = []
    for l in t.splitlines():
        if m := ALARME.match(l):
            lignes.append({"sev": m[2], "probleme": m[3].strip(), "mo": m[4], "ligne": l.strip()})
    return lignes


def lire_lgea(t):
    if "Timestamp" not in t:
        if "Wrong Password" in t:
            return [{"type": "mdp"}]
        raise ValueError("en-tête 'Timestamp' absent")
    lignes = []
    for l in t.splitlines():
        if ALARME.match(l):
            lignes.append({"type": "alarme", "ligne": l.strip()})
        elif re.match(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+EV\b", l):
            lignes.append({"type": "evenement", "ligne": l.strip()})
    return lignes


def lire_compteurs(t):
    if "DiffValue" not in t:
        raise ValueError("en-tête 'DiffValue' absent")
    return [{"mo": m[1], "compteur": m[2], "valeur": m[3]} for l in t.splitlines() if (m := COMPTEUR.match(l.strip()))]


def lire_etats(t):
    lignes = []
    for l in t.splitlines():
        if m := ETAT.match(l):
            etats = [e.upper() for e in re.findall(r"\((\w+)\)", m[1])]
            lignes.append({"etat": etats[-1], "adm": etats[0] if len(etats) > 1 else None,
                           "mo": m[2], "ligne": l.strip()})
    return lignes


def lire_tableau(t, colonnes):
    """Lit un tableau en repérant les colonnes PAR LEUR NOM dans l'en-tête
    (si l'ordre des colonnes change, ça marche toujours).
    colonnes = {clé: nom de la colonne}."""
    lignes = t.splitlines()
    for i, l in enumerate(lignes):
        noms = [m.lower() for m in l.split()]
        if all(c.lower() in noms for c in colonnes.values()):
            debut = i + 1
            break
    else:
        raise ValueError("colonnes introuvables : " + ", ".join(colonnes.values()))
    pos = {cle: noms.index(c.lower()) for cle, c in colonnes.items()}
    resultat = []
    for l in lignes[debut:]:
        s = l.strip()
        if not s or s.startswith(("Total", "Run ", "Note", ">>>")):
            if resultat:
                break                      # fin du tableau
            continue
        if s[0] in "=-":
            if s[0] == "=" and resultat:
                break                      # début d'un autre bloc
            continue
        mots = s.split()
        if len(mots) > max(pos.values()):
            resultat.append({cle: mots[i] for cle, i in pos.items()} | {"ligne": s})
    return resultat


def lire_cartes(t):
    return lire_tableau(t, {"fault": "FAULT", "oper": "OPER", "maint": "MAINT"})


def lire_pools(t):
    return lire_tableau(t, {"lock": "%Lock", "dis": "%Dis"})


def lire_systemcheck(t):
    d = {k: int(v) for k, v in re.findall(r"^\s*(NrOf\w+|TotalNrOfSC)\s+(\d+)", t, re.M)}
    if m := re.search(r"^\s*status\s+(\S+)", t, re.M):
        d["status"] = m[1]
    return d


def lire_healthcheck(t):
    m = re.search(r"healthCheckResultCode\s*=\s*(\d+)\s*\((\w+)\)", t)
    return {"code": m[1], "label": m[2]} if m else {}


def lire_kpi(t):
    valeur = re.search(r"^\s*(\w+_in_percent)\s+([\d.]+)", t, re.M)
    if not valeur:
        return {}
    seuil = re.search(r"Healthy value range:\s*([\d.]+)", t)
    nom = re.search(r"KPI\s*-\s*(.+?)\s*-\s*Healthy", t)
    return {"nom": nom[1] if nom else valeur[1], "valeur": float(valeur[2]),
            "seuil": float(seuil[1]) if seuil else None}


# ======================================================== 4. VÉRIFICATION DE LA LECTURE
# On ne conclut jamais « OK » sur une lecture douteuse.
CLES = {  # champs obligatoires de chaque famille
    "alarmes": {"sev", "probleme", "mo"}, "etats": {"etat", "mo"}, "compteurs": {"mo", "compteur", "valeur"},
    "cartes": {"fault", "oper", "maint"}, "pools": {"lock", "dis"}, "lgea": {"type"},
    "systemcheck": {"status", "NrOfFailedHC", "NrOfFailedCC"}, "healthcheck": {"code"}, "kpi": {"valeur"},
}
VALEURS_OK = {  # contrôle des valeurs de chaque ligne
    "cartes": lambda r: all(str(r[k]).upper() in ("ON", "OFF") for k in ("fault", "oper", "maint")),
    "pools": lambda r: str(r["lock"]).isdigit() and str(r["dis"]).isdigit(),
    "compteurs": lambda r: str(r["valeur"]).lstrip("-").isdigit(),
}
TOTAL = {  # total annoncé par le log, pour recouper le nombre de lignes lues
    "alarmes": [r"Total:\s*(\d+)\s+Alarms", r"Nr of active alarms are:\s*(\d+)"],
    "etats": [r"Total:\s*(\d+)\s+MOs"],
}
PEUT_ETRE_VIDE = {"compteurs", "lgea"}


def verifier(famille, donnees, sortie):
    """Lève ValueError si la lecture n'est pas fiable."""
    if isinstance(donnees, dict):
        manquants = CLES[famille] - donnees.keys()
        if manquants:
            raise ValueError(f"champs introuvables : {sorted(manquants)}")
        return
    total = next((int(m[1]) for p in TOTAL.get(famille, []) if (m := re.search(p, sortie))), None)
    if not donnees and total != 0 and famille not in PEUT_ETRE_VIDE:
        raise ValueError("aucune ligne lue")
    if total is not None and total != len(donnees):
        raise ValueError(f"{len(donnees)} ligne(s) lues, le log en annonce {total}")
    for r in donnees:
        if not CLES[famille] <= r.keys():
            raise ValueError("colonnes manquantes")
        if famille in VALEURS_OK and not VALEURS_OK[famille](r):
            raise ValueError("valeurs inattendues")


# ======================================================== 5. RÈGLES
# Chaque règle retourne (statut, résumé, preuves). Statuts : OK, INFO, WARNING, PROBLEM.
GRAVITE = {"C": "critical", "M": "major", "m": "minor", "w": "warning"}


def gravite(s):
    return GRAVITE.get(s) or s.lower()          # accepte "M" ou "Major"


def regle_alarmes(rows):
    n = Counter(gravite(r["sev"]) for r in rows)
    graves = [r for r in rows if gravite(r["sev"]) in ("critical", "major")]
    resume = (f"{n['critical']} critique(s), {n['major']} majeure(s), {n['minor']} mineure(s), "
              f"{n['warning']} warning(s) sur {len(rows)} alarmes actives.")
    statut = "PROBLEM" if graves else "WARNING" if n["minor"] else "OK"
    return statut, resume, [texte(r) for r in graves]


def regle_lgea(rows):
    if rows and rows[0]["type"] == "mdp":
        return "PROBLEM", "Mot de passe du nœud refusé : journal non lu.", []
    if rows:
        n = Counter(r["type"] for r in rows)
        return "INFO", f"{n['alarme']} alarme(s) et {n['evenement']} événement(s) sur la période.", [texte(r) for r in rows]
    return "OK", "Aucune alarme ni événement sur la période.", []


def regle_compteurs(rows):
    mauvais = [r for r in rows if int(r["valeur"]) != 0]
    if mauvais:
        return ("PROBLEM", f"{len(mauvais)} compteur(s) non nul(s) sur {len(rows)}.",
                [f"{r['mo']} {r['compteur']} = {r['valeur']}" for r in mauvais])
    return "OK", f"{len(rows)} compteurs lus, tous à 0.", []


def regle_etats(rows):
    desactives = [r for r in rows if r["etat"] == "DISABLED"]
    verrouilles = [r for r in rows if "LOCKED" in (r["etat"], r["adm"])]
    if desactives:
        return "PROBLEM", f"{len(desactives)} objet(s) DISABLED sur {len(rows)}.", [texte(r) for r in desactives]
    if verrouilles:
        return "WARNING", f"{len(verrouilles)} objet(s) LOCKED sur {len(rows)}.", [texte(r) for r in verrouilles]
    return "OK", f"{len(rows)} objet(s), tous ENABLED.", []


def regle_cartes(rows):
    mauvaises = [r for r in rows if (r["fault"].upper(), r["oper"].upper(), r["maint"].upper()) != ("OFF", "ON", "OFF")]
    if mauvaises:
        return "WARNING", f"{len(mauvaises)} carte(s) hors état nominal sur {len(rows)}.", [texte(r) for r in mauvaises]
    return "OK", f"{len(rows)} cartes, toutes nominales.", []


def regle_pools(rows):
    mauvais = [r for r in rows if int(r["lock"]) or int(r["dis"])]
    if mauvais:
        return ("WARNING", f"{len(mauvais)} pool(s) DSP avec des ressources verrouillées/désactivées sur {len(rows)}.",
                [texte(r) + f"  (%Lock={r['lock']} %Dis={r['dis']})" for r in mauvais])
    return "OK", f"{len(rows)} pools DSP lus, rien de verrouillé/désactivé.", []


def regle_kpi(d):
    seuil = d.get("seuil") or 99.7
    valeur = float(d["valeur"])
    preuve = [f"{d.get('nom', 'KPI')} = {valeur}  (plage saine ≥ {seuil})"]
    if valeur < seuil:
        return "WARNING", f"{d.get('nom', 'KPI')} : {valeur}% sous le seuil {seuil}%.", preuve
    return "OK", f"{d.get('nom', 'KPI')} : {valeur}% (seuil {seuil}%).", preuve


def regle_systemcheck(d):
    preuves = [f"{k} = {v}" for k, v in d.items()]
    if d["status"] != "ready":
        return "PROBLEM", f"SystemCheck n'est pas 'ready' ({d['status']}).", preuves
    if d.get("NrOfFailedHC", 0) or d.get("NrOfFailedCC", 0):
        return "PROBLEM", "Des Health/Consistency checks ont échoué.", preuves
    if d.get("NrOfFailedFullSC", 0):
        return ("WARNING", f"SystemCheck 'ready', mais {d['NrOfFailedFullSC']}/{d.get('TotalNrOfSC', '?')} "
                           "full system checks en échec.", preuves)
    return "OK", "SystemCheck 'ready', aucun échec.", preuves


def regle_healthcheck(d):
    preuve = [f"healthCheckResultCode = {d['code']} ({d.get('label', '')})"]
    if int(d["code"]) != 0:
        return "PROBLEM", f"HealthCheck en échec : code {d['code']}.", preuve
    return "OK", "HealthCheck : code 0 (OK).", preuve


def texte(r):
    """Texte d'une ligne : la ligne du log si on l'a, sinon (lecture LLM) les champs."""
    return r.get("ligne") or " | ".join(str(v) for v in r.values())


# ======================================================== COMMANDE -> (famille, lecture, règle)
COMMANDES = [
    (r"^altk\b", "alarmes", lire_alarmes, regle_alarmes),
    (r"^lgea\b", "lgea", lire_lgea, regle_lgea),
    (r"^pdiff\b", "compteurs", lire_compteurs, regle_compteurs),
    (r"^std\b", "pools", lire_pools, regle_pools),
    (r"^st \w+", "etats", lire_etats, regle_etats),
    (r"^cabx\b", "cartes", lire_cartes, regle_cartes),
    (r"^pmr\b", "kpi", lire_kpi, regle_kpi),
    (r"^systemcheck\b", "systemcheck", lire_systemcheck, regle_systemcheck),
    (r"^get \S+ HealthCheck", "healthcheck", lire_healthcheck, regle_healthcheck),
]


def analyser(commande, sortie, llm=None):
    """Analyse une commande. Retourne None si on n'a pas de règle pour elle.
    llm : une fonction llm(famille, sortie) qui lit la sortie à notre place (repli), ou None."""
    for motif, famille, lire, regle in COMMANDES:
        if re.search(motif, commande):
            break
    else:
        return None

    source = "regex"
    try:
        donnees = lire(sortie)
        verifier(famille, donnees, sortie)
    except ValueError as e:
        raison = str(e)
        if llm is None:
            return resultat(commande, "UNPARSED", f"Format non reconnu ({raison}). Aucun LLM configuré.", [], "-")
        try:                                   # repli : le LLM lit, les règles décident toujours
            donnees = llm(famille, sortie)
            verifier(famille, donnees, sortie)
            source = "LLM"
        except Exception as e2:
            return resultat(commande, "UNPARSED", f"Format non reconnu ({raison}) ; repli LLM échoué ({e2}).", [], "-")

    statut, resume, preuves = regle(donnees)
    if source == "LLM":
        recoupe = isinstance(donnees, list) and famille in TOTAL
        resume += " [lu par LLM" + (", recoupé avec le total du log]" if recoupe else " : NON recoupé, à vérifier]")
    return resultat(commande, statut, resume, preuves, source)


def resultat(commande, statut, resume, preuves, source):
    preuves = [re.sub(r"\s{3,}", "  ", p) for p in preuves]
    if len(preuves) > 25:
        preuves = preuves[:25] + [f"... (+{len(preuves) - 25} autres)"]
    return {"commande": commande, "statut": statut, "resume": resume, "preuves": preuves, "lecture": source}


# ======================================================== PROGRAMME PRINCIPAL
ICONE = {"PROBLEM": "🔴", "WARNING": "🟠", "UNPARSED": "❓", "INFO": "🔵", "OK": "🟢"}
GRAVITE_STATUT = {"OK": 0, "INFO": 1, "WARNING": 2, "UNPARSED": 2, "PROBLEM": 3}


def analyser_log(texte_brut, llm=None):
    noeud, sections = decouper(nettoyer(texte_brut))
    resultats = [r for c, s in sections.items() if (r := analyser(c, s, llm))]
    global_ = max((r["statut"] for r in resultats), key=GRAVITE_STATUT.get, default="OK")
    return {"noeud": noeud, "statut_global": global_, "resultats": resultats}

