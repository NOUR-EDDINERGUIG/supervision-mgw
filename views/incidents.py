"""Page « Incidents » : la liste des anomalies regroupées par les agents, et le détail de l'incident choisi.

Deux panneaux : à gauche la liste filtrable (identifiant, titre, criticité, équipement, date, état du traitement) ;
à droite le détail en cinq onglets : Summary, Timeline, Diagnostics, Recommendations, Sources.
Un incident est un problème (P1, P2...) d'une analyse. Tout vient de l'historique SQLite.
"""
from datetime import date

import streamlit as st

from sma import incidents as inc
from sma import presentation as pr
from sma import style
from sma import validation as v

NOMS_CONFIANCE = {"faible": "Confiance faible", "moyenne": "Confiance moyenne", "forte": "Confiance forte"}
STATUT_VERS_ETAT = {libelle: etat for etat, libelle in inc.STATUTS.items()}


def jour(iso):
    return iso.replace("T", " ")[:16]


def lignes_tableau(liste):
    return [{"Incident": i["id"], "Criticité": style.NOMS_GRAVITE[i["gravite"]], "Titre": i["titre"],
             "Équipement": i["noeud"], "Détecté": jour(i["date"]), "Statut": i["statut"]} for i in liste]


def dates_choisies(valeur):
    """Résultat de st.date_input en mode plage : () | (début,) | (début, fin) -> (début, fin) ou None."""
    debut = valeur[0] if len(valeur) > 0 else None
    fin = valeur[1] if len(valeur) > 1 else None
    return debut, fin


# ============================================================ PANNEAU GAUCHE
def panneau_liste(tous):
    st.markdown(style.titre_panneau("Incidents", f"{len(tous)} au total"), unsafe_allow_html=True)
    recherche = st.text_input("Recherche", placeholder="Titre, nœud, fichier ou identifiant", key="inc_recherche", label_visibility="collapsed")
    c1, c2 = st.columns(2)
    gravites = c1.multiselect("Criticité", list(inc.ORDRE_GRAVITE), format_func=style.NOMS_GRAVITE.get, key="inc_gravites")
    statuts = c2.multiselect("Statut", list(inc.STATUTS.values()), key="inc_statuts")
    periode = st.date_input("Période de détection", value=(), key="inc_dates", format="DD/MM/YYYY")
    debut, fin = dates_choisies(periode if isinstance(periode, (tuple, list)) else (periode,))
    visibles = inc.filtrer(tous, gravites=gravites, etats=[STATUT_VERS_ETAT[s] for s in statuts], debut=debut, fin=fin, recherche=recherche)
    if not visibles:
        st.markdown(style.vide("Aucun incident", "Aucun incident ne correspond aux filtres."), unsafe_allow_html=True)
        return None
    st.caption(f"{len(visibles)} incident(s) affiché(s). Cliquez sur une ligne pour voir le détail.")
    ids = [i["id"] for i in visibles]
    courant = st.session_state.get("incident_sel")
    try:
        evenement = st.dataframe(lignes_tableau(visibles), hide_index=True, on_select="rerun", selection_mode="single-row",
                                 key="inc_table", height=min(560, 38 + 35 * len(visibles)))
        lignes = evenement.selection.rows
        if lignes:
            st.session_state["incident_sel"] = ids[lignes[0]]
    except TypeError:                                   # Streamlit trop ancien pour la sélection de ligne
        st.session_state["incident_sel"] = st.selectbox("Incident", ids, index=ids.index(courant) if courant in ids else 0, key="inc_choix")
    choisi = st.session_state.get("incident_sel")
    if choisi not in ids:
        choisi = st.session_state["incident_sel"] = ids[0]
    return next(i for i in visibles if i["id"] == choisi)


# ============================================================ PANNEAU DROIT
def onglet_summary(incident, c, probleme, diagnostic):
    resultat = c["resultat"]
    etiquettes = [(style.NOMS_GRAVITE[incident["gravite"]], style.TON_GRAVITE[incident["gravite"]]),
                  (incident["statut"], style.TON_ETAT[incident["etat"]])]
    if incident.get("confiance") in style.TON_CONFIANCE:
        etiquettes.append((NOMS_CONFIANCE[incident["confiance"]], style.TON_CONFIANCE[incident["confiance"]]))
    st.markdown(style.badges(etiquettes), unsafe_allow_html=True)
    if resultat is None or probleme is None:
        st.info("Le détail de cette analyse n'a pas été enregistré (analyse antérieure à la mise à jour de l'historique). "
                "Seuls le titre, la criticité et la confiance sont connus.")
        return
    st.markdown(style.etiquette("Résumé"), unsafe_allow_html=True)
    if diagnostic:
        st.markdown(style.cause(diagnostic["cause_probable"]), unsafe_allow_html=True)
    st.markdown(style.etiquette("Ce que montre le log"), unsafe_allow_html=True)
    for f in probleme["faits"]:
        st.write("• " + f)
    if probleme["hypotheses"]:
        st.markdown(style.etiquette("Hypothèses, à vérifier"), unsafe_allow_html=True)
        for h in probleme["hypotheses"]:
            st.write("• " + h)
    st.markdown(style.etiquette("Commandes concernées"), unsafe_allow_html=True)
    st.markdown(style.chips([f"{a['commande']} · {a['statut']}" for a in probleme["anomalies"]]), unsafe_allow_html=True)


def onglet_timeline(incident, c):
    if c["resultat"] is None:
        st.info("Aucune trace enregistrée pour cette analyse.")
        return
    propres = [d for d in c["decisions"] if d["probleme_id"] == incident["probleme_id"]]
    st.caption("Déroulement de l'analyse complète, puis décisions de l'équipe réseau sur cet incident.")
    st.markdown(style.chronologie(pr.chronologie(c["resultat"], c["analyse"], propres)), unsafe_allow_html=True)


def onglet_diagnostics(incident, c, diagnostic):
    if diagnostic is None:
        st.info("Aucun diagnostic enregistré pour cet incident.")
        return
    modification = inc.modifications(c["decisions"]).get(incident["probleme_id"])
    retenu = v.diagnostic_retenu(diagnostic, modification)
    etiquettes = [(NOMS_CONFIANCE[diagnostic["confiance"]], style.TON_CONFIANCE[diagnostic["confiance"]])]
    if not diagnostic["sources"]:
        etiquettes.append(("Non confirmé par la documentation", "attention"))
    st.markdown(style.badges(etiquettes), unsafe_allow_html=True)
    st.markdown(style.etiquette("Cause probable"), unsafe_allow_html=True)
    st.markdown(style.cause(retenu["cause_probable"]), unsafe_allow_html=True)
    if modification:
        st.caption("Version corrigée par l'équipe réseau. Diagnostic d'origine de l'agent 3 :")
        st.write(diagnostic["cause_probable"])
    st.markdown(style.etiquette("Solution proposée, à valider (rien n'est exécuté)"), unsafe_allow_html=True)
    st.markdown(style.liste_actions(retenu["actions"]), unsafe_allow_html=True)
    anciens = inc.diagnostics_refuses(c["decisions"]).get(incident["probleme_id"], [])
    if anciens:
        with st.expander(f"Diagnostics précédents refusés ({len(anciens)})"):
            for a in anciens:
                st.write(a["cause_probable"])
                st.caption(f"Motif du refus : {a['commentaire'] or 'non précisé'}")
    st.session_state["analyse_courante"] = incident["analyse_id"]
    try:
        st.page_link("views/recommandations.py", label="Accepter, modifier ou refuser", icon=":material/fact_check:")
    except Exception:
        pass





def onglet_sources(incident, c, probleme, diagnostic):
    if probleme is None:
        st.info("Aucune source enregistrée pour cet incident.")
        return
    if diagnostic and diagnostic["sources"]:
        st.markdown(style.etiquette("Documents cités par le diagnostic") + style.chips(diagnostic["sources"]), unsafe_allow_html=True)
    elif diagnostic:
        st.warning("Le diagnostic n'est confirmé par aucun document : à vérifier par l'équipe réseau.")
    docs = probleme.get("documentation", [])
    st.markdown(style.etiquette("Extraits de documentation trouvés par l'agent 2"), unsafe_allow_html=True)
    if not docs:
        st.caption("Aucun extrait de documentation pour ce problème.")
    for x in docs:
        page = f" (p.{x['page']})" if x.get("page") else ""
        st.markdown(style.extrait_doc(f"{x['source']}{page}", x["extrait"]), unsafe_allow_html=True)
    for a in probleme["anomalies"]:
        if a["preuves"]:
            st.markdown(style.etiquette(f"Lignes du log : commande {a['commande']}"), unsafe_allow_html=True)
            st.code("\n".join(a["preuves"]), language=None)


def panneau_detail(incident):
    c = inc.charger(incident["analyse_id"])
    probleme, diagnostic = inc.trouver(c["resultat"], incident["probleme_id"])
    st.markdown(style.titre_incident(incident["id"], incident["titre"], incident["noeud"], jour(incident["date"]), incident["fichier"]),
                unsafe_allow_html=True)
    onglets = st.tabs(["Summary", "Timeline", "Diagnostics", "Sources"])
    with onglets[0]:
        onglet_summary(incident, c, probleme, diagnostic)
    with onglets[1]:
        onglet_timeline(incident, c)
    with onglets[2]:
        onglet_diagnostics(incident, c, diagnostic)
    with onglets[3]:
        onglet_sources(incident, c, probleme, diagnostic)


def main():
    tous = inc.depuis_base()
    st.markdown(style.entete("Incidents", "Les anomalies regroupées par l'agent d'analyse, avec leur diagnostic, leurs sources et leur "
                                          "état de validation."), unsafe_allow_html=True)
    if not tous:
        st.markdown(style.vide("Aucun incident", "Lancez le pipeline sur un log qui contient des anomalies."), unsafe_allow_html=True)
        try:
            st.page_link("views/pipeline.py", label="Ouvrir le pipeline", icon=":material/hub:")
        except Exception:
            pass
        return
    gauche, droite = st.columns([2, 3])
    with gauche:
        with st.container(key="panneau_liste_incidents"):
            incident = panneau_liste(tous)
    with droite:
        with st.container(key="panneau_detail_incident"):
            if incident:
                panneau_detail(incident)
            else:
                st.caption("Choisissez un incident dans la liste.")


if __name__ == "__main__":
    main()
