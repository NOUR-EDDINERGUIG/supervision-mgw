"""Validation par l'équipe réseau : logique pure (sans Streamlit), donc testable seule.

L'interface (pages/2_Pipeline_multi_agents.py) ne fait qu'afficher et appeler ces fonctions.

Rappel des décisions (voir superviseur.DECISIONS) :
    accepte  -> le diagnostic est retenu tel quel
    modifie  -> l'équipe corrige la cause et/ou les actions ; la version corrigée est retenue
    refuse   -> le superviseur relance l'agent 3 pour ce seul problème (relancer_apres_refus) ;
                le nouveau diagnostic doit être validé à son tour

Aucune commande n'est exécutée : cette étape produit seulement une décision enregistrée.
"""

EN_ATTENTE = "en_attente"
ACCEPTE = "accepte"
MODIFIE = "modifie"
RELANCE = "relance"            # refusé puis nouveau diagnostic proposé, pas encore revalidé

LIBELLES = {
    EN_ATTENTE: "⏳ En attente de validation",
    ACCEPTE: "✅ Accepté",
    MODIFIE: "✏️ Modifié par l'équipe",
    RELANCE: "🔄 Refusé — nouveau diagnostic à valider",
}


def parse_actions(texte):
    """Une action par ligne (les lignes vides et les puces « - » ou « • » sont ignorées)."""
    actions = []
    for ligne in (texte or "").splitlines():
        ligne = ligne.strip().lstrip("-•*").strip()
        if ligne:
            actions.append(ligne)
    return actions


def actions_en_texte(actions):
    return "\n".join(actions)


def derniere_decision(decisions, probleme_id):
    """La décision la plus récente pour ce problème (ou None)."""
    for d in reversed(decisions):
        if d["probleme_id"] == probleme_id:
            return d
    return None


def etat_probleme(decisions, probleme_id):
    """EN_ATTENTE, ACCEPTE, MODIFIE ou RELANCE.

    Un refus déclenche immédiatement la relance de l'agent 3 : tant que la dernière décision est
    « refuse », le problème porte donc un nouveau diagnostic que l'équipe n'a pas encore validé."""
    d = derniere_decision(decisions, probleme_id)
    if d is None:
        return EN_ATTENTE
    return {"accepte": ACCEPTE, "modifie": MODIFIE, "refuse": RELANCE}[d["decision"]]


def diagnostic_retenu(diagnostic, modification=None):
    """Diagnostic de l'agent 3, remplacé par les corrections de l'équipe s'il y en a."""
    if not modification:
        return dict(diagnostic)
    retenu = dict(diagnostic)
    retenu["cause_probable"] = modification["cause_probable"]
    retenu["actions"] = list(modification["actions"])
    retenu["modifie_par_equipe"] = True
    return retenu


def bilan(resultat):
    """Compte les problèmes par état : {'en_attente': 2, 'accepte': 1, ...}."""
    decisions = resultat.get("decisions", [])
    compte = {EN_ATTENTE: 0, ACCEPTE: 0, MODIFIE: 0, RELANCE: 0}
    for d in (resultat.get("etape3") or {}).get("diagnostics", []):
        compte[etat_probleme(decisions, d["probleme_id"])] += 1
    return compte


def tout_est_valide(resultat):
    """Vrai quand chaque diagnostic est accepté ou modifié (aucun en attente, aucun à revalider)."""
    b = bilan(resultat)
    return (b[EN_ATTENTE] + b[RELANCE] == 0) and (b[ACCEPTE] + b[MODIFIE] > 0)


def exporter(resultat, modifications):
    """Décision finale de l'équipe réseau, prête à être enregistrée en JSON."""
    decisions = resultat.get("decisions", [])
    lignes = []
    for d in (resultat.get("etape3") or {}).get("diagnostics", []):
        pid = d["probleme_id"]
        derniere = derniere_decision(decisions, pid)
        etat = etat_probleme(decisions, pid)
        lignes.append({
            "probleme_id": pid,
            "titre": d["titre"],
            "etat": etat,
            "commentaire": derniere["commentaire"] if derniere else "",
            "diagnostic_retenu": diagnostic_retenu(d, modifications.get(pid)) if etat in (ACCEPTE, MODIFIE) else None,
        })
    return {
        "noeud": resultat["etape3"]["noeud"] if resultat.get("etape3") else None,
        "valide_en_entier": tout_est_valide(resultat),
        "problemes": lignes,
        "historique_des_decisions": decisions,
        "execution": "aucune commande exécutée : décisions enregistrées uniquement",
    }
