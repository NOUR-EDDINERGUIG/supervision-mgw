"""Composants Streamlit de la validation humaine, partagés par les pages Recommandations et Pipeline.

Tout est lu dans l'historique SQLite et réécrit dedans : on peut donc valider une analyse ancienne, après un
redémarrage. Accepter, modifier ou refuser n'exécute AUCUNE commande : on enregistre seulement la décision de
l'équipe réseau (prototype). Un refus relance l'agent de diagnostic pour ce seul problème.
"""
import json

import streamlit as st

from sma import incidents, stockage, style
from sma import validation as v
from sma.agents.superviseur import relancer_apres_refus

NOMS_CONFIANCE = {"faible": "Confiance faible", "moyenne": "Confiance moyenne", "forte": "Confiance forte"}
COULEURS_VALIDATION = {v.ACCEPTE: style.COULEUR_TON["ok"], v.MODIFIE: style.COULEUR_TON["marque"],
                       v.RELANCE: style.COULEUR_TON["attention"], v.EN_ATTENTE: style.COULEUR_TON["neutre"]}


def llm_desactive(consigne, message):
    """LLM « éteint » : les agents lèvent l'erreur et passent en mode règles seulement."""
    raise RuntimeError("LLM désactivé dans l'interface")


def llm_pour_relance():
    """None = chaîne Gemini puis Groq ; sinon le faux LLM qui échoue (réglage « Utiliser le LLM » décoché)."""
    return None if st.session_state.get("utiliser_llm", True) else llm_desactive


def _erreurs():
    return st.session_state.setdefault("rec_erreurs", {})


def _etat(aid, pid):
    c = incidents.charger(aid)
    resultat = c["resultat"]
    probleme, diagnostic = incidents.trouver(resultat, pid)
    return c, resultat, probleme, diagnostic


def _enregistrer(aid, pid, decision, commentaire, retenu, probleme):
    stockage.enregistrer_decision(aid, pid, retenu["titre"], probleme["gravite"], decision, commentaire, retenu)


# ============================================================ ACTIONS (boutons)
def cb_accepter(aid, pid):
    _, _, probleme, diagnostic = _etat(aid, pid)
    _enregistrer(aid, pid, "accepte", st.session_state.get(f"com_{aid}_{pid}", "").strip(), diagnostic, probleme)
    _erreurs().pop((aid, pid), None)


def cb_modifier(aid, pid):
    cause = st.session_state.get(f"cause_{aid}_{pid}", "").strip()
    actions = v.parse_actions(st.session_state.get(f"actions_{aid}_{pid}", ""))
    if not cause or not actions:
        _erreurs()[(aid, pid)] = "Pour modifier, renseignez la cause et au moins une action."
        return
    _, _, probleme, diagnostic = _etat(aid, pid)
    retenu = v.diagnostic_retenu(diagnostic, {"cause_probable": cause, "actions": actions})
    _enregistrer(aid, pid, "modifie", st.session_state.get(f"com_{aid}_{pid}", "").strip(), retenu, probleme)
    _erreurs().pop((aid, pid), None)


def cb_refuser(aid, pid):
    commentaire = st.session_state.get(f"com_{aid}_{pid}", "").strip()
    if not commentaire:
        _erreurs()[(aid, pid)] = "Pour refuser, expliquez pourquoi dans le commentaire : il guide la relance de l'agent 3."
        return
    c, resultat, probleme, diagnostic = _etat(aid, pid)
    _enregistrer(aid, pid, "refuse", commentaire, diagnostic, probleme)        # on garde l'ancien diagnostic dans l'historique
    nouveau = relancer_apres_refus(resultat, pid, commentaire, llm_pour_relance())
    nouveau["decisions"] = []
    stockage.mettre_a_jour_resultat(aid, nouveau)
    _erreurs().pop((aid, pid), None)
    for cle in (f"cause_{aid}_{pid}", f"actions_{aid}_{pid}", f"com_{aid}_{pid}"):   # les champs repartent du nouveau diagnostic
        st.session_state.pop(cle, None)


# ============================================================ AFFICHAGE
def afficher_avancement(resultat):
    b = v.bilan(resultat)
    total = sum(b.values())
    valides = b[v.ACCEPTE] + b[v.MODIFIE]
    st.markdown(f"#### Validation : {valides} sur {total}")
    ordre = {k: b[k] for k in (v.ACCEPTE, v.MODIFIE, v.RELANCE, v.EN_ATTENTE)}
    st.markdown(style.barre_validation(ordre, COULEURS_VALIDATION), unsafe_allow_html=True)
    reste = [f"{n} {v.LIBELLES[k].split(' ', 1)[1].lower()}" for k, n in ordre.items() if n]
    st.caption(", ".join(reste))


def afficher_justification(probleme):
    """Justification technique : faits, hypothèses, preuves du log et extraits de documentation trouvés par l'agent 2."""
    with st.expander("Justification technique : faits, preuves et documentation (agent 2)"):
        st.markdown(style.etiquette("Faits"), unsafe_allow_html=True)
        for f in probleme["faits"]:
            st.write("• " + f)
        if probleme["hypotheses"]:
            st.markdown(style.etiquette("Hypothèses, à vérifier"), unsafe_allow_html=True)
            for h in probleme["hypotheses"]:
                st.write("• " + h)
        for a in probleme["anomalies"]:
            st.markdown(style.etiquette(f"Preuves de la commande {a['commande']}"), unsafe_allow_html=True)
            if a["preuves"]:
                st.code("\n".join(a["preuves"]), language=None)
        docs = probleme.get("documentation", [])
        if docs:
            st.markdown(style.etiquette("Documentation (RAG)"), unsafe_allow_html=True)
            for x in docs:
                page = f" (p.{x['page']})" if x.get("page") else ""
                st.markdown(style.extrait_doc(f"{x['source']}{page}", x["extrait"], 400), unsafe_allow_html=True)


def afficher_diagnostic(diagnostic, modification):
    retenu = v.diagnostic_retenu(diagnostic, modification)
    st.markdown(style.etiquette("Cause probable"), unsafe_allow_html=True)
    st.markdown(style.cause(retenu["cause_probable"]), unsafe_allow_html=True)
    if retenu.get("modifie_par_equipe"):
        st.caption("Version corrigée par l'équipe réseau.")
    st.markdown(style.etiquette("Solution proposée, à valider (rien n'est exécuté)"), unsafe_allow_html=True)
    st.markdown(style.liste_actions(retenu["actions"]), unsafe_allow_html=True)
    if diagnostic["sources"]:
        st.markdown(style.etiquette("Sources documentaires") + style.chips(diagnostic["sources"]), unsafe_allow_html=True)


def afficher_boutons(aid, pid, diagnostic, modification):
    retenu = v.diagnostic_retenu(diagnostic, modification)
    with st.expander("Modifier la cause ou les actions"):
        st.text_area("Cause probable", value=retenu["cause_probable"], key=f"cause_{aid}_{pid}")
        st.text_area("Actions (une par ligne)", value=v.actions_en_texte(retenu["actions"]), key=f"actions_{aid}_{pid}")
    st.text_input("Commentaire (obligatoire pour refuser)", key=f"com_{aid}_{pid}")
    c1, c2, c3 = st.columns(3)
    c1.button("Accepter", key=f"acc_{aid}_{pid}", on_click=cb_accepter, args=(aid, pid), type="primary", use_container_width=True)
    c2.button("Enregistrer ma modification", key=f"mod_{aid}_{pid}", on_click=cb_modifier, args=(aid, pid), use_container_width=True)
    c3.button("Refuser et relancer", key=f"ref_{aid}_{pid}", on_click=cb_refuser, args=(aid, pid), use_container_width=True)
    if _erreurs().get((aid, pid)):
        st.error(_erreurs()[(aid, pid)])


def afficher_historique_probleme(decisions, refuses):
    mes = [d for d in decisions]
    if mes:
        with st.expander(f"Historique des décisions ({len(mes)})"):
            st.dataframe([{"Date": d["date"].replace("T", " "), "Décision": style.NOMS_DECISION.get(d["decision"], d["decision"]),
                           "Commentaire": d["commentaire"]} for d in reversed(mes)], hide_index=True)
    if refuses:
        with st.expander(f"Diagnostics précédents refusés ({len(refuses)})"):
            for ancien in refuses:
                st.write(ancien["cause_probable"])
                st.caption("Actions : " + " | ".join(ancien["actions"]))


def afficher_carte(aid, resultat, diagnostic, decisions_analyse):
    """Une recommandation : problème, cause, confiance, solution, justification, sources, décision et historique."""
    pid = diagnostic["probleme_id"]
    probleme, _ = incidents.trouver(resultat, pid)
    etat = v.etat_probleme(resultat["decisions"], pid)
    modification = incidents.modifications(decisions_analyse).get(pid)
    propres = [d for d in decisions_analyse if d["probleme_id"] == pid]
    with st.container(key=f"carte_{probleme['gravite']}_{aid}_{pid}"):
        st.markdown(style.entete_carte(pid, diagnostic["titre"]), unsafe_allow_html=True)
        etiquettes = [(style.NOMS_GRAVITE[probleme["gravite"]], style.TON_GRAVITE[probleme["gravite"]]),
                      (NOMS_CONFIANCE[diagnostic["confiance"]], style.TON_CONFIANCE[diagnostic["confiance"]]),
                      (v.LIBELLES[etat].split(" ", 1)[1], style.TON_ETAT[etat])]
        if not diagnostic["sources"]:
            etiquettes.append(("Non confirmé par la documentation", "attention"))
        st.markdown(style.badges(etiquettes), unsafe_allow_html=True)
        afficher_diagnostic(diagnostic, modification)
        afficher_justification(probleme)
        afficher_boutons(aid, pid, diagnostic, modification)
        afficher_historique_probleme(propres, incidents.diagnostics_refuses(decisions_analyse).get(pid, []))


def afficher_export(resultat, decisions_analyse):
    final = v.exporter(resultat, incidents.modifications(decisions_analyse))
    st.markdown(style.zone("Décision finale de l'équipe réseau"), unsafe_allow_html=True)
    if final["valide_en_entier"]:
        st.success("Tous les diagnostics sont validés. Ce projet n'exécute aucune commande sur l'équipement.")
    else:
        st.info("Il reste des diagnostics à valider, ou à revalider après un refus.")
    st.download_button("Télécharger la validation (JSON)", json.dumps(final, ensure_ascii=False, indent=2),
                       file_name="validation_equipe_reseau.json", mime="application/json")
