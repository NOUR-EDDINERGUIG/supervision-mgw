"""Page « Pipeline multi-agents » : le workflow LangGraph rendu visible.

Superviseur -> agent d'analyse et RAG -> agent de diagnostic. Pour chaque agent : rôle, statut, heures,
durée, résumé et messages JSON réellement échangés. La validation des recommandations par l'équipe réseau
se fait dans la page « Recommandations ». Chaque analyse est enregistrée dans l'historique (sma/stockage.py).
Aucune commande n'est exécutée sur l'équipement.
"""
import time
from pathlib import Path

import streamlit as st

from sma import incidents, stockage, style
from sma import presentation as pr
from sma.agents.superviseur import executer_pipeline, fusionner
from views.validation_ui import llm_desactive

EXEMPLE = Path(__file__).resolve().parent.parent / "data" / "Pre.txt"
SRC_EXEMPLE, SRC_TELEVERSER = "Exemple data/Pre.txt", "Téléverser un fichier"


def sources_disponibles():
    """Sources de log proposées, la plus pertinente en premier."""
    liste = []
    
    if EXEMPLE.is_file():
        liste.append(SRC_EXEMPLE)
    return liste + [SRC_TELEVERSER]


def libelle_etape(noeud, maj, journal):
    e = next((x for x in reversed(journal) if x["noeud"] == noeud), None)
    return f"{pr.NOMS_NOEUDS.get(noeud, noeud)} terminé" + (f" en {pr.duree_texte(e['duree_s'])}" if e else "")


# ============================================================ ACTION
def lancer(texte, nom_fichier, avec_llm, avec_rag):
    """Exécute le pipeline en montrant l'avancement en direct, puis enregistre l'analyse dans l'historique."""
    llm = None if avec_llm else llm_desactive
    rag = "auto"
    if not avec_rag:
        rag = None
    else:
        try:
            from sma import rag as _  # noqa: F401
        except Exception as e:
            st.warning(f"Recherche documentaire indisponible ({e}). Le pipeline continue sans documentation.")
            rag = None
    partiel = {"rapport": None, "etape2": None, "etape3": None, "trace": [], "journal": []}
    graphe = st.empty()
    graphe.markdown(style.graphe_agents(pr.statuts_agents(partiel, "superviseur")), unsafe_allow_html=True)
    debut = time.perf_counter()
    with st.status("Les agents travaillent. Avec le LLM, comptez une à trois minutes.", expanded=True) as suivi:
        def rappel(noeud, maj):
            fusionner(partiel, maj or {})
            suivi.write("✓ " + libelle_etape(noeud, maj, partiel["journal"]))
            graphe.markdown(style.graphe_agents(pr.statuts_agents(partiel, pr.SUIVANT.get(noeud))), unsafe_allow_html=True)
        resultat = executer_pipeline(texte, llm=llm, rag=rag, rappel=rappel)
        suivi.update(label="Pipeline terminé", state="complete", expanded=False)
    duree = round(time.perf_counter() - debut, 1)
    st.session_state["utiliser_llm"] = avec_llm
    st.session_state["utiliser_rag"] = avec_rag
    try:
        st.session_state["analyse_courante"] = stockage.enregistrer_analyse(resultat, duree, fichier=nom_fichier)
        st.session_state.pop("resultat_hors_base", None)
    except Exception as e:
        st.session_state["resultat_hors_base"] = {"resultat": resultat, "erreur": str(e)}

# ============================================================ AFFICHAGE
def compter_statuts(rapport):
    return {s: sum(r["statut"] == s for r in rapport["resultats"]) for s in style.STATUTS}


def afficher_noeud(resultat):
    rapport = resultat["rapport"]
    nb = compter_statuts(rapport)
    phrase = f"{len(rapport['resultats'])} commandes analysées, {nb['PROBLEM']} en problème"
    st.markdown(style.bandeau_noeud(rapport["noeud"], rapport["statut_global"], phrase), unsafe_allow_html=True)
    st.markdown(style.bande_statuts(nb), unsafe_allow_html=True)


def afficher_agent(a):
    """Détail d'un agent : statut, heures, durée, résumé, puis messages JSON dans des sections dépliables."""
    st.markdown(style.badges([(a["libelle_statut"], a["ton"])] + ([(a["mode"], "attention" if a["mode"] == "Règles seules" else "info")] if a["mode"] else [])),
                unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Démarrage", a["heure_debut"] or "non disponible")
    c2.metric("Fin", a["heure_fin"] or "non disponible")
    c3.metric("Durée", pr.duree_texte(a["duree_s"]))
    if a["passages"] > 1:
        st.caption(f"{a['passages']} passages (relance décidée par le superviseur) : la durée est cumulée.")
    st.markdown(style.etiquette("Résumé du résultat"), unsafe_allow_html=True)
    st.write(a["resume"])
    with st.expander("Message JSON reçu"):
        st.json(a["message_entrant"] if a["message_entrant"] is not None else {}, expanded=False)
    with st.expander("Message JSON produit"):
        st.json(a["message_sortant"] if a["message_sortant"] is not None else {}, expanded=False)


def afficher_transitions(resultat):
    t = pr.transitions(resultat)
    st.markdown(style.zone("Décisions du superviseur"), unsafe_allow_html=True)
    if not t:
        st.caption("Le journal d'exécution n'a pas été enregistré pour cette analyse ; seule la trace textuelle est disponible.")
    else:
        st.dataframe([{"De": de, "Vers": vers, "Raison": raison} for de, vers, raison in t], hide_index=True)
    with st.expander("Trace du graphe LangGraph"):
        for ligne in resultat["trace"]:
            st.write("• " + ligne)


def afficher_resultat(resultat, analyse=None):
    afficher_noeud(resultat)
    agents = pr.statuts_agents(resultat)
    st.markdown(style.zone("Workflow"), unsafe_allow_html=True)
    st.markdown(style.graphe_agents(agents), unsafe_allow_html=True)
    onglets = st.tabs([a["nom"] for a in agents])
    for onglet, a in zip(onglets, agents):
        with onglet:
            afficher_agent(a)
    afficher_transitions(resultat)
    if resultat.get("etape3") and resultat["etape3"]["diagnostics"]:
        st.success(f"{len(resultat['etape3']['diagnostics'])} recommandation(s) à valider par l'équipe réseau.")
        try:
            st.page_link("views/recommandations.py", label="Valider les recommandations", icon=":material/fact_check:")
        except Exception:
            pass
    else:
        st.success("Aucune anomalie détectée : les agents 2 et 3 n'ont pas été appelés.")


def libelle_analyse(a):
    fichier = f" · {a['fichier']}" if a.get("fichier") else ""
    return f"#{a['id']} · {a['date'].replace('T', ' ')[:16]} · nœud {a['noeud']}{fichier}"


def panneau_commandes():
    """Choix du log et des options, puis bouton de lancement. Retourne (clic, texte, nom, avec_llm, avec_rag)."""
    with st.container(key="panneau_commandes"):
        st.markdown(style.titre_panneau("Nouvelle analyse", "Le log est anonymisé avant l'analyse : utilisateur, IP, e-mails, mots de passe."),
                    unsafe_allow_html=True)
        gauche, droite = st.columns([3, 2])
        with gauche:
            source = st.radio("Source du log", sources_disponibles(), key="src_log", horizontal=True)
            fichier = st.file_uploader("Log de la session AMOS (.txt)", type=["txt", "log"], key="log_pipeline") \
                if source == SRC_TELEVERSER else None
        with droite:
            avec_llm = st.checkbox("Utiliser le LLM (Gemini puis Groq)", value=st.session_state.get("utiliser_llm", True), key="opt_llm",
                                   help="Décoché : les agents travaillent par règles seulement, en quelques secondes.")
            avec_rag = st.checkbox("Utiliser la recherche documentaire (RAG)", value=st.session_state.get("utiliser_rag", True), key="opt_rag")
            clic = st.button("Lancer le pipeline", type="primary", key="lancer_pipeline", use_container_width=True)
    texte = nom = None
    if source == SRC_EXEMPLE:
        texte, nom = EXEMPLE.read_text(encoding="utf-8", errors="ignore"), EXEMPLE.name
    elif fichier is not None:
        texte, nom = fichier.getvalue().decode("utf-8", errors="ignore"), fichier.name
    return clic, texte, nom, avec_llm, avec_rag


def main():
    st.markdown(style.entete(
        "Pipeline multi-agents",
        ), unsafe_allow_html=True)

    clic, texte, nom, avec_llm, avec_rag = panneau_commandes()

    # 1. Au clic : on mémorise la demande et on efface immédiatement l'écran précédent
    if clic:
        if texte is None:
            st.error("Aucun log choisi. Importez-en un dans « Analyse des logs », cochez l'exemple ou téléversez un fichier.")
            return
        st.session_state["job_pipeline"] = {
            "texte": texte,
            "nom": nom,
            "avec_llm": avec_llm,
            "avec_rag": avec_rag,
        }
        st.rerun()

    # 2. Pendant l'exécution : l'ancien écran est déjà effacé, on n'affiche QUE les agents en cours
    job = st.session_state.pop("job_pipeline", None)
    if job is not None:
        lancer(job["texte"], job["nom"], job["avec_llm"], job["avec_rag"])
        st.rerun()

    # 3. Au repos : affichage normal de l'analyse sélectionnée (une seule fois)
    hors_base = st.session_state.get("resultat_hors_base")
    if hors_base:
        st.warning(f"L'historique n'a pas pu être enregistré : {hors_base['erreur']}")
        afficher_resultat(hors_base["resultat"])
        return

    analyses = stockage.lister_analyses(50)
    if not analyses:
        st.info("Aucune analyse pour l'instant. Choisissez un log puis cliquez sur « Lancer le pipeline ».")
        return
    ids = [a["id"] for a in analyses]
    voulue = st.session_state.get("analyse_courante")
    libelles = {a["id"]: libelle_analyse(a) for a in analyses}
    aid = st.selectbox("Analyse affichée", ids, index=ids.index(voulue) if voulue in ids else 0, format_func=libelles.get, key="pipe_analyse")
    st.session_state["analyse_courante"] = aid
    c = incidents.charger(aid)
    if c["resultat"] is None:
        st.warning("Le détail de cette analyse n'a pas été enregistré (analyse antérieure à la mise à jour de l'historique). "
                   "Relancez le pipeline sur le même log.")
        return
    afficher_resultat(c["resultat"], c["analyse"])


if __name__ == "__main__":
    main()
