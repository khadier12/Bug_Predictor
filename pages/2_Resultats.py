
import streamlit as st
import pandas as pd

from components.sidebar import render_sidebar


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Résultats - Bug Predictor",
    page_icon="📊",
    layout="wide"
)

render_sidebar()


# ============================================================
# TITRE
# ============================================================

st.title("📊 Résultats de l'analyse")

st.write(
    "Consultez les statistiques générales, "
    "la répartition des risques et les scores de bug "
    "des fichiers analysés."
)

st.divider()


# ============================================================
# VÉRIFICATION DES RÉSULTATS
# ============================================================

if (
    "analysis_results" not in st.session_state
    or st.session_state.analysis_results is None
):
    st.warning(
        "Aucun résultat disponible. "
        "Veuillez d'abord effectuer une nouvelle analyse."
    )

    st.page_link(
        "pages/1_Analyse.py",
        label="Effectuer une analyse",
        icon="🔍"
    )

    st.stop()


results = st.session_state.analysis_results.copy()

required_columns = {
    "file_name",
    "bug_score",
    "risk_level"
}

if not required_columns.issubset(results.columns):
    st.error("Les résultats ne possèdent pas les colonnes nécessaires.")
    st.stop()

if results.empty:
    st.warning("Aucun fichier valide n'a été analysé.")
    st.stop()


# ============================================================
# PRÉPARATION DES DONNÉES
# ============================================================

results["bug_score"] = pd.to_numeric(
    results["bug_score"],
    errors="coerce"
)

results = results.dropna(
    subset=["bug_score", "risk_level"]
).copy()

if results.empty:
    st.warning("Aucun résultat exploitable n'est disponible.")
    st.stop()

# Conversion en pourcentage pour l'affichage
# Le modèle fournit normalement un score entre 0 et 1.
if results["bug_score"].max() <= 1:
    results["score_percent"] = results["bug_score"] * 100
else:
    results["score_percent"] = results["bug_score"]

results["score_percent"] = results["score_percent"].clip(0, 100)

total_files = len(results)

high_risk = int(
    (results["risk_level"] == "Élevé").sum()
)

medium_risk = int(
    (results["risk_level"] == "Moyen").sum()
)

low_risk = int(
    (results["risk_level"] == "Faible").sum()
)

average_score = results["score_percent"].mean()


# ============================================================
# STATISTIQUES GÉNÉRALES
# ============================================================

st.subheader("Vue d'ensemble")

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Fichiers analysés",
    total_files
)

col2.metric(
    "Risque élevé",
    high_risk
)

col3.metric(
    "Risque moyen",
    medium_risk
)

col4.metric(
    "Score moyen",
    f"{average_score:.2f} %"
)

st.divider()


# ============================================================
# RÉPARTITION DES RISQUES
# ============================================================

st.subheader("Répartition des niveaux de risque")

risk_data = pd.DataFrame({
    "Niveau de risque": [
        "Élevé",
        "Moyen",
        "Faible"
    ],
    "Nombre de fichiers": [
        high_risk,
        medium_risk,
        low_risk
    ]
})

col1, col2 = st.columns(2)

with col1:

    st.write("**Nombre de fichiers par niveau**")

    st.bar_chart(
        risk_data.set_index("Niveau de risque")
    )

with col2:

    st.write("**Pourcentage de fichiers par niveau**")

    risk_percent = risk_data.copy()

    risk_percent["Pourcentage"] = (
        risk_percent["Nombre de fichiers"]
        / total_files
        * 100
    )

    st.dataframe(
        risk_percent[
            ["Niveau de risque", "Pourcentage"]
        ].style.format({
            "Pourcentage": "{:.2f} %"
        }),
        use_container_width=True,
        hide_index=True
    )

st.divider()


# ============================================================
# SCORES PAR FICHIER
# ============================================================

st.subheader("Score de risque par fichier")

score_chart = results[
    ["file_name", "score_percent"]
].copy()

score_chart = score_chart.sort_values(
    "score_percent",
    ascending=False
).head(15)

score_chart = score_chart.rename(
    columns={
        "file_name": "Fichier",
        "score_percent": "Score de risque (%)"
    }
)

st.caption(
    "Les 15 fichiers présentant les scores de risque les plus élevés."
)

st.bar_chart(
    score_chart.set_index("Fichier")
)

st.divider()


# ============================================================
# TABLEAU DES RÉSULTATS
# ============================================================

st.subheader("Liste des fichiers analysés")

display_results = results[
    ["file_name", "score_percent", "risk_level"]
].copy()

display_results = display_results.rename(
    columns={
        "file_name": "Fichier",
        "score_percent": "Score de risque (%)",
        "risk_level": "Niveau de risque"
    }
)

st.dataframe(
    display_results.style.format({
        "Score de risque (%)": "{:.2f} %"
    }),
    use_container_width=True,
    hide_index=True
)


# ============================================================
# SÉLECTION D'UN FICHIER
# ============================================================

st.divider()

st.subheader("Consulter les détails d'un fichier")

selected_file = st.selectbox(
    "Choisir un fichier",
    results["file_name"].astype(str).tolist()
)

if st.button(
    "📄 Afficher les détails",
    type="primary",
    use_container_width=True
):

    st.session_state.selected_file = selected_file

    st.switch_page("pages/3_Details.py")


# ============================================================
# FICHIERS IGNORÉS
# ============================================================

skipped_files = st.session_state.get(
    "analysis_skipped_files",
    []
)

if skipped_files:

    st.divider()

    with st.expander(
        f"Fichiers ignorés ({len(skipped_files)})"
    ):

        for filename in skipped_files:
            st.write(f"- {filename}")
