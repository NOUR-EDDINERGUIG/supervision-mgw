"""Page « Aide » : le parcours en 4 étapes et le vocabulaire utilisé dans l'application."""
import streamlit as st

from sma import style

ETAPES = [
    ("1", "Lancer une analyse", "Dans « Nouvelle analyse », importez le log de la session AMOS. Il est anonymisé avant tout traitement."),
    ("2", "Consulter les incidents", "Dans « Incidents », chaque incident regroupe des anomalies liées, avec sa cause probable et ses sources."),
    ("3", "Valider", "Dans « Validation », acceptez, modifiez ou refusez chaque recommandation. Aucune commande n'est exécutée sur les équipements."),
    ("4", "Retrouver et justifier", "Dans « Historique et audit », toutes les analyses et décisions sont conservées avec leur date."),
]
VOCABULAIRE = [
    ("Anomalie", "Une commande du log dont le résultat est anormal (erreur, valeur hors seuil, alarme)."),
    ("Incident", "Un groupe d'anomalies qui ont probablement la même cause. Identifiant du type INC-0008-02."),
    ("Diagnostic", "La cause probable d'un incident, avec un niveau de confiance et les documents qui l'appuient."),
    ("Recommandation", "Les actions proposées pour traiter l'incident. Elles doivent être validées par l'équipe réseau."),
    ("Confiance", "Faible, moyenne ou forte : plus elle est forte, plus le diagnostic est confirmé par la documentation."),
]


def main():
    st.markdown(style.entete("Aide", "Le parcours type et le vocabulaire de l'application."), unsafe_allow_html=True)
    st.markdown(style.zone("Le parcours en 4 étapes"), unsafe_allow_html=True)
    for colonne, (n, titre, texte) in zip(st.columns(4), ETAPES):
        colonne.markdown(style.kpi(n, titre, texte, "marque"), unsafe_allow_html=True)
    st.markdown(style.zone("Vocabulaire"), unsafe_allow_html=True)
    st.markdown("Anomalie → Incident → Diagnostic → Recommandation")
    st.dataframe([{"Terme": t, "Signification": d} for t, d in VOCABULAIRE], hide_index=True, use_container_width=True)


if __name__ == "__main__":
    main()