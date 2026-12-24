"""Historique des analyses et des décisions de l'équipe réseau (SQLite, déjà inclus dans Python).

Le fichier est data/historique.db (créé tout seul au premier usage). Pour le changer :
variable d'environnement SMA_DB, ou paramètre `chemin` des fonctions (utile dans les tests).

Ce module ne dépend pas de Streamlit. Le log brut n'est jamais enregistré. Sont conservés : le résultat
du pipeline (noeud, statuts, problèmes, diagnostics, sources, trace, lignes de preuve déjà anonymisées par
detection.nettoyer), le nom du fichier, le journal d'exécution des agents et les conversations du chatbot.

Les bases créées avant l'ajout de ces champs sont complétées automatiquement (voir _migrer).
"""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

DB_PAR_DEFAUT = Path(__file__).resolve().parent.parent / "data" / "historique.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    noeud TEXT,
    statut_global TEXT,
    nb_commandes INTEGER,
    statuts TEXT,            -- JSON {"PROBLEM": 3, "OK": 11, ...}
    nb_problemes INTEGER,
    gravites TEXT,           -- JSON {"majeure": 3, ...}
    nb_diagnostics INTEGER,
    problemes TEXT,          -- JSON [{"id","titre","gravite","confiance"}]
    source_agent2 TEXT,
    source_agent3 TEXT,
    rag TEXT,
    duree_s REAL
);
CREATE TABLE IF NOT EXISTS decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analyse_id INTEGER REFERENCES analyses(id),
    date TEXT NOT NULL,
    probleme_id TEXT,
    titre TEXT,
    gravite TEXT,
    decision TEXT NOT NULL,  -- accepte | modifie | refuse
    commentaire TEXT,
    cause TEXT,
    actions TEXT             -- JSON [..]
);
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    titre TEXT,
    analyse_id INTEGER       -- analyse servant de contexte au chatbot (facultatif)
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    date TEXT NOT NULL,
    role TEXT NOT NULL,      -- user | assistant
    contenu TEXT NOT NULL,
    sources TEXT,            -- JSON [..] références « fichier.pdf (p.12) »
    extraits TEXT            -- JSON [{source, page, extrait, score}]
);
"""

# Colonnes ajoutées après la première version : (nom, type). Ajoutées si absentes, sans toucher aux données.
COLONNES_AJOUTEES = [("fichier", "TEXT"), ("resultat_json", "TEXT"), ("journal", "TEXT")]
# Ce qu'on lit pour une liste d'analyses (sans le gros résultat complet).
COLONNES_LISTE = ("id, date, noeud, statut_global, nb_commandes, statuts, nb_problemes, gravites, nb_diagnostics, "
                  "problemes, source_agent2, source_agent3, rag, duree_s, fichier, journal")


def _chemin(chemin=None):
    return Path(chemin or os.environ.get("SMA_DB") or DB_PAR_DEFAUT)


def _connexion(chemin=None):
    c = _chemin(chemin)
    c.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(c)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    _migrer(conn)
    return conn


def _migrer(conn):
    """Ajoute à une ancienne base les colonnes apparues depuis (idempotent)."""
    existantes = {ligne["name"] for ligne in conn.execute("PRAGMA table_info(analyses)")}
    for nom, type_sql in COLONNES_AJOUTEES:
        if nom not in existantes:
            conn.execute(f"ALTER TABLE analyses ADD COLUMN {nom} {type_sql}")
    conn.commit()


def _maintenant():
    return datetime.now().isoformat(timespec="seconds")


def libelle_source(texte):
    """« règles seulement (LLM échoué : ...) » -> « règles seulement » (la fin est trop longue à afficher)."""
    return (texte or "").split(" (")[0].strip()


# ============================================================ ÉCRITURE
def enregistrer_analyse(resultat, duree_s=None, chemin=None, fichier=None):
    """Enregistre le résultat de executer_pipeline et renvoie l'identifiant de l'analyse.
    fichier : nom du log analysé (pour l'affichage). Le contenu du log n'est jamais enregistré."""
    rapport = resultat["rapport"]
    e2, e3 = resultat.get("etape2"), resultat.get("etape3")
    statuts = {}
    for r in rapport["resultats"]:
        statuts[r["statut"]] = statuts.get(r["statut"], 0) + 1
    gravite_de = {p["id"]: p["gravite"] for p in (e2 or {}).get("problemes", [])}
    diagnostics = (e3 or {}).get("diagnostics", [])
    gravites = {}
    for g in gravite_de.values():
        gravites[g] = gravites.get(g, 0) + 1
    problemes = [{"id": d["probleme_id"], "titre": d["titre"], "gravite": gravite_de.get(d["probleme_id"], "info"),
                  "confiance": d["confiance"]} for d in diagnostics]
    with closing(_connexion(chemin)) as conn, conn:
        cur = conn.execute(
            "INSERT INTO analyses (date, noeud, statut_global, nb_commandes, statuts, nb_problemes, gravites,"
            " nb_diagnostics, problemes, source_agent2, source_agent3, rag, duree_s, fichier, resultat_json, journal)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (_maintenant(), rapport["noeud"], rapport["statut_global"], len(rapport["resultats"]),
             json.dumps(statuts), len(gravite_de), json.dumps(gravites), len(diagnostics), json.dumps(problemes),
             libelle_source(e2["source"]) if e2 else "non appelé", libelle_source(e3["source"]) if e3 else "non appelé",
             libelle_source(e2["rag"]) if e2 else "non appelé", duree_s, fichier,
             json.dumps(resultat, ensure_ascii=False, default=str),
             json.dumps(resultat.get("journal") or [], ensure_ascii=False, default=str)))
        return cur.lastrowid


def enregistrer_decision(analyse_id, probleme_id, titre, gravite, decision, commentaire="", retenu=None, chemin=None):
    """Une ligne par décision de l'équipe réseau. `retenu` = diagnostic retenu (cause + actions) s'il y en a un."""
    retenu = retenu or {}
    with closing(_connexion(chemin)) as conn, conn:
        cur = conn.execute(
            "INSERT INTO decisions (analyse_id, date, probleme_id, titre, gravite, decision, commentaire, cause, actions)"
            " VALUES (?,?,?,?,?,?,?,?,?)",
            (analyse_id, _maintenant(), probleme_id, titre, gravite, decision, commentaire,
             retenu.get("cause_probable", ""), json.dumps(retenu.get("actions", []), ensure_ascii=False)))
        return cur.lastrowid


def mettre_a_jour_resultat(analyse_id, resultat, chemin=None):
    """Remplace le résultat complet d'une analyse (après une relance de l'agent 3, par exemple)."""
    with closing(_connexion(chemin)) as conn, conn:
        conn.execute("UPDATE analyses SET resultat_json = ?, journal = ? WHERE id = ?",
                     (json.dumps(resultat, ensure_ascii=False, default=str),
                      json.dumps(resultat.get("journal") or [], ensure_ascii=False, default=str), analyse_id))


def effacer_historique(chemin=None):
    with closing(_connexion(chemin)) as conn, conn:
        conn.execute("DELETE FROM decisions")
        conn.execute("DELETE FROM analyses")


# ============================================================ LECTURE
def _analyse(ligne):
    d = dict(ligne)
    for cle in ("statuts", "gravites", "problemes", "journal"):
        if cle in d:
            d[cle] = json.loads(d[cle] or ("{}" if cle in ("statuts", "gravites") else "[]"))
    d.pop("resultat_json", None)
    return d


def lister_analyses(limite=50, chemin=None):
    """Les plus récentes d'abord."""
    with closing(_connexion(chemin)) as conn:
        lignes = conn.execute(f"SELECT {COLONNES_LISTE} FROM analyses ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
    return [_analyse(x) for x in lignes]


def derniere_analyse(chemin=None):
    liste = lister_analyses(1, chemin)
    return liste[0] if liste else None


def charger_resultat(analyse_id, chemin=None):
    """Le résultat complet du pipeline (rapport, etape2, etape3, trace, journal), ou None si l'analyse
    est inconnue ou a été enregistrée avant l'ajout de ce champ."""
    with closing(_connexion(chemin)) as conn:
        ligne = conn.execute("SELECT resultat_json FROM analyses WHERE id = ?", (analyse_id,)).fetchone()
    return json.loads(ligne["resultat_json"]) if ligne and ligne["resultat_json"] else None


def lire_analyse(analyse_id, chemin=None):
    """Une analyse (mêmes champs que lister_analyses), ou None."""
    with closing(_connexion(chemin)) as conn:
        ligne = conn.execute(f"SELECT {COLONNES_LISTE} FROM analyses WHERE id = ?", (analyse_id,)).fetchone()
    return _analyse(ligne) if ligne else None


def lister_decisions(limite=200, analyse_id=None, chemin=None):
    """Les plus récentes d'abord. Les actions sont rendues sous forme de liste."""
    requete, params = "SELECT d.*, a.noeud FROM decisions d LEFT JOIN analyses a ON a.id = d.analyse_id", []
    if analyse_id is not None:
        requete += " WHERE d.analyse_id = ?"
        params.append(analyse_id)
    requete += " ORDER BY d.id DESC LIMIT ?"
    params.append(limite)
    with closing(_connexion(chemin)) as conn:
        lignes = conn.execute(requete, params).fetchall()
    sortie = []
    for x in lignes:
        d = dict(x)
        d["actions"] = json.loads(d["actions"] or "[]")
        sortie.append(d)
    return sortie


def repartition_decisions(chemin=None):
    """{'accepte': 4, 'modifie': 1, 'refuse': 2} (zéro si aucune)."""
    with closing(_connexion(chemin)) as conn:
        lignes = conn.execute("SELECT decision, COUNT(*) AS n FROM decisions GROUP BY decision").fetchall()
    compte = {"accepte": 0, "modifie": 0, "refuse": 0}
    compte.update({x["decision"]: x["n"] for x in lignes})
    return compte


def statistiques(chemin=None):
    """Chiffres de la vue d'ensemble."""
    with closing(_connexion(chemin)) as conn:
        nb_analyses = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
    rep = repartition_decisions(chemin)
    total = sum(rep.values())
    return {"nb_analyses": nb_analyses, "nb_decisions": total, "repartition": rep,
            "taux_acceptation": round(100 * (rep["accepte"] + rep["modifie"]) / total) if total else None}


# ============================================================ CONVERSATIONS DU CHATBOT
def creer_conversation(titre="Nouvelle conversation", analyse_id=None, chemin=None):
    with closing(_connexion(chemin)) as conn, conn:
        return conn.execute("INSERT INTO conversations (date, titre, analyse_id) VALUES (?,?,?)",
                            (_maintenant(), titre, analyse_id)).lastrowid


def ajouter_message(conversation_id, role, contenu, sources=None, extraits=None, chemin=None):
    if role not in ("user", "assistant"):
        raise ValueError(f"rôle inconnu : {role!r}")
    with closing(_connexion(chemin)) as conn, conn:
        return conn.execute(
            "INSERT INTO messages (conversation_id, date, role, contenu, sources, extraits) VALUES (?,?,?,?,?,?)",
            (conversation_id, _maintenant(), role, contenu, json.dumps(sources or [], ensure_ascii=False),
             json.dumps(extraits or [], ensure_ascii=False))).lastrowid


def lister_conversations(limite=50, chemin=None):
    """Les plus récentes d'abord, avec le nombre de messages."""
    with closing(_connexion(chemin)) as conn:
        lignes = conn.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS nb_messages "
            "FROM conversations c ORDER BY c.id DESC LIMIT ?", (limite,)).fetchall()
    return [dict(x) for x in lignes]


def lire_messages(conversation_id, chemin=None):
    """Dans l'ordre chronologique ; sources et extraits sont rendus sous forme de listes."""
    with closing(_connexion(chemin)) as conn:
        lignes = conn.execute("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id", (conversation_id,)).fetchall()
    sortie = []
    for x in lignes:
        d = dict(x)
        d["sources"] = json.loads(d["sources"] or "[]")
        d["extraits"] = json.loads(d["extraits"] or "[]")
        sortie.append(d)
    return sortie


def renommer_conversation(conversation_id, titre, chemin=None):
    with closing(_connexion(chemin)) as conn, conn:
        conn.execute("UPDATE conversations SET titre = ? WHERE id = ?", (titre, conversation_id))


def supprimer_conversation(conversation_id, chemin=None):
    with closing(_connexion(chemin)) as conn, conn:
        conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
