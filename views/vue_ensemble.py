"""Page « Vue d'ensemble » : le tableau de bord.

Tout vient de l'historique SQLite (sma/stockage.py), alimenté par la page « Pipeline multi-agents ».
Quatre zones, de haut en bas : indicateurs, dernière analyse et agents, tendances, dernières décisions.
"""
from datetime import datetime

import streamlit as st

from sma import incidents as inc
from sma import presentation as pr
from sma import stockage, style

ORDRE_GRAVITE = {"critique": 0, "majeure": 1, "mineure": 2, "info": 3}
COULEURS_DECISION = {"accepte": style.COULEUR_TON["ok"], "modifie": style.COULEUR_TON["marque"],
                     "refuse": style.COULEUR_TON["danger"]}


# ---------------------------------------------------------------- fonctions simples (sans Streamlit)
def date_courte(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m %H:%M")


def date_longue(iso):
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y à %H:%M")


def etat_source(libelle):
    """Libellé enregistré pour un agent -> (texte du badge, ton)."""
    texte = (libelle or "").lower()
    if texte.startswith("llm"):
        return "LLM", "ok"
    if "règles" in texte or "regles" in texte:
        return "Règles seules", "attention"
    return "Non appelé", "neutre"


def decisions_en_vigueur(decisions):
    """Dernière décision par problème (la liste arrive des plus récentes aux plus anciennes)."""
    vues = {}
    for d in decisions:
        vues.setdefault(d["probleme_id"], d)
    return vues


def avancement(analyse, decisions):
    """(validés, total) pour une analyse : accepté ou modifié compte, un refus attend un nouveau diagnostic."""
    vigueur = decisions_en_vigueur(decisions)
    valides = sum(d["decision"] in ("accepte", "modifie") for d in vigueur.values())
    return valides, analyse["nb_diagnostics"]


def lignes_decisions(decisions):
    return [{"Date": date_courte(d["date"]), "Nœud": d.get("noeud") or "", "Problème": f"{d['probleme_id']} : {d['titre']}",
             "Décision": style.NOMS_DECISION.get(d["decision"], d["decision"]), "Commentaire": d["commentaire"] or ""}
            for d in decisions]


def lien(page, libelle, icone):
    """Lien vers une autre page ; sans effet si la page n'est pas déclarée (page lancée seule)."""
    try:
        st.page_link(page, label=libelle, icon=icone)
    except Exception:
        pass


# ---------------------------------------------------------------- graphiques (Plotly, repli HTML si absent)
def tracer(nom_figure, *args, repli=None, cle=None):
    """Affiche sma.graphiques.<nom_figure>(*args) ; sans Plotly, appelle `repli()` (version HTML)."""
    try:
        from sma import graphiques
        figure = getattr(graphiques, nom_figure)(*args)
    except ImportError:
        if repli:
            repli()
        else:
            st.caption("Plotly n'est pas installé : pip install plotly")
        return
    st.plotly_chart(figure, width="stretch", key=cle, config={"displayModeBar": False})

# ---------------------------------------------------------------- affichage
def afficher_indicateurs(analyses, incidents, stats):
    """Les 4 indicateurs : fichiers analysés, anomalies, diagnostics, recommandations en attente de validation."""
    anomalies = sum(inc.nb_anomalies(a["statuts"]) for a in analyses)
    problemes = sum(a["nb_problemes"] for a in analyses)
    diagnostics = sum(a["nb_diagnostics"] for a in analyses)
    en_attente = inc.en_attente_de_validation(incidents)
    cartes = [
        style.kpi(stats["nb_analyses"], "Fichiers analysés", f"Dernier nœud : {analyses[0]['noeud']}", "marque"),
        style.kpi(anomalies, "Anomalies détectées", f"regroupées en {problemes} problème(s)", "danger" if anomalies else "ok"),
        style.kpi(diagnostics, "Diagnostics générés", f"{stats['nb_decisions']} décision(s) de l'équipe réseau", "info"),
        style.kpi(en_attente, "Recommandations à valider", f"{len(incidents) - en_attente} traitée(s) sur {len(incidents)}",
                  "attention" if en_attente else "ok"),
    ]
    for colonne, carte in zip(st.columns(4), cartes):
        colonne.markdown(carte, unsafe_allow_html=True)


def afficher_derniere_analyse(derniere, decisions):
    ton, libelle = style.STATUTS.get(derniere["statut_global"], ("neutre", derniere["statut_global"]))
    with st.container(key="panneau_derniere"):
        fichier = f", {derniere['fichier']}" if derniere.get("fichier") else ""
        st.markdown(style.titre_panneau(f"Dernière analyse : nœud {derniere['noeud']}",
                                        f"{date_longue(derniere['date'])}, {derniere['nb_commandes']} commandes lues{fichier}"),
                    unsafe_allow_html=True)
        st.markdown(style.badge(f"Statut global : {libelle}", ton), unsafe_allow_html=True)
        st.markdown(style.bande_statuts(derniere["statuts"]), unsafe_allow_html=True)
        st.markdown(style.etiquette("Problèmes à traiter"), unsafe_allow_html=True)
        problemes = sorted(derniere["problemes"], key=lambda p: ORDRE_GRAVITE.get(p["gravite"], 9))
        if not problemes:
            st.markdown(style.vide("Aucun problème", "Cette analyse n'a produit aucun diagnostic."), unsafe_allow_html=True)
        for p in problemes[:6]:
            st.markdown(style.ligne_probleme(p["id"], p["titre"], p["gravite"], p["confiance"]), unsafe_allow_html=True)
        if len(problemes) > 6:
            st.caption(f"{len(problemes) - 6} autre(s) problème(s) dans le pipeline.")
        lien("views/incidents.py", "Ouvrir les incidents", ":material/crisis_alert:")


def afficher_agents(derniere):
    """État des 3 agents lors de la dernière analyse, d'après le résultat enregistré (statut, mode, durée)."""
    resultat = stockage.charger_resultat(derniere["id"])
    with st.container(key="panneau_agents"):
        st.markdown(style.titre_panneau("Agents", "Ce qu'ils ont fait lors de la dernière analyse"), unsafe_allow_html=True)
        if resultat is None:                              # analyse enregistrée avant l'historique détaillé
            texte2, ton2 = etat_source(derniere["source_agent2"])
            texte3, ton3 = etat_source(derniere["source_agent3"])
            html = (style.ligne_agent("1", "Superviseur", "Lit le log et choisit la suite du workflow", "ok", "Actif")
                    + style.ligne_agent("2", "Agent d'analyse", f"Documentation : {derniere['rag'] or 'non appelé'}", ton2, texte2)
                    + style.ligne_agent("3", "Agent de diagnostic", "Cause probable, actions, sources", ton3, texte3))
        else:
            html = ""
            for a in pr.statuts_agents(resultat):
                duree = f" · {pr.duree_texte(a['duree_s'])}" if a["duree_s"] is not None else ""
                html += style.ligne_agent(a["numero"], a["nom"], a["resume"] + duree, a["ton"], a["mode"] or a["libelle_statut"])
        st.markdown(html, unsafe_allow_html=True)
        lien("views/pipeline.py", "Ouvrir le pipeline", ":material/hub:")


def afficher_gravite(incidents):
    with st.container(key="panneau_gravite"):
        st.markdown(style.titre_panneau("Répartition par criticité", "Incidents de toutes les analyses"), unsafe_allow_html=True)
        compte = inc.compter_par_gravite(incidents)
        if not any(compte.values()):
            st.markdown(style.vide("Aucun incident", "Aucune anomalie n'a été regroupée en problème."), unsafe_allow_html=True)
            return
        tracer("repartition_gravite", compte, cle="g_gravite", repli=lambda: st.markdown(style.barres(
            [(style.NOMS_GRAVITE[g], n, style.COULEUR_TON[style.TON_GRAVITE[g]]) for g, n in compte.items()]), unsafe_allow_html=True))


def afficher_tendance(analyses):
    with st.container(key="panneau_tendance"):
        st.markdown(style.titre_panneau("Problèmes par analyse", "Les 8 dernières analyses, par gravité"), unsafe_allow_html=True)
        recentes = list(reversed(analyses[:8]))

        def repli():
            st.markdown(style.barres_empilees([(date_courte(a["date"]), a["gravites"]) for a in recentes]), unsafe_allow_html=True)
        tracer("analyses_dans_le_temps", analyses[:8], cle="g_temps", repli=repli)


def afficher_repartition(stats):
    rep = stats["repartition"]
    with st.container(key="panneau_decisions"):
        st.markdown(style.titre_panneau("Décisions de l'équipe réseau", "Sur toutes les analyses"), unsafe_allow_html=True)
        if not stats["nb_decisions"]:
            st.markdown(style.vide("Aucune décision", "Acceptez, modifiez ou refusez une recommandation dans « Recommandations »."),
                        unsafe_allow_html=True)
            return
        tracer("repartition_decisions", rep, cle="g_decisions", repli=lambda: st.markdown(style.barres(
            [(style.NOMS_DECISION[k], rep[k], COULEURS_DECISION[k]) for k in ("accepte", "modifie", "refuse")]), unsafe_allow_html=True))
        st.caption("Un refus relance l'agent de diagnostic pour ce problème, avec le commentaire de l'équipe.")


def afficher_vide():
    st.markdown(style.vide("Aucune analyse enregistrée",
                           "Lancez le pipeline sur un log : le tableau de bord se remplit tout seul."),
                unsafe_allow_html=True)
    lien("views/pipeline.py", "Lancer une première analyse", ":material/hub:")


def main():
    analyses = stockage.lister_analyses(200)
    derniere = analyses[0] if analyses else None
    droite = f"Dernière analyse : {date_longue(derniere['date'])}" if derniere else "Aucune analyse pour l'instant"
    st.markdown(style.entete("Vue d'ensemble", "L'état du dernier nœud analysé, le travail des agents et les décisions "
                                                "de l'équipe réseau. Tous les chiffres viennent de l'historique réel.", droite),
                unsafe_allow_html=True)
    if not derniere:
        afficher_vide()
        return
    stats = stockage.statistiques()
    incidents = inc.depuis_base()
    decisions = stockage.lister_decisions(limite=500, analyse_id=derniere["id"])

    afficher_indicateurs(analyses, incidents, stats)
    st.markdown(style.zone("Dernière analyse"), unsafe_allow_html=True)
    gauche, droite_col = st.columns([3, 2])
    with gauche:
        afficher_derniere_analyse(derniere, decisions)
    with droite_col:
        afficher_agents(derniere)
    st.markdown(style.zone("Criticité et tendances"), unsafe_allow_html=True)
    c1, c2, c3 = st.columns([2, 3, 2])
    with c1:
        afficher_gravite(incidents)
    with c2:
        afficher_tendance(analyses)
    with c3:
        afficher_repartition(stats)
    


if __name__ == "__main__":
    main()
