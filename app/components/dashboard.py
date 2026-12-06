
import streamlit as st
import pandas as pd


# ============================================================
# PRÉPARATION DES DONNÉES
# ============================================================

def prepare_dashboard_data(results):

    if results is None or results.empty:
        return None

    required_columns = {
        "file_name",
        "bug_score",
        "risk_level"
    }

    if not required_columns.issubset(results.columns):
        return None

    data = results[
        ["file_name", "bug_score", "risk_level"]
    ].copy()

    data["bug_score"] = pd.to_numeric(
        data["bug_score"],
        errors="coerce"
    )

    data = data.dropna(
        subset=["bug_score", "risk_level"]
    ).copy()

    if data.empty:
        return None

    # Conversion des scores en pourcentage
    if data["bug_score"].max() <= 1:
        data["score_percent"] = data["bug_score"] * 100
    else:
        data["score_percent"] = data["bug_score"]

    data["score_percent"] = data["score_percent"].clip(0, 100)

    # Normalisation des niveaux de risque
    def normalize_risk(value):

        value = str(value).strip().lower()

        if value in ["élevé", "eleve", "high"]:
            return "Élevé"

        if value in ["moyen", "medium"]:
            return "Moyen"

        if value in ["faible", "low"]:
            return "Faible"

        return "Non défini"

    data["risk_display"] = data["risk_level"].apply(
        normalize_risk
    )

    return data


# ============================================================
# AFFICHAGE DU DASHBOARD
# ============================================================

def render_dashboard(results):

    data = prepare_dashboard_data(results)

    if data is None:

        st.warning(
            "Aucun résultat exploitable à afficher."
        )

        return

    # ========================================================
    # CALCUL DES STATISTIQUES
    # ========================================================

    total_files = len(data)

    high_risk = int(
        (data["risk_display"] == "Élevé").sum()
    )

    medium_risk = int(
        (data["risk_display"] == "Moyen").sum()
    )

    low_risk = int(
        (data["risk_display"] == "Faible").sum()
    )

    average_score = data["score_percent"].mean()

    # ========================================================
    # CARTES STATISTIQUES
    # ========================================================

    st.subheader("Vue générale")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "📁 Fichiers analysés",
        total_files
    )

    col2.metric(
        "🔴 Risque élevé",
        high_risk
    )

    col3.metric(
        "🟠 Risque moyen",
        medium_risk
    )

    col4.metric(
        "🟢 Risque faible",
        low_risk
    )

    st.write("")

    # Score moyen
    with st.container(border=True):

        col1, col2 = st.columns([1, 3])

        with col1:

            st.metric(
                "Score moyen de risque",
                f"{average_score:.2f} %"
            )

        with col2:

            st.caption("Niveau moyen estimé pour les fichiers analysés")

            st.progress(
                int(round(average_score))
            )

    st.write("")


    # ========================================================
    # GRAPHIQUES
    # ========================================================

    st.subheader("Analyse statistique")

    left, right = st.columns(2)

    # --------------------------------------------------------
    # RÉPARTITION DES RISQUES
    # --------------------------------------------------------

    with left:

        with st.container(border=True):

            st.markdown("**Répartition des niveaux de risque**")

            risk_data = pd.DataFrame({
                "Niveau de risque": [
                    "Faible",
                    "Moyen",
                    "Élevé"
                ],
                "Nombre de fichiers": [
                    low_risk,
                    medium_risk,
                    high_risk
                ]
            })

            st.bar_chart(
                risk_data.set_index("Niveau de risque"),
                use_container_width=True,
                horizontal=True
            )

            risk_data["Pourcentage"] = (
                risk_data["Nombre de fichiers"]
                / total_files
                * 100
            )

            st.dataframe(
                risk_data[
                    [
                        "Niveau de risque",
                        "Nombre de fichiers",
                        "Pourcentage"
                    ]
                ].style.format({
                    "Pourcentage": "{:.1f} %"
                }),
                use_container_width=True,
                hide_index=True
            )


    # --------------------------------------------------------
    # TOP DES SCORES
    # --------------------------------------------------------

    with right:

        with st.container(border=True):

            st.markdown("**Fichiers les plus exposés au risque**")

            top_scores = data.sort_values(
                "score_percent",
                ascending=False
            ).head(8).copy()

            # Libellés courts pour améliorer la lisibilité
            top_scores["Libellé"] = [
                f"Fichier {i + 1}"
                for i in range(len(top_scores))
            ]

            chart_data = top_scores[
                ["Libellé", "score_percent"]
            ].rename(
                columns={
                    "score_percent": "Score (%)"
                }
            )

            st.bar_chart(
                chart_data.set_index("Libellé"),
                use_container_width=True,
                horizontal=True
            )

            st.caption(
                "Classement des 8 fichiers ayant les scores les plus élevés."
            )

    st.divider()


    # ========================================================
    # TOP 5 DES FICHIERS
    # ========================================================

    st.subheader("Fichiers à vérifier en priorité")

    top_files = data.sort_values(
        "score_percent",
        ascending=False
    ).head(5).copy()

    display_top = top_files[
        [
            "file_name",
            "score_percent",
            "risk_display"
        ]
    ].rename(
        columns={
            "file_name": "Nom du fichier",
            "score_percent": "Score de risque (%)",
            "risk_display": "Niveau de risque"
        }
    )

    st.dataframe(
        display_top.style.format({
            "Score de risque (%)": "{:.2f} %"
        }),
        use_container_width=True,
        hide_index=True
    )

    st.divider()


    # ========================================================
    # INTERPRÉTATION
    # ========================================================

    st.subheader("Interprétation générale")

    if high_risk > 0:

        st.error(
            f"{high_risk} fichier(s) présentent un risque élevé. "
            "Une vérification prioritaire est recommandée."
        )

    elif medium_risk > 0:

        st.warning(
            f"{medium_risk} fichier(s) présentent un risque moyen. "
            "Une vérification complémentaire est conseillée."
        )

    else:

        st.success(
            "Tous les fichiers analysés présentent un niveau "
            "de risque faible selon le modèle."
        )

    st.caption(
        "Le score représente une estimation du risque de défaut. "
        "Il ne confirme pas la présence d'un bug dans le code."
    )
