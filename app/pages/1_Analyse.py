
import streamlit as st
import pandas as pd

from components.sidebar import render_sidebar


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Nouvelle analyse | Bug Predictor",
    page_icon="🔍",
    layout="wide"
)

render_sidebar()


# ============================================================
# INITIALISATION
# ============================================================

if "analysis_results" not in st.session_state:
    st.session_state.analysis_results = None

if "selected_file" not in st.session_state:
    st.session_state.selected_file = None

if "analysis_skipped_files" not in st.session_state:
    st.session_state.analysis_skipped_files = []


# ============================================================
# TITRE
# ============================================================

st.title("🔍 Nouvelle analyse")

st.write(
    "Importez votre projet Python pour identifier "
    "les fichiers présentant un risque potentiel de défaut logiciel."
)

st.info(
    "Vous pouvez importer une archive ZIP contenant un projet Python "
    "ou sélectionner directement plusieurs fichiers Python."
)

st.divider()


# ============================================================
# IMPORTATION DES FICHIERS
# ============================================================

uploaded_files = st.file_uploader(
    "Sélectionner les fichiers à analyser",
    type=["zip", "py"],
    accept_multiple_files=True,
    help=(
        "Formats acceptés : archive ZIP contenant un projet Python "
        "ou fichiers individuels .py."
    )
)


# ============================================================
# AFFICHAGE DES FICHIERS IMPORTÉS
# ============================================================

if uploaded_files:

    total_size = sum(
        len(file.getvalue())
        for file in uploaded_files
    )

    st.success(
        f"{len(uploaded_files)} élément(s) importé(s) avec succès."
    )

    col1, col2 = st.columns(2)

    col1.metric(
        "Éléments importés",
        len(uploaded_files)
    )

    col2.metric(
        "Taille totale",
        f"{total_size / (1024 * 1024):.2f} MB"
    )

    with st.expander(
        "📁 Afficher les fichiers importés",
        expanded=True
    ):

        for file in uploaded_files:

            file_size = len(file.getvalue()) / (1024 * 1024)

            if file.name.lower().endswith(".zip"):
                icon = "📦"
            else:
                icon = "🐍"

            st.write(
                f"{icon} **{file.name}** — {file_size:.2f} MB"
            )

    st.divider()


    # ========================================================
    # LANCEMENT DE L'ANALYSE
    # ========================================================

    if st.button(
        "🚀 Lancer l'analyse",
        type="primary",
        use_container_width=True
    ):

        try:

            from core.predictor import analyze_uploaded_files

            with st.spinner(
                "Analyse des fichiers et calcul des scores de risque..."
            ):

                results = analyze_uploaded_files(uploaded_files)

            if not isinstance(results, pd.DataFrame):
                results = pd.DataFrame(results)

            # Vérification des colonnes indispensables
            required_columns = {
                "file_name",
                "bug_score",
                "risk_level"
            }

            missing_columns = (
                required_columns - set(results.columns)
            )

            if missing_columns:

                raise ValueError(
                    "Colonnes manquantes dans les résultats : "
                    + ", ".join(sorted(missing_columns))
                )

            if results.empty:
                raise ValueError(
                    "Aucun fichier Python valide n'a pu être analysé."
                )

            # Vérification et conversion des scores
            results["bug_score"] = pd.to_numeric(
                results["bug_score"],
                errors="coerce"
            )

            results = results.dropna(
                subset=["bug_score", "risk_level"]
            ).copy()

            if results.empty:
                raise ValueError(
                    "Aucun score de prédiction exploitable."
                )

            if not results["bug_score"].between(0, 1).all() and not (
                results["bug_score"].between(0, 100).all()
            ):
                raise ValueError(
                    "Les scores de risque doivent être compris "
                    "entre 0 et 1 ou entre 0 et 100."
                )

            # Enregistrement des résultats
            st.session_state.analysis_results = results

            st.session_state.selected_file = None

            st.session_state.analysis_skipped_files = (
                results.attrs.get("skipped_files", [])
            )

            st.success(
                "L'analyse a été terminée avec succès !"
            )

            st.balloons()

        except ImportError:

            st.error(
                "Le module core.predictor est introuvable. "
                "Vérifiez que le fichier core/predictor.py existe."
            )

        except Exception as error:

            st.error(
                f"Une erreur est survenue pendant l'analyse : {error}"
            )


    # ========================================================
    # AFFICHAGE DES RÉSULTATS
    # ========================================================

    if (
        st.session_state.analysis_results is not None
        and st.session_state.analysis_results is not None
    ):

        results = st.session_state.analysis_results

        st.divider()

        st.subheader("📊 Résumé de l'analyse")

        total_files = len(results)

        high_risk = (
            results["risk_level"]
            .astype(str)
            .str.lower()
            .isin(["élevé", "eleve", "high"])
            .sum()
        )

        medium_risk = (
            results["risk_level"]
            .astype(str)
            .str.lower()
            .isin(["moyen", "medium"])
            .sum()
        )

        low_risk = (
            results["risk_level"]
            .astype(str)
            .str.lower()
            .isin(["faible", "low"])
            .sum()
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Fichiers analysés",
            total_files
        )

        col2.metric(
            "Risque élevé",
            int(high_risk)
        )

        col3.metric(
            "Risque moyen",
            int(medium_risk)
        )

        col4.metric(
            "Risque faible",
            int(low_risk)
        )


        # ----------------------------------------------------
        # APERÇU DES RÉSULTATS
        # ----------------------------------------------------

        st.subheader("📁 Aperçu des résultats")

        display_results = results[
            ["file_name", "bug_score", "risk_level"]
        ].copy()

        if display_results["bug_score"].max() <= 1:
            display_results["bug_score"] *= 100

        display_results["bug_score"] = (
            display_results["bug_score"].round(2)
        )

        display_results = display_results.rename(
            columns={
                "file_name": "Nom du fichier",
                "bug_score": "Score de risque (%)",
                "risk_level": "Niveau de risque"
            }
        )

        st.dataframe(
            display_results.head(10),
            use_container_width=True,
            hide_index=True
        )

        if len(results) > 10:
            st.caption(
                f"Affichage des 10 premiers fichiers sur {total_files}."
            )


        # ----------------------------------------------------
        # FICHIERS IGNORÉS
        # ----------------------------------------------------

        skipped_files = st.session_state.analysis_skipped_files

        if skipped_files:

            with st.expander(
                f"⚠️ Fichiers ignorés ({len(skipped_files)})"
            ):

                for filename in skipped_files:
                    st.write(f"- {filename}")


        # ----------------------------------------------------
        # NAVIGATION
        # ----------------------------------------------------

        st.divider()

        st.page_link(
            "pages/2_Resultats.py",
            label="Consulter tous les résultats",
            icon="📊",
            use_container_width=True
        )

else:

    st.info(
        "Veuillez importer au moins un fichier Python "
        "ou une archive ZIP pour commencer l'analyse."
    )

    st.markdown(
        """
        **Comment utiliser Bug Predictor ?**

        1. Sélectionnez votre projet Python au format ZIP
           ou choisissez plusieurs fichiers `.py`.
        2. Cliquez sur « Lancer l'analyse ».
        3. Consultez les scores et les niveaux de risque.
        4. Accédez aux détails de chaque fichier.
        """
    )
