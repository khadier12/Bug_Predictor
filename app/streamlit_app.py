
import streamlit as st

from components.sidebar import render_sidebar
from components.dashboard import render_dashboard


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Bug Predictor",
    page_icon="🐞",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ============================================================
# STYLE GLOBAL
# ============================================================

st.markdown("""
<style>

/* Contenu principal */
.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

/* Titres */
h1 {
    font-weight: 800 !important;
    letter-spacing: -1px;
}

h2, h3 {
    font-weight: 700 !important;
}

/* Espacement des séparateurs */
hr {
    margin-top: 1.5rem;
    margin-bottom: 1.5rem;
}

/* Cartes de statistiques */
[data-testid="stMetric"] {
    background-color: var(--secondary-background-color);
    padding: 18px;
    border-radius: 12px;
    border: 1px solid rgba(128, 128, 128, 0.18);
}

/* Boutons */
.stButton button, 
.stLinkButton a {
    border-radius: 9px;
    font-weight: 600;
}

/* Tableaux */
[data-testid="stDataFrame"] {
    border-radius: 10px;
}

/* Texte secondaire */
.small-description {
    color: #8491A5;
    font-size: 14px;
}

</style>
""", unsafe_allow_html=True)


# ============================================================
# SIDEBAR
# ============================================================

render_sidebar()


# ============================================================
# EN-TÊTE
# ============================================================

st.title("🐞 Bug Predictor")

st.markdown(
    """
    <div class="small-description">
        Système intelligent d'estimation des risques de défaut
        dans les projets Python
    </div>
    """,
    unsafe_allow_html=True
)

st.write("")


# ============================================================
# SECTION ACCUEIL
# ============================================================

with st.container(border=True):

    col1, col2 = st.columns([3, 1])

    with col1:

        st.subheader("Bienvenue dans Bug Predictor")

        st.write(
            "Analysez vos projets Python afin d'identifier les fichiers "
            "présentant un risque potentiel de défaut logiciel."
        )

        st.write(
            "Obtenez une estimation du risque pour chaque fichier, "
            "consultez les statistiques et priorisez les fichiers "
            "qui nécessitent une vérification."
        )

        st.page_link(
            "pages/1_Analyse.py",
            label="Commencer une nouvelle analyse",
            icon="🔍",
            use_container_width=True
        )

    with col2:

        st.markdown(
            """
            <div style="
                text-align:center;
                padding:25px 5px;
                font-size:75px;
            ">
                🐞
            </div>
            """,
            unsafe_allow_html=True
        )


# ============================================================
# FONCTIONNEMENT
# ============================================================

st.write("")
st.subheader("Comment fonctionne la plateforme ?")

st.caption(
    "Trois étapes simples pour évaluer les risques de votre projet."
)

col1, col2, col3 = st.columns(3)

with col1:

    with st.container(border=True):

        st.markdown("### 01 · 📁")

        st.markdown("**Importer le projet**")

        st.caption(
            "Importez une archive ZIP contenant votre projet "
            "ou sélectionnez plusieurs fichiers Python."
        )

with col2:

    with st.container(border=True):

        st.markdown("### 02 · 🔍")

        st.markdown("**Analyser les fichiers**")

        st.caption(
            "Le système examine les fichiers Python et estime "
            "leur niveau de risque de défaut."
        )

with col3:

    with st.container(border=True):

        st.markdown("### 03 · 📊")

        st.markdown("**Consulter les résultats**")

        st.caption(
            "Visualisez les scores, les statistiques et les fichiers "
            "à vérifier en priorité."
        )


# ============================================================
# TABLEAU DE BORD
# ============================================================

st.divider()

st.title("📊 Tableau de bord")

results = st.session_state.get("analysis_results")

if results is not None and not results.empty:

    st.caption(
        "Synthèse de la dernière analyse effectuée."
    )

    render_dashboard(results)

else:

    with st.container(border=True):

        st.info(
            "Aucune analyse n'est disponible pour le moment."
        )

        st.write(
            "Importez un projet Python pour obtenir les statistiques "
            "et les graphiques de votre tableau de bord."
        )

        st.page_link(
            "pages/1_Analyse.py",
            label="Lancer ma première analyse",
            icon="🔍"
        )


# ============================================================
# PIED DE PAGE
# ============================================================

st.divider()

st.caption(
    "🐞 Bug Predictor · Prédiction des défauts logiciels · Version 1.0"
)
