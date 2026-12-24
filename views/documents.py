"""Page « Documents techniques » : les documents que le module RAG utilise pour répondre et diagnostiquer.

Liste des documents de docs/ (nom, type, pages, taille), état de l'index documentaire, consultation page par page
(PyMuPDF) et réindexation. Un document se choisit par son nom dans la liste, jamais par un chemin saisi.
"""
import streamlit as st

from sma import documents, style, systeme



def libelle_indexation(ton, detail):
    """Texte d'indexation d'un document : l'index est commun à tous les documents de docs/."""
    if ton == "ok":
        return "Indexé"
    return detail[:1].upper() + detail[1:]


def lignes_documents(docs, ton, detail):
    return [{"Document": d["nom"], "Type": d["type"], "Pages": d["pages"] if d["pages"] is not None else "—",
             "Taille (Ko)": d["taille_ko"], "Modifié": d["modifie"], "Indexation": libelle_indexation(ton, detail)} for d in docs]


def panneau_index(docs, ton, detail):
    with st.container(key="panneau_index"):
        st.markdown(style.titre_panneau("Index documentaire", "Recherche vectorielle utilisée par l'agent d'analyse et le chatbot"), unsafe_allow_html=True)
        total_pages = sum(d["pages"] or 0 for d in docs)
        c1, c2, c3 = st.columns(3)
        c1.markdown(style.kpi(len(docs), "Documents", f"{total_pages} pages au total" if total_pages else "", "marque"), unsafe_allow_html=True)
        c2.markdown(style.kpi(libelle_indexation(ton, detail), "État de l'index", "", ton), unsafe_allow_html=True)
        c3.markdown(style.kpi("Oui" if systeme.cle_presente("COHERE_API_KEY") else "Non", "Clé Cohere", "embeddings et reclassement",
                              "ok" if systeme.cle_presente("COHERE_API_KEY") else "danger"), unsafe_allow_html=True)
        if ton != "ok":
            st.caption("L'index est reconstruit à partir de docs/. L'opération consomme des appels Cohere et peut durer plusieurs minutes.")
        if docs and st.button("Réindexer les documents", key="doc_reindexer"):
            with st.status("Indexation en cours (peut prendre plusieurs minutes)…", expanded=True) as etat:
                try:
                    from sma import rag
                    n = rag.construire_index(prevenir=st.write)
                    etat.update(label=f"{n} morceaux indexés", state="complete")
                except Exception as e:
                    etat.update(label=f"Échec : {e}", state="error")


def consulter(docs):
    st.markdown(style.zone("Consulter un document"), unsafe_allow_html=True)
    noms = [d["nom"] for d in docs]
    nom = st.selectbox("Document", noms, key="doc_choisi")
    chemin = documents.retrouver(nom)
    if chemin is None:
        st.error("Document introuvable dans docs/.")
        return
    info = next(d for d in docs if d["nom"] == nom)
    page = 1
    if info["pages"]:
        page = st.number_input(f"Page (1 à {info['pages']})", min_value=1, max_value=info["pages"], value=1, step=1, key="doc_page")
    onglet_apercu, onglet_texte = st.tabs(["Aperçu", "Texte"])
    with onglet_apercu:
        if chemin.suffix.lower() == ".pdf":
            try:
                st.image(documents.rendre_page(chemin, int(page)), use_container_width=True)
            except documents.DocumentsIndisponible as e:
                st.warning(f"Aperçu indisponible : {e}")
        else:
            st.caption("Aperçu image réservé aux PDF : voir l'onglet Texte.")
    with onglet_texte:
        try:
            texte = documents.texte_page(chemin, int(page))
            st.text(texte[:6000] if texte.strip() else "Cette page ne contient pas de texte extractible (image scannée ?).")
        except documents.DocumentsIndisponible as e:
            st.warning(f"Texte indisponible : {e}")
    st.download_button("Télécharger le document", chemin.read_bytes(), file_name=chemin.name, key="doc_telecharger")


def main():
    st.markdown(style.entete("Documents techniques", "Les documents du dossier docs/ qui alimentent la recherche documentaire (RAG)."),
                unsafe_allow_html=True)
    docs = documents.lister_documents()
    ton, detail = systeme.etat_index_doc()
    if not docs:
        st.markdown(style.vide("Aucun document", "Ajoutez vos fichiers PDF, TXT ou MD dans le dossier docs/ puis revenez ici pour les indexer."),
                    unsafe_allow_html=True)
        return
    panneau_index(docs, ton, detail)
    st.markdown(style.zone("Documents"), unsafe_allow_html=True)
    st.dataframe(lignes_documents(docs, ton, detail), hide_index=True)
    consulter(docs)


if __name__ == "__main__":
    main()
