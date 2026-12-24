"""Page « Historique » : toutes les analyses et toutes les décisions de l'équipe réseau.

Les données viennent de data/historique.db (sma/stockage.py). Deux onglets : décisions et analyses.
"""
import csv
import io
import json
from datetime import datetime

import streamlit as st

from sma import incidents as inc
from sma import stockage, style

TOUTES = "Toutes"


# ---------------------------------------------------------------- fonctions simples (sans Streamlit)
def date_longue(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")


def _jour(iso):
    return datetime.fromisoformat(iso).date()


def filtrer_periode(lignes, debut=None, fin=None):
    """Garde les lignes (analyses ou décisions) dont la date est dans la période (bornes incluses, facultatives)."""
    return [x for x in lignes if (debut is None or _jour(x["date"]) >= debut) and (fin is None or _jour(x["date"]) <= fin)]


def contient(texte, *champs):
    """Vrai si le texte cherché (insensible à la casse) figure dans un des champs ; texte vide = tout garder."""
    t = (texte or "").strip().lower()
    return not t or any(t in str(c or "").lower() for c in champs)


def filtrer_decisions(decisions, decision=TOUTES, noeud=TOUTES, recherche="", debut=None, fin=None):
    """Garde la décision (« Accepté », « Modifié », « Refusé »), le nœud, le texte cherché et la période choisis."""
    gardees = filtrer_periode(decisions, debut, fin)
    gardees = [d for d in gardees if contient(recherche, d["titre"], d["probleme_id"], d["commentaire"], d["cause"], d.get("noeud"))]
    if decision != TOUTES:
        cle = next((k for k, v in style.NOMS_DECISION.items() if v == decision), decision)
        gardees = [d for d in gardees if d["decision"] == cle]
    if noeud != TOUTES:
        gardees = [d for d in gardees if d.get("noeud") == noeud]
    return gardees


def lignes_decisions(decisions):
    return [{"Date": date_longue(d["date"]), "Nœud": d.get("noeud") or "", "Problème": d["probleme_id"],
             "Titre": d["titre"], "Gravité": style.NOMS_GRAVITE.get(d["gravite"], d["gravite"]),
             "Décision": style.NOMS_DECISION.get(d["decision"], d["decision"]), "Commentaire": d["commentaire"] or "",
             "Cause retenue": d["cause"] or "", "Actions retenues": " | ".join(d["actions"])} for d in decisions]


def filtrer_analyses(analyses, recherche="", debut=None, fin=None):
    gardees = filtrer_periode(analyses, debut, fin)
    return [a for a in gardees if contient(recherche, a["noeud"], a.get("fichier"), " ".join(p["titre"] for p in a["problemes"]))]


def periode(valeur):
    """Plage de st.date_input -> (début, fin) ; () ou une seule date -> bornes absentes."""
    valeur = tuple(valeur) if isinstance(valeur, (tuple, list)) else (valeur,)
    return (valeur[0] if len(valeur) > 0 else None), (valeur[1] if len(valeur) > 1 else None)


def lignes_analyses(analyses):
    return [{"Date": date_longue(a["date"]), "Fichier": a.get("fichier") or "non enregistré", "Nœud": a["noeud"],
             "Anomalies": inc.nb_anomalies(a["statuts"]), "Statut": style.STATUTS.get(a["statut_global"], ("", a["statut_global"]))[1],
             "Commandes": a["nb_commandes"], "Problèmes": a["nb_problemes"], "Diagnostics": a["nb_diagnostics"],
             "Agent 2": a["source_agent2"], "Agent 3": a["source_agent3"], "Documentation": a["rag"],
             "Durée (s)": a["duree_s"]} for a in analyses]


def en_csv(lignes):
    """Texte CSV (séparateur « ; » et BOM, pour que Excel affiche bien les accents)."""
    if not lignes:
        return ""
    sortie = io.StringIO()
    ecrivain = csv.DictWriter(sortie, fieldnames=list(lignes[0]), delimiter=";")
    ecrivain.writeheader()
    ecrivain.writerows(lignes)
    return "\ufeff" + sortie.getvalue()


# ---------------------------------------------------------------- affichage
def onglet_decisions():
    toutes = stockage.lister_decisions(limite=1000)
    if not toutes:
        st.markdown(style.vide("Aucune décision enregistrée",
                               "Elles apparaissent ici dès que l'équipe accepte, modifie ou refuse un diagnostic."),
                    unsafe_allow_html=True)
        return
    noeuds = sorted({d["noeud"] for d in toutes if d.get("noeud")})
    c1, c2, c3, c4 = st.columns([1, 1, 2, 2])
    decision = c1.selectbox("Décision", [TOUTES] + list(style.NOMS_DECISION.values()))
    noeud = c2.selectbox("Nœud", [TOUTES] + noeuds)
    recherche = c3.text_input("Recherche", placeholder="Titre, cause, commentaire…", key="histo_rech_dec")
    debut, fin = periode(c4.date_input("Période", value=(), key="histo_per_dec", format="DD/MM/YYYY"))
    gardees = filtrer_decisions(toutes, decision, noeud, recherche, debut, fin)
    st.caption(f"{len(gardees)} décision(s) affichée(s) sur {len(toutes)}.")
    lignes = lignes_decisions(gardees)
    st.dataframe(lignes, hide_index=True)
    if lignes:
        b1, b2, _ = st.columns([1, 1, 2])
        b1.download_button("Télécharger en CSV", en_csv(lignes), file_name="decisions_equipe_reseau.csv", mime="text/csv")
        b2.download_button("Télécharger en JSON", json.dumps(gardees, ensure_ascii=False, indent=2),
                           file_name="decisions_equipe_reseau.json", mime="application/json")





def onglet_analyses():
    analyses = stockage.lister_analyses(limite=200)
    if not analyses:
        st.markdown(style.vide("Aucune analyse enregistrée", "Lancez le pipeline sur un log pour en créer une."),
                    unsafe_allow_html=True)
        return
    c1, c2 = st.columns([2, 2])
    recherche = c1.text_input("Recherche", placeholder="Fichier, nœud ou titre d'un problème…", key="histo_rech_ana")
    debut, fin = periode(c2.date_input("Période", value=(), key="histo_per_ana", format="DD/MM/YYYY"))
    gardees = filtrer_analyses(analyses, recherche, debut, fin)
    st.caption(f"{len(gardees)} analyse(s) affichée(s) sur {len(analyses)}, les plus récentes d'abord.")
    st.dataframe(lignes_analyses(gardees), hide_index=True)
    try:
        st.page_link("views/incidents.py", label="Voir le détail des problèmes d'une analyse", icon=":material/crisis_alert:")
    except Exception:
        pass

def gestion():
    with st.expander("Gérer l'historique"):
        st.write("L'historique est stocké dans le fichier data/historique.db. Le log brut n'y est jamais enregistré.")
        confirme = st.checkbox("Je veux effacer toutes les analyses et toutes les décisions")
        if st.button("Effacer l'historique", disabled=not confirme):
            stockage.effacer_historique()
            st.success("Historique effacé.")
            st.rerun()


def main():
    st.markdown(style.entete("Historique", "Les analyses réalisées et les décisions prises par l'équipe réseau, "
                                           "conservées d'une session à l'autre."), unsafe_allow_html=True)
    stats = stockage.statistiques()
    st.markdown(style.badges([(f"{stats['nb_analyses']} analyse(s)", "marque"), (f"{stats['nb_decisions']} décision(s)", "neutre")]),
                unsafe_allow_html=True)
    tab_decisions, tab_analyses = st.tabs(["Décisions", "Analyses"])
    with tab_decisions:
        onglet_decisions()
    with tab_analyses:
        onglet_analyses()
    gestion()


if __name__ == "__main__":
    main()
