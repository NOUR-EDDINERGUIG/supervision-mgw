"""Comptes utilisateurs : table SQLite `utilisateurs` dans la même base que l'historique.

Les mots de passe ne sont JAMAIS enregistrés en clair : on garde un sel aléatoire et l'empreinte
PBKDF2-SHA256 (240 000 itérations). Ce module ne dépend pas de Streamlit : il se teste seul.
"""
import hashlib
import hmac
import re
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime

from . import stockage

ITERATIONS = 240_000
ROLES = {"admin": "Administrateur", "analyste": "Analyste réseau"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilisateurs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    identifiant TEXT NOT NULL UNIQUE,
    nom TEXT NOT NULL,
    email TEXT,
    role TEXT NOT NULL DEFAULT 'analyste',
    sel TEXT NOT NULL,
    mot_de_passe TEXT NOT NULL,
    cree_le TEXT NOT NULL,
    derniere_connexion TEXT
);
"""


class ErreurAuth(ValueError):
    """Message destiné à l'utilisateur (champ invalide, mot de passe incorrect...)."""


def _connexion(chemin=None):
    c = stockage._chemin(chemin)
    c.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(c)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _hacher(mot_de_passe, sel_hex):
    return hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode("utf-8"), bytes.fromhex(sel_hex), ITERATIONS).hex()


def _public(ligne):
    """L'utilisateur sans sel ni empreinte (c'est ce qu'on garde en session)."""
    return {k: ligne[k] for k in ("id", "identifiant", "nom", "email", "role", "cree_le", "derniere_connexion")}


def _maintenant():
    return datetime.now().isoformat(timespec="seconds")


# ------------------------------------------------------------ validation
def valider_mot_de_passe(mot_de_passe):
    if len(mot_de_passe) < 8:
        raise ErreurAuth("Le mot de passe doit contenir au moins 8 caractères.")
    if not (re.search(r"[A-Za-z]", mot_de_passe) and re.search(r"\d", mot_de_passe)):
        raise ErreurAuth("Le mot de passe doit contenir au moins une lettre et un chiffre.")


def _valider_identite(identifiant, nom, email):
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", identifiant):
        raise ErreurAuth("Identifiant : 3 à 30 caractères (lettres minuscules, chiffres, point, tiret, tiret bas).")
    if len(nom.strip()) < 2:
        raise ErreurAuth("Le nom est obligatoire.")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ErreurAuth("Adresse e-mail invalide.")


# ------------------------------------------------------------ comptes
def nombre_utilisateurs(chemin=None):
    with closing(_connexion(chemin)) as conn:
        return conn.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0]


def creer_utilisateur(identifiant, nom, mot_de_passe, email="", role="analyste", chemin=None):
    identifiant, nom, email = identifiant.strip().lower(), nom.strip(), email.strip()
    _valider_identite(identifiant, nom, email)
    valider_mot_de_passe(mot_de_passe)
    if role not in ROLES:
        raise ErreurAuth("Rôle inconnu.")
    sel = secrets.token_hex(16)
    try:
        with closing(_connexion(chemin)) as conn:
            cur = conn.execute(
                "INSERT INTO utilisateurs (identifiant, nom, email, role, sel, mot_de_passe, cree_le) VALUES (?,?,?,?,?,?,?)",
                (identifiant, nom, email, role, sel, _hacher(mot_de_passe, sel), _maintenant()))
            conn.commit()
            return lire_utilisateur(cur.lastrowid, chemin)
    except sqlite3.IntegrityError:
        raise ErreurAuth("Cet identifiant existe déjà.") from None


def lire_utilisateur(utilisateur_id, chemin=None):
    with closing(_connexion(chemin)) as conn:
        ligne = conn.execute("SELECT * FROM utilisateurs WHERE id=?", (utilisateur_id,)).fetchone()
    return _public(ligne) if ligne else None


def lister_utilisateurs(chemin=None):
    with closing(_connexion(chemin)) as conn:
        return [_public(l) for l in conn.execute("SELECT * FROM utilisateurs ORDER BY id")]


def verifier(identifiant, mot_de_passe, chemin=None):
    """L'utilisateur si l'identifiant et le mot de passe sont bons, sinon None (sans dire lequel est faux)."""
    with closing(_connexion(chemin)) as conn:
        ligne = conn.execute("SELECT * FROM utilisateurs WHERE identifiant=?", (identifiant.strip().lower(),)).fetchone()
        # Même durée de calcul si l'identifiant n'existe pas : on ne révèle pas quels comptes existent.
        sel = ligne["sel"] if ligne else "00" * 16
        empreinte = _hacher(mot_de_passe, sel)
        if not ligne or not hmac.compare_digest(empreinte, ligne["mot_de_passe"]):
            return None
        conn.execute("UPDATE utilisateurs SET derniere_connexion=? WHERE id=?", (_maintenant(), ligne["id"]))
        conn.commit()
        return lire_utilisateur(ligne["id"], chemin)


def modifier_profil(utilisateur_id, nom, email="", chemin=None):
    nom, email = nom.strip(), email.strip()
    _valider_identite("x" * 3, nom, email)
    with closing(_connexion(chemin)) as conn:
        conn.execute("UPDATE utilisateurs SET nom=?, email=? WHERE id=?", (nom, email, utilisateur_id))
        conn.commit()
    return lire_utilisateur(utilisateur_id, chemin)


def changer_mot_de_passe(utilisateur_id, ancien, nouveau, chemin=None):
    with closing(_connexion(chemin)) as conn:
        ligne = conn.execute("SELECT * FROM utilisateurs WHERE id=?", (utilisateur_id,)).fetchone()
        if not ligne or not hmac.compare_digest(_hacher(ancien, ligne["sel"]), ligne["mot_de_passe"]):
            raise ErreurAuth("Le mot de passe actuel est incorrect.")
        valider_mot_de_passe(nouveau)
        if ancien == nouveau:
            raise ErreurAuth("Le nouveau mot de passe doit être différent de l'ancien.")
        sel = secrets.token_hex(16)
        conn.execute("UPDATE utilisateurs SET sel=?, mot_de_passe=? WHERE id=?", (sel, _hacher(nouveau, sel), utilisateur_id))
        conn.commit()


def supprimer_utilisateur(utilisateur_id, chemin=None):
    """Refuse de supprimer le dernier administrateur."""
    with closing(_connexion(chemin)) as conn:
        cible = conn.execute("SELECT role FROM utilisateurs WHERE id=?", (utilisateur_id,)).fetchone()
        if not cible:
            return
        if cible["role"] == "admin" and conn.execute("SELECT COUNT(*) FROM utilisateurs WHERE role='admin'").fetchone()[0] <= 1:
            raise ErreurAuth("Impossible de supprimer le dernier administrateur.")
        conn.execute("DELETE FROM utilisateurs WHERE id=?", (utilisateur_id,))
        conn.commit()