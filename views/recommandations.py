"""Page « Recommandations » : validation humaine des diagnostics des agents.

Pour chaque problème : cause probable, niveau de confiance, solution proposée, justification technique et
sources documentaires, puis trois actions : Accepter, Modifier, Refuser. Chaque décision est enregistrée dans
l'historique (SQLite). « Accepter » valide seulement la recommandation dans le cadre du prototype : aucune
commande n'est exécutée sur l'équipement.
"""
import streamlit as st

from sma import incidents, stockage, style
from sma import validation as v
from views import validation_ui as ui

TOUS = "Tous les états"


def libelle_analyse(a):
    fichier = f" · {a['fichier']}" if a.get("fichier") else ""
    return f"#{a['id']} · {a['date'].replace('T', ' ')[:16]} · nœud {a['noeud']}{fichier}"


def analyses_avec_diagnostics():
    return [a for a in stockage.lister_analyses(100) if a["nb_diagnostics"]]


def filtrer_diagnostics(resultat, etat_choisi):
    """Diagnostics de l'analyse dont l'état de validation correspond (TOUS = pas de filtre)."""
    sortie = []
    for d in resultat["etape3"]["diagnostics"]:
        etat = v.etat_probleme(resultat["decisions"], d["probleme_id"])
        if etat_choisi == TOUS or incidents.STATUTS[etat] == etat_choisi:
            sortie.append(d)
    return sortie


def main():
    st.markdown(style.entete(
        "Recommandations",
        "Validation humaine : acceptez, modifiez ou refusez chaque recommandation. Une validation est seulement enregistrée "
        "dans l'historique, aucune commande n'est exécutée sur l'équipement."), unsafe_allow_html=True)

    analyses = analyses_avec_diagnostics()
    if not analyses:
        st.markdown(style.vide("Aucune recommandation", "Lancez le pipeline multi-agents sur un log qui contient des anomalies."),
                    unsafe_allow_html=True)
        try:
            st.page_link("views/pipeline.py", label="Ouvrir le pipeline", icon=":material/hub:")
        except Exception:
            pass
        return

    ids = [a["id"] for a in analyses]
    voulue = st.session_state.get("analyse_courante")
    defaut = ids.index(voulue) if voulue in ids else 0
    c1, c2, _ = st.columns([3, 2, 1])
    libelles = {a["id"]: libelle_analyse(a) for a in analyses}
    aid = c1.selectbox("Analyse", ids, index=defaut, format_func=libelles.get, key="rec_analyse")
    etat_choisi = c2.selectbox("État de validation", [TOUS] + list(incidents.STATUTS.values()), key="rec_etat")
    st.session_state["analyse_courante"] = aid

    c = incidents.charger(aid)
    resultat = c["resultat"]
    if resultat is None or not resultat.get("etape3"):
        st.warning("Le détail de cette analyse n'a pas été enregistré (analyse antérieure à la mise à jour de l'historique). "
                   "Relancez le pipeline sur le même log pour pouvoir valider ses recommandations.")
        return

    ui.afficher_avancement(resultat)
    st.markdown(style.zone("Recommandations"), unsafe_allow_html=True)
    diagnostics = filtrer_diagnostics(resultat, etat_choisi)
    if not diagnostics:
        st.info("Aucune recommandation dans cet état.")
    for diagnostic in diagnostics:
        ui.afficher_carte(aid, resultat, diagnostic, c["decisions"])
    ui.afficher_export(resultat, c["decisions"])


if __name__ == "__main__":
    main()
