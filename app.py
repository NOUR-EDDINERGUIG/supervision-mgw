"""Point d'entrée de l'application : thème, logo et navigation entre les pages.

Lancer :   python -m streamlit run app.py

Chaque page est un fichier du dossier views/. La navigation est construite à partir de PAGES :
une page dont le fichier n'existe pas encore est simplement absente du menu, ce qui permet
d'ajouter les pages une par une sans rien casser.

    TABLEAU DE BORD  vue_ensemble.py
    ANALYSE          pipeline.py, incidents.py, recommandations.py
    SUIVI            historique.py
    ASSISTANCE       chatbot_ia.py, documents.py (administrateur), aide.py
    COMPTE           compte.py, parametres.py (administrateur)
"""
from pathlib import Path

import streamlit as st

from sma import connexion, formats, style

RACINE = Path(__file__).resolve().parent

st.set_page_config(page_title="Supervision MGW", page_icon="📡", layout="wide",initial_sidebar_state="expanded")
style.appliquer_style(st)
if (RACINE / "assets" / "logo.svg").is_file():
    st.logo(str(RACINE / "assets" / "logo.svg"), size="large")

# (fichier, titre, icône, page d'accueil ?, réservée aux administrateurs ?) par section, dans l'ordre du parcours de travail.
SECTIONS = {
    "TABLEAU DE BORD": [
        ("views/vue_ensemble.py", "Vue d'ensemble", ":material/dashboard:", True, False),
    ],
    "ANALYSE": [
        ("views/pipeline.py", "Nouvelle analyse", ":material/upload_file:", False, False),
        ("views/incidents.py", "Incidents", ":material/crisis_alert:", False, False),
        ("views/recommandations.py", "Validation", ":material/fact_check:", False, False),
    ],
    "SUIVI": [
        ("views/historique.py", "Historique et audit", ":material/history:", False, False),
    ],
    "ASSISTANCE": [
        ("views/chatbot_ia.py", "Assistant documentaire", ":material/forum:", False, False),
        ("views/documents.py", "Base documentaire", ":material/library_books:", False, True),
       
    ],
   
}


def construire_pages(racine=RACINE, sections=SECTIONS, admin=False):
    """{section: [st.Page, ...]} sans les pages dont le fichier n'existe pas, ni celles réservées aux administrateurs si admin=False."""
    pages = {}
    for section, entrees in sections.items():
        liste = [st.Page(chemin, title=titre, icon=icone, default=accueil)
                 for chemin, titre, icone, accueil, reserve in entrees if (racine / chemin).is_file() and (admin or not reserve)]
        if liste:
            pages[section] = liste
    return pages





connexion.exiger_connexion()   # sans compte connecté, rien d'autre ne s'affiche
navigation = st.navigation(construire_pages(admin=formats.est_admin(connexion.utilisateur_courant())))
connexion.bloc_compte()

navigation.run()