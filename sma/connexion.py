"""Écrans d'authentification (Streamlit) : connexion, création du premier compte, bloc « compte » du menu.

Usage dans app.py, avant la navigation :
    from sma import connexion
    connexion.exiger_connexion()      # affiche la page de connexion et arrête le script si personne n'est connecté
    connexion.bloc_compte()           # nom + bouton « Se déconnecter » dans le menu
"""
import time

import streamlit as st

from . import auth, style

MAX_ESSAIS = 5       # échecs consécutifs avant une pause
PAUSE_S = 30


def utilisateur_courant():
    return st.session_state.get("utilisateur")


def _ouvrir_session(utilisateur):
    st.session_state["utilisateur"] = utilisateur
    st.session_state.pop("essais_connexion", None)
    st.session_state.pop("bloque_jusqua", None)
    st.rerun()


def deconnecter():
    st.session_state.clear()


def _formulaire_connexion():
    restant = st.session_state.get("bloque_jusqua", 0) - time.time()
    if restant > 0:
        st.error(f"Trop de tentatives. Réessayez dans {int(restant) + 1} s.")
        return
    with st.form("form_connexion"):
        identifiant = st.text_input("Identifiant", key="login_id")
        mot_de_passe = st.text_input("Mot de passe", type="password", key="login_mdp")
        envoye = st.form_submit_button("Se connecter", type="primary", use_container_width=True)
    if envoye:
        utilisateur = auth.verifier(identifiant, mot_de_passe)
        if utilisateur:
            _ouvrir_session(utilisateur)
        essais = st.session_state.get("essais_connexion", 0) + 1
        st.session_state["essais_connexion"] = essais
        if essais >= MAX_ESSAIS:
            st.session_state["bloque_jusqua"] = time.time() + PAUSE_S
            st.session_state["essais_connexion"] = 0
        st.error("Identifiant ou mot de passe incorrect.")


def _formulaire_premier_compte():
    st.info("Aucun compte n'existe encore. Créez le compte administrateur.")
    with st.form("form_premier_compte"):
        nom = st.text_input("Nom complet")
        identifiant = st.text_input("Identifiant", help="Minuscules, chiffres, point, tiret : 3 à 30 caractères.")
        email = st.text_input("E-mail (facultatif)")
        mdp = st.text_input("Mot de passe", type="password", help="8 caractères minimum, avec une lettre et un chiffre.")
        confirmation = st.text_input("Confirmer le mot de passe", type="password")
        envoye = st.form_submit_button("Créer le compte", type="primary", use_container_width=True)
    if envoye:
        try:
            if mdp != confirmation:
                raise auth.ErreurAuth("Les deux mots de passe ne sont pas identiques.")
            utilisateur = auth.creer_utilisateur(identifiant, nom, mdp, email, role="admin")
        except auth.ErreurAuth as e:
            st.error(str(e))
            return
        _ouvrir_session(utilisateur)



import base64
from pathlib import Path


def _charger_image_fond(chemin="assets/Picture1.png"):
    p = Path(chemin)
    if p.exists():
        b64 = base64.b64encode(p.read_bytes()).decode()
        mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
        return f'url("data:{mime};base64,{b64}")'
    return None


def exiger_connexion():
    """Renvoie l'utilisateur connecté ; sinon affiche la carte de connexion centrée."""
    utilisateur = utilisateur_courant()
    if utilisateur:
        return utilisateur

    img_url = _charger_image_fond("assets/Picture1.png")
    if img_url:
        bg_css = f"linear-gradient(rgba(6, 15, 28, 0.52), rgba(6, 15, 28, 0.62)), {img_url}"
    else:
        bg_css = "linear-gradient(135deg, #060f1c 0%, #0a192f 100%)"

    st.markdown(f"""
    <style>
    /* 1. Masquer sidebar, header et marges Streamlit */
    [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
    [data-testid="stExpandSidebarButton"], [data-testid="stHeader"],
    [data-testid="stDecoration"], [data-testid="stToolbar"] {{
        display: none !important;
    }}
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        margin: 0 !important;
        padding: 0 !important;
        overflow-x: hidden !important;
    }}

    /* 2. Arrière-plan Picture1.png légèrement assombri pour un contraste parfait */
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        background-color: #07111E !important;
        background-image: {bg_css} !important;
        background-size: cover !important;
        background-position: center !important;
        background-repeat: no-repeat !important;
        min-height: 100vh !important;
    }}

    /* 3. Centrage vertical et horizontal parfait */
    [data-testid="stMainBlockContainer"],
    [data-testid="stAppViewBlockContainer"] {{
        max-width: 100% !important;
        min-height: 100vh !important;
        display: flex !important;
        flex-direction: column !important;
        justify-content: center !important;
        align-items: center !important;
        padding: 1.5rem !important;
        margin: 0 auto !important;
    }}

    /* 4. Carte vitrée transparente harmonisée avec les reflets de l'image */
    .st-key-login_panneau {{
        width: 100% !important;
        max-width: 430px !important;
        margin: auto !important;
        background: linear-gradient(145deg, rgba(10, 22, 38, 0.58) 0%, rgba(18, 28, 44, 0.48) 100%) !important;
        backdrop-filter: blur(18px) saturate(140%) !important;
        -webkit-backdrop-filter: blur(18px) saturate(140%) !important;
        border: 1px solid rgba(255, 255, 255, 0.16) !important;
        border-top: 1px solid rgba(251, 146, 60, 0.38) !important;
        border-bottom: 1px solid rgba(56, 189, 248, 0.25) !important;
        border-radius: 20px !important;
        padding: 2.4rem 2.2rem 1.9rem 2.2rem !important;
        box-shadow: 0 28px 60px rgba(0, 0, 0, 0.65), inset 0 1px 0 rgba(255, 255, 255, 0.15) !important;
    }}

    /* En-tête parfaitement centré */
    .mgw-center-header {{
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
        margin-bottom: 1.6rem;
    }}
    .mgw-pill {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        padding: 0.35rem 1.1rem;
        border-radius: 999px;
        background: linear-gradient(135deg, #0284C7 0%, #EA580C 100%);
        color: #FFFFFF;
        font-weight: 800;
        font-size: 0.85rem;
        letter-spacing: 0.08em;
        margin-bottom: 0.9rem;
        border: 1px solid rgba(255, 255, 255, 0.22);
    }}
    .st-key-login_panneau h2 {{
        width: 100% !important;
        color: #FFFFFF !important;
        text-align: center !important;
        font-size: 1.8rem !important;
        font-weight: 700 !important;
        margin: 0 !important;
        padding: 0 !important;
    }}
    .mgw-sub-center {{
        color: #CBD5E1;
        font-size: 0.86rem;
        margin: 0.4rem 0 0 0;
        text-align: center;
    }}
    .st-key-login_panneau label, .st-key-login_panneau p {{
        color: #E2E8F0 !important;
        font-size: 0.9rem !important;
    }}

    /* Supprimer la bordure interne du st.form */
    .st-key-login_panneau [data-testid="stForm"] {{
        border: none !important;
        padding: 0 !important;
        background: transparent !important;
        box-shadow: none !important;
    }}

    /* 5. Champs de saisie blancs nets avec focus ambre/cyan */
    .st-key-login_panneau [data-baseweb="input"],
    .st-key-login_panneau [data-baseweb="base-input"],
    .st-key-login_panneau [data-baseweb="input"] > div {{
        background-color: rgba(255, 255, 255, 0.96) !important;
        border-color: rgba(255, 255, 255, 0.3) !important;
        border-radius: 9px !important;
    }}
    .st-key-login_panneau input {{
        background-color: transparent !important;
        color: #0F172A !important;
        padding: 0.68rem 0.95rem !important;
    }}
    .st-key-login_panneau [data-baseweb="input"]:focus-within {{
        border-color: #F97316 !important;
        box-shadow: 0 0 0 3px rgba(249, 115, 22, 0.28) !important;
    }}

    /* Icône œil du mot de passe */
    .st-key-login_panneau [data-baseweb="input"] button {{
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        color: #475569 !important;
        margin-top: 0 !important;
    }}

    /* 6. Bouton "Se connecter" net, solide et assorti aux tons de l'image */
    .st-key-login_panneau button[kind="primaryFormSubmit"] {{
        background: linear-gradient(135deg, #0369A1 0%, #1D4ED8 60%, #C2410C 135%) !important;
        opacity: 1 !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(255, 255, 255, 0.18) !important;
        border-radius: 9px !important;
        font-weight: 600 !important;
        font-size: 1rem !important;
        padding: 0.7rem 1rem !important;
        margin-top: 0.85rem !important;
        box-shadow: none !important;
        transition: filter 0.15s ease !important;
    }}
    .st-key-login_panneau button[kind="primaryFormSubmit"] * {{
        color: #FFFFFF !important;
        opacity: 1 !important;
    }}
    .st-key-login_panneau button[kind="primaryFormSubmit"]:hover {{
        filter: brightness(1.1) !important;
    }}

    /* 7. Alertes d'erreur (st.error) adaptées au thème sombre */
    .st-key-login_panneau [data-testid="stAlert"] {{
        background-color: rgba(127, 29, 29, 0.45) !important;
        backdrop-filter: blur(10px) !important;
        border: 1px solid rgba(248, 113, 113, 0.45) !important;
        border-left: 4px solid #EF4444 !important;
        border-radius: 10px !important;
        padding: 0.75rem 1rem !important;
        margin-top: 0.9rem !important;
        box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25) !important;
    }}
    .st-key-login_panneau [data-testid="stAlert"] > div {{
        background: transparent !important;
        border: none !important;
        padding: 0 !important;
    }}
    .st-key-login_panneau [data-testid="stAlert"] p,
    .st-key-login_panneau [data-testid="stAlert"] span {{
        color: #FECACA !important;
        font-weight: 500 !important;
        font-size: 0.88rem !important;
        margin: 0 !important;
    }}
    .st-key-login_panneau [data-testid="stAlert"] svg {{
        fill: #F87171 !important;
        color: #F87171 !important;
    }}

    /* 8. Pied de carte */
    .mgw-footer-note {{
        text-align: center;
        font-size: 0.77rem;
        color: #94A3B8;
        border-top: 1px solid rgba(255, 255, 255, 0.12);
        margin-top: 1.8rem;
        padding-top: 1rem;
    }}
    </style>
    """, unsafe_allow_html=True)

    with st.container(key="login_panneau"):
        titre = "Créer le compte admin" if auth.nombre_utilisateurs() == 0 else "Se connecter"
        st.markdown(f"""
        <div class="mgw-center-header">
            <div class="mgw-pill">MGW</div>
            <h2>{titre}</h2>
            <p class="mgw-sub-center">Supervision MGW · Diagnostic multi-agents AMOS</p>
        </div>
        """, unsafe_allow_html=True)

        if auth.nombre_utilisateurs() == 0:
            _formulaire_premier_compte()
        else:
            _formulaire_connexion()

        st.markdown("""
        <div class="mgw-footer-note">
            Plateforme de supervision réseau MGW · Accès réservé aux équipes techniques
        </div>
        """, unsafe_allow_html=True)

    st.stop()
def bloc_compte():
    """Dans le menu : qui est connecté, et le bouton de déconnexion."""
    u = utilisateur_courant()
    if not u:
        return
    with st.sidebar.container(key="compte"):
        st.markdown(style.carte_compte(u["nom"], auth.ROLES.get(u["role"], u["role"])), unsafe_allow_html=True)
        if st.button("Se déconnecter", key="deconnexion", icon=":material/logout:", use_container_width=True):
            deconnecter()
            st.rerun()