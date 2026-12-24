"""Page « Mon compte » : profil et mot de passe de l'utilisateur connecté (tous les rôles)."""
import streamlit as st

from sma import auth, connexion, style


def panneau_profil():
    u = connexion.utilisateur_courant()
    with st.container(key="panneau_param_profil"):
        st.markdown(style.titre_panneau("Mon profil", f"Identifiant : {u['identifiant']} · {auth.ROLES.get(u['role'], u['role'])}"), unsafe_allow_html=True)
        with st.form("form_profil"):
            nom = st.text_input("Nom complet", value=u["nom"])
            email = st.text_input("E-mail", value=u["email"] or "")
            if st.form_submit_button("Enregistrer", type="primary"):
                try:
                    st.session_state["utilisateur"] = auth.modifier_profil(u["id"], nom, email)
                except auth.ErreurAuth as e:
                    st.error(str(e))
                else:
                    st.success("Profil mis à jour.")
                    st.rerun()


def panneau_mot_de_passe():
    u = connexion.utilisateur_courant()
    with st.container(key="panneau_param_mdp"):
        st.markdown(style.titre_panneau("Mot de passe", "8 caractères minimum, avec une lettre et un chiffre"), unsafe_allow_html=True)
        with st.form("form_mdp", clear_on_submit=True):
            ancien = st.text_input("Mot de passe actuel", type="password")
            nouveau = st.text_input("Nouveau mot de passe", type="password")
            confirmation = st.text_input("Confirmer le nouveau mot de passe", type="password")
            envoye = st.form_submit_button("Changer le mot de passe", type="primary")
        if envoye:
            try:
                if nouveau != confirmation:
                    raise auth.ErreurAuth("Les deux mots de passe ne sont pas identiques.")
                auth.changer_mot_de_passe(u["id"], ancien, nouveau)
            except auth.ErreurAuth as e:
                st.error(str(e))
            else:
                st.success("Mot de passe modifié.")


def main():
    st.markdown(style.entete("Mon compte", "Vos informations personnelles et votre mot de passe."), unsafe_allow_html=True)
    gauche, droite = st.columns(2)
    with gauche:
        panneau_profil()
    with droite:
        panneau_mot_de_passe()


if __name__ == "__main__":
    main()