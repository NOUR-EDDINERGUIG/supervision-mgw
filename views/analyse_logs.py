"""Page « Analyse des logs » : détection par règles sur un log AMOS chargé à la main.

Affichée par app.py (python -m streamlit run app.py). Les fonctions simples (compter_statuts,
filtrer, lignes_tableau, lancer_analyse) ne dépendent pas de l'interface et sont testées seules.
"""
import json

import streamlit as st

from sma import style
from sma.detection import GRAVITE_STATUT, ICONE, analyser_log

STATUTS = ["PROBLEM", "WARNING", "UNPARSED", "INFO", "OK"]


# ---------------------------------------------------------------- fonctions simples (sans Streamlit)
def compter_statuts(rapport):
    """Combien de commandes pour chaque statut : {'PROBLEM': 3, 'OK': 12, ...}"""
    return {s: sum(r["statut"] == s for r in rapport["resultats"]) for s in STATUTS}


def filtrer(resultats, statuts_choisis):
    """Garde les statuts choisis, les plus graves en premier."""
    gardes = [r for r in resultats if r["statut"] in statuts_choisis]
    return sorted(gardes, key=lambda r: -GRAVITE_STATUT[r["statut"]])


def lignes_tableau(resultats):
    """Une ligne par commande pour le tableau."""
    return [{"Statut": f"{ICONE[r['statut']]} {r['statut']}", "Commande": r["commande"],
             "Résumé": r["resume"], "Lecture": r["lecture"]} for r in resultats]


@st.cache_data(show_spinner="Analyse en cours...")
def lancer_analyse(texte, avec_llm):
    """Lance l'analyse (le résultat est mémorisé tant que le fichier ne change pas)."""
    llm = None
    if avec_llm:
        from sma.llm import extraire_llm
        llm = extraire_llm
    return analyser_log(texte, llm)


# ---------------------------------------------------------------- affichage
def afficher_bandeau(rapport, nb):
    titre = f"Nœud {rapport['noeud']} : statut global {rapport['statut_global']}"
    if nb["PROBLEM"]:
        st.error(f"{titre}. {nb['PROBLEM']} commande(s) en problème.")
    elif nb["WARNING"] or nb["UNPARSED"]:
        st.warning(titre)
    else:
        st.success(titre)


def afficher_compteurs(nb):
    """Jauge de statuts : la répartition des commandes en un coup d'œil."""
    st.markdown(style.bande_statuts(nb), unsafe_allow_html=True)


def afficher_details(resultats):
    for r in resultats:
        with st.expander(f"{ICONE[r['statut']]}  {r['commande']} : {r['resume']}", expanded=r["statut"] == "PROBLEM"):
            st.caption(f"Lecture : {r['lecture']}")
            if r["preuves"]:
                st.code("\n".join(r["preuves"]), language=None)
            else:
                st.write("Rien à signaler.")


def main():
    st.markdown(style.entete(
        "Analyse des logs",
        "Chargez la session AMOS d'un nœud : les règles de détection classent chaque commande et montrent "
        "les preuves. Pour les diagnostics, ouvrez « Pipeline multi-agents »."), unsafe_allow_html=True)

    with st.container(key="panneau_import"):
        gauche, droite = st.columns([3, 2])
        with gauche:
            fichier = st.file_uploader("Log de la session AMOS (.txt)", type=["txt", "log"], key="log_analyse")
            st.caption("Le log est anonymisé avant l'analyse (utilisateur, IP, e-mails, mots de passe). Il n'est jamais enregistré.")
        with droite:
            avec_llm = st.checkbox("Repli LLM si le format a changé", value=False, key="logs_llm",
                                   help="Utilise Gemini puis Groq (clés dans le fichier .env).")
            statuts_choisis = st.multiselect("Statuts affichés", STATUTS, default=STATUTS, key="logs_statuts")

    if fichier is None:
        st.info("Importez un fichier de log ci-dessus pour lancer l'analyse.")
        return

    texte = fichier.getvalue().decode("utf-8", errors="ignore")
    st.session_state["log_importe"] = {"nom": fichier.name, "texte": texte}      # proposé ensuite par la page Pipeline
    rapport = lancer_analyse(texte, avec_llm)
    if not rapport["resultats"]:
        st.error("Aucune commande reconnue. Le fichier contient-il des lignes comme « NOEUD> altk » ?")
        return

    nb = compter_statuts(rapport)
    afficher_bandeau(rapport, nb)
    afficher_compteurs(nb)
    if nb["UNPARSED"]:
        st.warning(f"{nb['UNPARSED']} commande(s) n'ont pas pu être lues : le format a peut-être changé. "
                   "Activez le repli LLM ci-dessus.")

    resultats = filtrer(rapport["resultats"], statuts_choisis)
    st.markdown(style.zone("Résumé par commande"), unsafe_allow_html=True)
    st.dataframe(lignes_tableau(resultats), hide_index=True)
    st.markdown(style.zone("Détails et preuves"), unsafe_allow_html=True)
    afficher_details(resultats)

    try:
        st.page_link("views/pipeline.py", label="Lancer le pipeline multi-agents sur ce log", icon=":material/hub:")
    except Exception:
        pass
    st.download_button("Télécharger le résultat (JSON)", json.dumps(rapport, ensure_ascii=False, indent=2),
                       file_name="resultat_mgw.json", mime="application/json")


if __name__ == "__main__":
    main()
