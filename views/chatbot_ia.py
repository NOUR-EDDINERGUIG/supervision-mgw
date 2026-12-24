"""Page « Chatbot IA » : assistant conversationnel pour l'équipe réseau.

Il répond en langage naturel avec la documentation technique (RAG) et, si on le demande, avec les résultats d'une
analyse existante (anomalies, diagnostics, recommandations, décisions). Il cite ses sources (document et page),
dit « JE NE SAIS PAS » quand la documentation ne répond pas et n'invente ni anomalie ni diagnostic.
Les conversations sont conservées dans l'historique (SQLite).
"""
import streamlit as st
import re
import time
from sma import incidents as inc
from sma import stockage, style
from sma.chatbot import contexte_analyse, repondre
from views.validation_ui import llm_desactive
from sma.chatbot import INCONNU, contexte_analyse, repondre

SUGGESTIONS = ["À quoi sert la commande st slitu ?", "Que signifie MTP3b Route Set Unavailable ?",
               "Comment vérifier l'état des associations SCTP ?", "Que montrent les voyants FAULT, OPER et MAINT de cabx ?"]
SUGGESTIONS_ANALYSE = ["Explique l'analyse en quelques phrases.", "Quelle recommandation traiter en premier, et pourquoi ?",
                       "Quelles commandes sont en problème, et pourquoi ?", "Quels équipements sont concernés ?"]

def titre_depuis(question, limite=60):
    t = " ".join(question.split())
    return t if len(t) <= limite else t[:limite - 1].rstrip() + "…"


def historique_depuis(messages):
    """Échanges passés [{"question", "reponse"}] à partir des messages enregistrés (utilisateur puis assistant)."""
    sortie, question = [], None
    for m in messages:
        if m["role"] == "user":
            question = m["contenu"]
        elif question is not None:
            sortie.append({"question": question, "reponse": m["contenu"]})
            question = None
    return sortie


def afficher_message(m):
    with st.chat_message(m["role"]):
        if m["role"] == "assistant" and m["contenu"].strip() == INCONNU:
            st.markdown(style.reponse_inconnue(), unsafe_allow_html=True)
            return
        st.markdown(m["contenu"])
        if m["role"] == "assistant":
            if m.get("sources"):
                st.markdown(style.etiquette("Sources") + style.chips(m["sources"]), unsafe_allow_html=True)
            if m.get("extraits"):
                with st.expander("Extraits utilisés"):
                    for x in m["extraits"]:
                        page = f" (p.{x['page']})" if x.get("page") else ""
                        st.markdown(style.extrait_doc(f"{x['source']}{page}", x["extrait"], 500), unsafe_allow_html=True)


def choisir_contexte():
    """(texte de contexte, identifiant d'analyse) selon le choix de l'utilisateur ; ("", None) sans contexte."""
    analyses = [a for a in stockage.lister_analyses(50) if a["nb_problemes"] or a["nb_commandes"]]
    if not analyses:
        return "", None
    utiliser = st.checkbox("S'appuyer sur les résultats d'une analyse", key="chat_ctx",
                           help="Le chatbot pourra expliquer les anomalies, diagnostics et recommandations de l'analyse choisie.")
    if not utiliser:
        return "", None
    libelles = {a["id"]: f"#{a['id']} · {a['date'].replace('T', ' ')[:16]} · nœud {a['noeud']}" + (f" · {a['fichier']}" if a.get("fichier") else "")
                for a in analyses}
    voulue = st.session_state.get("analyse_courante")
    aid = st.selectbox("Analyse", list(libelles), index=list(libelles).index(voulue) if voulue in libelles else 0,
                       format_func=libelles.get, key="chat_analyse")
    c = inc.charger(aid)
    if c["resultat"] is None:
        st.warning("Le détail de cette analyse n'a pas été enregistré : le chatbot ne peut pas s'en servir.")
        return "", None
    return contexte_analyse(c["resultat"], c["decisions"]), aid





def poser(question, conv_id, contexte, aid):
    """Enregistre la question, interroge le chatbot, enregistre la réponse. Retourne l'identifiant de la conversation."""
    if conv_id is None:
        conv_id = stockage.creer_conversation(titre_depuis(question), analyse_id=aid)
    echanges = historique_depuis(stockage.lire_messages(conv_id))
    stockage.ajouter_message(conv_id, "user", question)
    llm = None if st.session_state.get("utiliser_llm", True) else llm_desactive
    r = repondre(question, echanges, llm=llm, contexte=contexte or None)
    stockage.ajouter_message(conv_id, "assistant", r["reponse"], sources=r["sources"], extraits=r["extraits"])
    return conv_id

def liste_conversations():
    """Historique des conversations (dans le menu « Historique »)."""
    courante = st.session_state.get("conv_id")
    conversations = stockage.lister_conversations(30)
    if not conversations:
        st.caption("Aucune conversation enregistrée.")
    for c in conversations:
        cle = f"conv_actif_{c['id']}" if c["id"] == courante else f"conv_{c['id']}"
        if st.button(c["titre"] or "Conversation", key=cle, use_container_width=True, icon=":material/chat_bubble_outline:"):
            st.session_state["conv_id"] = c["id"]
            st.rerun()
    if courante and st.button("Supprimer cette conversation", key="chat_supprimer", use_container_width=True, icon=":material/delete:"):
        stockage.supprimer_conversation(courante)
        st.session_state["conv_id"] = None
        st.rerun()


def barre_haut():
    gauche, droite = st.columns([3, 2], vertical_alignment="center")
    with gauche:
        st.markdown(style.titre_chat("Chatbot IA", "Commandes AMOS et MoShell, alarmes Ericsson, résultats d'analyse"), unsafe_allow_html=True)
    with droite:
        b1, b2 = st.columns(2)
        if b1.button("Nouveau", key="chat_nouvelle", use_container_width=True, icon=":material/edit_square:"):
            st.session_state["conv_id"] = None
            st.rerun()
        with b2.popover("Historique", use_container_width=True, icon=":material/history:"):
            liste_conversations()


def choisir_suggestion(texte):
    st.session_state["suggestion"] = texte


def mots(texte):
    """Affiche une réponse mot par mot, comme ChatGPT ou Claude."""
    for mot in re.split(r"(\s+)", texte):
        yield mot
        time.sleep(0.012)


def main():
    # Le champ de saisie est appelé en premier et hors de tout conteneur : Streamlit le colle en bas de la page.
    question = st.chat_input("Posez votre question…", key="chat_saisie") or st.session_state.pop("suggestion", None)
    with st.container(key="chat_page"):
        barre_haut()
        with st.container(key="barre_contexte"):
            contexte, aid = choisir_contexte()
        conv_id = st.session_state.get("conv_id")
        messages = stockage.lire_messages(conv_id) if conv_id else []
        if not messages and not question:
            st.markdown(style.accueil_chat("Comment puis-je vous aider ?",
                                           "Posez une question sur une commande, une alarme ou une analyse. Les réponses citent la documentation."),
                        unsafe_allow_html=True)
            colonnes = st.columns(2)
            for i, texte in enumerate(SUGGESTIONS_ANALYSE if contexte else SUGGESTIONS):
                colonnes[i % 2].button(texte, key=f"sugg_{i}", use_container_width=True, on_click=choisir_suggestion, args=(texte,))
        for m in messages:
            afficher_message(m)
        if question:
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                with st.spinner("Recherche dans la documentation…"):
                    conv_id = poser(question, conv_id, contexte, aid)
                dernier = (stockage.lire_messages(conv_id) or [{}])[-1]
                if dernier.get("role") == "assistant" and dernier.get("contenu", "").strip() != INCONNU:
                    st.write_stream(mots(dernier["contenu"]))
            st.session_state["conv_id"] = conv_id
            st.rerun()


if __name__ == "__main__":
    main()

