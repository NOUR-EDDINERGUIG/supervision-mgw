"""Page « Administration » (administrateurs seulement) : modèle de langage, documentation, historique, bibliothèques, utilisateurs.

On n'affiche jamais la valeur d'une clé API, seulement sa présence. Les clés et modèles se règlent dans le
fichier .env à la racine du projet (voir .env.example).
"""
import streamlit as st

from sma import auth, connexion, formats, stockage, style, systeme
from sma.rag import CHUNK_OVERLAP, CHUNK_SIZE, DOCS_DIR, STORE_DIR, TOP_N, fichiers_documentation


def pastille_cle(nom, presente):
    return (f"{nom} : configurée", "ok") if presente else (f"{nom} : absente", "danger")


def panneau_llm():
    cfg = systeme.configuration_llm()
    with st.container(key="panneau_param_llm"):
        st.markdown(style.titre_panneau("Modèle de langage", "Utilisé pour regrouper, diagnostiquer et répondre dans le chatbot"), unsafe_allow_html=True)
        st.markdown(style.badges([pastille_cle(n, p) for n, p in cfg["cles"].items()]), unsafe_allow_html=True)
        st.write(f"Ordre d'essai : **{' → '.join(cfg['ordre'])}**. Gemini : `{cfg['gemini_modele']}`. Groq : `{cfg['groq_modele']}`.")
        st.caption("Pour changer les clés, les modèles ou l'ordre, modifiez le fichier .env puis relancez l'application.")
        st.markdown(style.etiquette("Préférences de la session"), unsafe_allow_html=True)
        st.session_state["utiliser_llm"] = st.checkbox("Utiliser le LLM par défaut", value=st.session_state.get("utiliser_llm", True),
                                                       key="set_llm", help="Décoché : agents et chatbot travaillent sans LLM (règles seulement).")
        st.session_state["utiliser_rag"] = st.checkbox("Utiliser la recherche documentaire par défaut", value=st.session_state.get("utiliser_rag", True),
                                                       key="set_rag")


def panneau_rag():
    ton, detail = systeme.etat_index_doc()
    with st.container(key="panneau_param_rag"):
        st.markdown(style.titre_panneau("Documentation (RAG)"), unsafe_allow_html=True)
        st.markdown(style.badges([(f"Index : {detail}", ton)]), unsafe_allow_html=True)
        st.write(f"Dossier des documents : `{DOCS_DIR.name}/` ({len(fichiers_documentation())} fichier(s)). Index : `{STORE_DIR.name}/`.")
        st.caption(f"Découpage : {CHUNK_SIZE} caractères avec {CHUNK_OVERLAP} de recouvrement ; {TOP_N} extraits gardés après reclassement.")


def panneau_historique():
    stats = stockage.statistiques()
    with st.container(key="panneau_param_historique"):
        st.markdown(style.titre_panneau("Historique"), unsafe_allow_html=True)
        st.write(f"Base SQLite : `{stockage._chemin()}`")
        st.markdown(style.badges([(f"{stats['nb_analyses']} analyse(s)", "marque"), (f"{stats['nb_decisions']} décision(s)", "neutre"),
                                  (f"{len(stockage.lister_conversations(1000))} conversation(s)", "neutre")]), unsafe_allow_html=True)
        st.caption("Le log brut n'est jamais enregistré. Pour effacer l'historique, utilisez la page « Historique et audit ».")


def panneau_versions():
    with st.container(key="panneau_param_versions"):
        st.markdown(style.titre_panneau("Bibliothèques"), unsafe_allow_html=True)
        st.dataframe([{"Bibliothèque": n, "Version": v or "non installée"} for n, v in systeme.dependances().items()], hide_index=True)


def panneau_utilisateurs():
    """Réservé aux administrateurs : liste des comptes, ajout, suppression."""
    u = connexion.utilisateur_courant()
    with st.container(key="panneau_param_utilisateurs"):
        st.markdown(style.titre_panneau("Utilisateurs", "Comptes autorisés à se connecter"), unsafe_allow_html=True)
        comptes = auth.lister_utilisateurs()
        st.dataframe([{"Nom": c["nom"], "Identifiant": c["identifiant"], "Rôle": auth.ROLES.get(c["role"], c["role"]),
                       "Dernière connexion": (formats.date_fr(c["derniere_connexion"]) or "jamais")} for c in comptes], hide_index=True)
        with st.expander("Ajouter un utilisateur"):
            with st.form("form_nouvel_utilisateur", clear_on_submit=True):
                nom = st.text_input("Nom complet")
                identifiant = st.text_input("Identifiant")
                email = st.text_input("E-mail (facultatif)")
                role = st.selectbox("Rôle", list(auth.ROLES), format_func=lambda r: auth.ROLES[r], index=1)
                mdp = st.text_input("Mot de passe provisoire", type="password")
                envoye = st.form_submit_button("Créer le compte")
            if envoye:
                try:
                    auth.creer_utilisateur(identifiant, nom, mdp, email, role)
                except auth.ErreurAuth as e:
                    st.error(str(e))
                else:
                    st.success("Compte créé.")
                    st.rerun()
        autres = [c for c in comptes if c["id"] != u["id"]]
        if autres:
            with st.expander("Supprimer un utilisateur"):
                choix = st.selectbox("Compte", autres, format_func=lambda c: f"{c['nom']} ({c['identifiant']})")
                if st.button("Supprimer ce compte", key="suppr_utilisateur"):
                    try:
                        auth.supprimer_utilisateur(choix["id"])
                    except auth.ErreurAuth as e:
                        st.error(str(e))
                    else:
                        st.rerun()


def main():
    if not formats.est_admin(connexion.utilisateur_courant()):
        st.error("Cette page est réservée aux administrateurs.")
        return
    st.markdown(style.entete("Administration", "Configuration du service, de la documentation et des comptes utilisateurs."), unsafe_allow_html=True)
    gauche, droite = st.columns(2)
    with gauche:
        panneau_llm()
        panneau_historique()
    with droite:
        panneau_rag()
        panneau_versions()
    panneau_utilisateurs()


if __name__ == "__main__":
    main()