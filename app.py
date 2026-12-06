import io
import zipfile

import pandas as pd
import streamlit as st

import bug_core as core

st.set_page_config(page_title="Bug Predictor", layout="wide")

st.title("Bug Predictor")
st.write("Importez un projet Python (fichier ZIP) pour repérer les fichiers à relire en priorité.")

with st.sidebar:
    st.subheader("Dossiers ignorés")
    st.write(", ".join(sorted(core.IGNORED_DIRS)))
    st.caption("Ces dossiers ne sont jamais analysés.")


@st.cache_data(show_spinner="Lecture du projet...")
def load_project(zip_bytes):
    entries, info = core.read_zip(io.BytesIO(zip_bytes))
    table = core.analyse_entries(entries)
    return table, info


uploaded = st.file_uploader("Projet Python au format ZIP", type="zip")
if uploaded is None:
    st.info("Aucun projet importé. Choisissez un fichier ZIP pour commencer.")
    st.stop()

try:
    table, info = load_project(uploaded.getvalue())
except zipfile.BadZipFile:
    st.error("Ce fichier n'est pas un ZIP valide.")
    st.stop()

if table.empty:
    st.warning("Aucun fichier Python (.py) trouvé dans ce ZIP.")
    st.stop()

ok = table[table["statut"] == "À analyser"]
invalid = table[table["statut"] != "À analyser"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Fichiers Python trouvés", len(table))
c2.metric("À analyser", len(ok))
c3.metric("Invalides ou vides", len(invalid))
c4.metric("Éléments ignorés (.git, venv...)", info["ignores"])

tab_ok, tab_invalid, tab_org = st.tabs(["Fichiers à analyser", "Fichiers invalides", "Organisation du projet"])

with tab_ok:
    st.write(f"{len(ok)} fichier(s) seront analysés.")
    st.dataframe(ok[["fichier", "taille_Ko", "lignes"]], hide_index=True)

with tab_invalid:
    if invalid.empty:
        st.success("Tous les fichiers Python sont analysables.")
    else:
        st.warning(f"{len(invalid)} fichier(s) ne seront pas analysés.")
        st.dataframe(invalid[["fichier", "statut", "raison"]], hide_index=True)

with tab_org:
    by_folder = (table.groupby("dossier")
                 .agg(fichiers=("fichier", "count"), taille_Ko=("taille_Ko", "sum"), lignes=("lignes", "sum"))
                 .sort_values("fichiers", ascending=False))
    st.write("Nombre de fichiers, taille et lignes de code par dossier.")
    st.dataframe(by_folder.round(1))
    st.bar_chart(by_folder["fichiers"].head(10))
