
import streamlit as st
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Détails - Bug Predictor",
    page_icon="📄",
    layout="wide"
)

from components.sidebar import render_sidebar

render_sidebar()


# ============================================================
# TITRE
# ============================================================

st.title("📄 Détails du fichier")

st.write(
    "Consultez le résultat de prédiction et le niveau "
    "de risque associé au fichier sélectionné."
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
        "Veuillez effectuer une analyse."
    )

    st.page_link(
        "pages/1_Analyse.py",
        label="Effectuer une analyse",
        icon="🔍"
    )

    st.stop()


results = st.session_state.analysis_results.copy()

if results.empty:
    st.warning("Aucun fichier analysé.")
    st.stop()


# ============================================================
# SÉLECTION DU FICHIER
# ============================================================

available_files = results["file_name"].astype(str).tolist()

previous_selection = st.session_state.get("selected_file")

if previous_selection not in available_files:
    previous_selection = available_files[0]

selected_file = st.selectbox(
    "Sélectionner un fichier",
    available_files,
    index=available_files.index(previous_selection)
)

st.session_state.selected_file = selected_file


# ============================================================
# RÉCUPÉRATION DU RÉSULTAT
# ============================================================

file_result = results[
    results["file_name"].astype(str) == selected_file
].iloc[0]

score = float(file_result["bug_score"])

# Conversion en pourcentage
if score <= 1:
    score_percent = score * 100
else:
    score_percent = score

score_percent = max(0, min(score_percent, 100))

risk = str(file_result["risk_level"])


# ============================================================
# INFORMATIONS PRINCIPALES
# ============================================================

st.divider()

st.subheader(f"Résultat pour : {selected_file}")

col1, col2 = st.columns(2)

col1.metric(
    "Score de risque",
    f"{score_percent:.2f} %"
)

col2.metric(
    "Niveau de risque",
    risk
)


# ============================================================
# DÉCISION DU MODÈLE
# ============================================================

if "is_bug_predicted" in results.columns:

    bug_predicted = file_result["is_bug_predicted"]

    st.subheader("Prédiction")

    if bool(bug_predicted):

        st.error(
            "Le modèle prédit un risque de défaut pour ce fichier."
        )

    else:

        st.success(
            "Le modèle ne prédit pas de défaut pour ce fichier."
        )


# ============================================================
# INTERPRÉTATION
# ============================================================

st.divider()

st.subheader("Interprétation du résultat")

if risk.lower() in ["élevé", "eleve", "high"]:

    st.error(
        "Ce fichier présente un risque élevé selon le modèle. "
        "Il est recommandé de le vérifier en priorité."
    )

elif risk.lower() in ["moyen", "medium"]:

    st.warning(
        "Ce fichier présente un risque moyen. "
        "Une vérification complémentaire est recommandée."
    )

else:

    st.success(
        "Ce fichier présente un risque faible selon le modèle."
    )


# ============================================================
# COMPARAISON AVEC LES AUTRES FICHIERS
# ============================================================

st.divider()

st.subheader("Comparaison avec les autres fichiers")

comparison = results[
    ["file_name", "bug_score"]
].copy()

comparison["bug_score"] = pd.to_numeric(
    comparison["bug_score"],
    errors="coerce"
)

comparison = comparison.dropna(
    subset=["bug_score"]
)

if not comparison.empty:

    if comparison["bug_score"].max() <= 1:
        comparison["score_percent"] = (
            comparison["bug_score"] * 100
        )
    else:
        comparison["score_percent"] = comparison["bug_score"]

    average_score = comparison["score_percent"].mean()

    st.metric(
        "Score moyen de tous les fichiers",
        f"{average_score:.2f} %"
    )

    chart_data = comparison[
        ["file_name", "score_percent"]
    ].copy()

    chart_data = chart_data.sort_values(
        "score_percent",
        ascending=False
    ).head(15)

    chart_data = chart_data.rename(
        columns={
            "file_name": "Fichier",
            "score_percent": "Score de risque (%)"
        }
    )

    st.bar_chart(
        chart_data.set_index("Fichier")
    )


# ============================================================
# NAVIGATION
# ============================================================

st.divider()

if st.button(
    "⬅️ Retour aux résultats",
    use_container_width=True
):
    st.switch_page("pages/2_Resultats.py")
