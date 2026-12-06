
import streamlit as st


def render_sidebar():

    with st.sidebar:

        # ----------------------------------------------------
        # IDENTITÉ DE L'APPLICATION
        # ----------------------------------------------------

        st.markdown(
            """
            <div style="text-align:center; padding:10px 0;">
                <div style="font-size:45px;">🐞</div>
                <h2 style="margin:0;">Bug Predictor</h2>
                <p style="color:gray; font-size:12px;">
                    Software Defect Prediction
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.divider()

        # ----------------------------------------------------
        # NAVIGATION
        # ----------------------------------------------------

        st.markdown("### Navigation")

        st.page_link(
            "streamlit_app.py",
            label="Accueil",
            icon="🏠"
        )

        st.page_link(
            "pages/1_Analyse.py",
            label="Nouvelle analyse",
            icon="🔍"
        )

        st.page_link(
            "pages/2_Resultats.py",
            label="Résultats",
            icon="📊"
        )

        st.page_link(
            "pages/3_Details.py",
            label="Détails des fichiers",
            icon="📄"
        )

        st.divider()

        # ----------------------------------------------------
        # ÉTAT DE L'ANALYSE
        # ----------------------------------------------------

        st.markdown("### État du projet")

        results = st.session_state.get(
            "analysis_results"
        )

        if results is not None and not results.empty:

            st.success("Analyse disponible")

            st.metric(
                "Fichiers analysés",
                len(results)
            )

        else:

            st.info("Aucune analyse disponible")

        st.divider()

        # ----------------------------------------------------
        # À PROPOS
        # ----------------------------------------------------

        st.markdown("### À propos")

        st.caption(
            "Bug Predictor est une application intelligente "
            "d'estimation du risque de défaut logiciel "
            "dans les projets Python."
        )

        st.caption(
            "Version 1.0 | Projet académique"
        )
