
from pathlib import Path
from io import BytesIO
import ast
import io
import pickle
import re
import sys
import tokenize
import zipfile
import warnings

import numpy as np
import pandas as pd
import streamlit as st


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "models" / "bug_predict_bundle.pkl"

LONG_FUNCTION_LINES = 50

# Limites de sécurité pour les archives ZIP
MAX_PYTHON_FILES = 2000
MAX_UNCOMPRESSED_SIZE = 100 * 1024 * 1024

EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "site-packages",
    "dist-packages",
    "node_modules",
    "build",
    "dist"
}

AST_FEATURES = [
    "n_imports",
    "n_external_imports",
    "n_modules",
    "n_functions",
    "n_classes",
    "n_methods",
    "n_long_functions",
    "n_if",
    "n_elif",
    "n_for",
    "n_while",
    "n_try",
    "n_except",
    "n_return"
]

FUNCTION_NODES = (
    ast.FunctionDef,
    ast.AsyncFunctionDef
)

TRY_NODES = (
    (ast.Try, ast.TryStar)
    if hasattr(ast, "TryStar")
    else (ast.Try,)
)


# ============================================================
# 1. CHARGEMENT DU BUNDLE
# ============================================================

@st.cache_resource
def load_model_bundle():

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Modèle introuvable : {MODEL_PATH}"
        )

    # Charger uniquement le bundle de confiance du projet
    with open(MODEL_PATH, "rb") as file:
        bundle = pickle.load(file)

    required_keys = [
        "model",
        "scaler",
        "calibrator",
        "feature_names",
        "config"
    ]

    for key in required_keys:
        if key not in bundle:
            raise ValueError(
                f"Élément manquant dans le bundle : {key}"
            )

    if len(bundle["feature_names"]) != 23:
        raise ValueError(
            "Le modèle doit utiliser exactement 23 caractéristiques."
        )

    if list(bundle["model"].classes_).count(1) != 1:
        raise ValueError(
            "La classe positive 1 est absente du modèle."
        )

    if list(bundle["calibrator"].classes_).count(1) != 1:
        raise ValueError(
            "La classe positive 1 est absente du calibrateur."
        )

    return bundle


def get_feature_names():

    return load_model_bundle()["feature_names"]


# ============================================================
# 2. EXTRACTION DES CARACTÉRISTIQUES AST
# ============================================================

def extract_ast_features(source):

    result = dict.fromkeys(AST_FEATURES, 0)
    result["parse_error"] = 0

    try:

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)

    except (
        SyntaxError,
        ValueError,
        RecursionError,
        MemoryError
    ):

        result["parse_error"] = 1
        return result

    modules = set()

    for node in ast.walk(tree):

        # Imports
        if isinstance(node, ast.Import):

            result["n_imports"] += 1

            names = [
                alias.name.split(".")[0]
                for alias in node.names
            ]

            modules.update(names)

            result["n_external_imports"] += int(
                any(
                    name not in sys.stdlib_module_names
                    for name in names
                )
            )

        elif isinstance(node, ast.ImportFrom):

            result["n_imports"] += 1

            name = (node.module or "").split(".")[0]

            modules.add("." * node.level + name)

            if node.level == 0:

                result["n_external_imports"] += int(
                    name not in sys.stdlib_module_names
                )

        # Fonctions
        elif isinstance(node, FUNCTION_NODES):

            result["n_functions"] += 1

            if node.end_lineno is not None:

                function_length = (
                    node.end_lineno - node.lineno + 1
                )

                result["n_long_functions"] += int(
                    function_length > LONG_FUNCTION_LINES
                )

        # Classes
        elif isinstance(node, ast.ClassDef):

            result["n_classes"] += 1

            result["n_methods"] += sum(
                isinstance(child, FUNCTION_NODES)
                for child in node.body
            )

        # Conditions
        elif isinstance(node, ast.If):

            result["n_if"] += 1

            child = node.orelse

            if (
                len(child) == 1
                and isinstance(child[0], ast.If)
                and child[0].col_offset == node.col_offset
            ):

                result["n_elif"] += 1

        # Boucles
        elif isinstance(node, (ast.For, ast.AsyncFor)):

            result["n_for"] += 1

        elif isinstance(node, ast.While):

            result["n_while"] += 1

        # Exceptions
        elif isinstance(node, TRY_NODES):

            result["n_try"] += 1

        elif isinstance(node, ast.ExceptHandler):

            result["n_except"] += 1

        # Return
        elif isinstance(node, ast.Return):

            result["n_return"] += 1

    # Un elif ne compte pas comme un nouveau if
    result["n_if"] -= result["n_elif"]

    result["n_modules"] = len(modules)

    return result


# ============================================================
# 3. EXTRACTION DES 23 CARACTÉRISTIQUES
# ============================================================

def extract_features(source):

    source = source if isinstance(source, str) else ""

    lines = source.splitlines()

    lengths = [
        len(line)
        for line in lines
    ]

    n_blank = sum(
        not line.strip()
        for line in lines
    )

    n_comments = sum(
        line.lstrip().startswith("#")
        for line in lines
    )

    result = {

        "n_chars": len(source),

        "n_lines": len(lines),

        "n_nonempty_lines": len(lines) - n_blank,

        "n_blank_lines": n_blank,

        "avg_line_length": (
            float(np.mean(lengths))
            if lengths else 0.0
        ),

        "max_line_length": max(
            lengths,
            default=0
        ),

        "n_comment_lines": n_comments,

        "comment_ratio": (
            n_comments / max(len(lines), 1)
        ),

        # Calculé comme dans le notebook,
        # mais retiré avant la prédiction
        "n_tabs": source.count("\t"),

        "n_todo": len(
            re.findall(
                r"(?i)TODO|FIXME|XXX",
                source
            )
        )
    }

    result.update(
        extract_ast_features(source)
    )

    return result


# ============================================================
# 4. LECTURE DU CODE SOURCE PYTHON
# ============================================================

def decode_python_file(content):

    """
    Détecte l'encodage du fichier Python,
    en respectant les déclarations d'encodage PEP 263.
    """

    try:

        encoding, _ = tokenize.detect_encoding(
            io.BytesIO(content).readline
        )

        return content.decode(encoding)

    except (
        SyntaxError,
        UnicodeDecodeError,
        LookupError
    ):

        try:
            return content.decode("utf-8-sig")

        except UnicodeDecodeError:
            return content.decode("latin-1")


# ============================================================
# 5. ANALYSE D'UN FICHIER PYTHON
# ============================================================

def analyze_python_source(source, file_name):

    features = extract_features(source)

    # Comme dans le notebook d'entraînement :
    # les fichiers non analysables sont écartés
    if features["parse_error"] == 1:

        return None

    # Le notebook retire n_tabs et parse_error
    # avant la préparation du modèle
    features.pop("parse_error", None)
    features.pop("n_tabs", None)

    return {
        "file_name": file_name,
        **features
    }


# ============================================================
# 6. LECTURE DES FICHIERS ZIP
# ============================================================

def read_zip_files(uploaded_file):

    content = uploaded_file.getvalue()

    if not zipfile.is_zipfile(BytesIO(content)):

        raise ValueError(
            f"L'archive {uploaded_file.name} n'est pas "
            "une véritable archive ZIP valide. "
            "Vérifiez son extension et son téléchargement."
        )

    records = []

    skipped_files = []

    total_uncompressed_size = 0

    try:

        with zipfile.ZipFile(BytesIO(content)) as archive:

            for member in archive.infolist():

                if member.is_dir():
                    continue

                file_path = Path(member.filename)

                # Ignorer les répertoires de dépendances
                if any(
                    part.lower() in EXCLUDED_DIRECTORIES
                    for part in file_path.parts
                ):
                    continue

                if not member.filename.lower().endswith(".py"):
                    continue

                if member.filename.startswith("__MACOSX/"):
                    continue

                total_uncompressed_size += member.file_size

                if total_uncompressed_size > MAX_UNCOMPRESSED_SIZE:

                    raise ValueError(
                        "L'archive dépasse la limite "
                        "de taille décompressée autorisée."
                    )

                if len(records) >= MAX_PYTHON_FILES:

                    raise ValueError(
                        f"L'archive contient trop de fichiers Python. "
                        f"Limite : {MAX_PYTHON_FILES}."
                    )

                try:

                    python_content = archive.read(member)

                    source = decode_python_file(
                        python_content
                    )

                    result = analyze_python_source(
                        source,
                        member.filename
                    )

                    if result is None:

                        skipped_files.append(
                            member.filename
                        )

                    else:

                        records.append(result)

                except (
                    RuntimeError,
                    OSError,
                    zipfile.BadZipFile
                ) as error:

                    skipped_files.append(
                        f"{member.filename} : {error}"
                    )

    except zipfile.BadZipFile:

        raise ValueError(
            f"Impossible de lire l'archive {uploaded_file.name}."
        )

    return records, skipped_files


# ============================================================
# 7. PRÉDICTION D'UN FICHIER
# ============================================================

def predict_single(features):

    bundle = load_model_bundle()

    feature_names = bundle["feature_names"]

    input_data = pd.DataFrame(
        [[features[name] for name in feature_names]],
        columns=feature_names
    )

    scaled_data = bundle["scaler"].transform(
        input_data
    )

    model = bundle["model"]

    raw_prediction = model.predict_proba(
        scaled_data
    )

    positive_index = list(
        model.classes_
    ).index(1)

    raw_score = float(
        raw_prediction[0][positive_index]
    )

    calibrated_prediction = (
        bundle["calibrator"].predict_proba(
            np.array([[raw_score]])
        )
    )

    calibrated_index = list(
        bundle["calibrator"].classes_
    ).index(1)

    bug_score = float(
        calibrated_prediction[0][calibrated_index]
    )

    config = bundle["config"]

    decision_threshold = config["decision_threshold"]
    medium_threshold = config["medium_threshold"]
    high_threshold = config["high_threshold"]

    if bug_score >= high_threshold:
        risk_level = "Élevé"

    elif bug_score >= medium_threshold:
        risk_level = "Moyen"

    else:
        risk_level = "Faible"

    return {

        "bug_score": bug_score,

        "raw_score": raw_score,

        "risk_level": risk_level,

        "is_bug_predicted": (
            bug_score >= decision_threshold
        ),

        "features": features
    }


# ============================================================
# 8. PRÉDICTION DE PLUSIEURS FICHIERS
# ============================================================

def predict_dataframe(data):

    bundle = load_model_bundle()

    feature_names = bundle["feature_names"]

    if not isinstance(data, pd.DataFrame):
        data = pd.DataFrame(data)

    missing = [
        name
        for name in feature_names
        if name not in data.columns
    ]

    if missing:

        raise ValueError(
            "Caractéristiques manquantes : "
            + ", ".join(missing)
        )

    if "file_name" in data.columns:

        file_names = data["file_name"].astype(str).tolist()

    elif "filepath" in data.columns:

        file_names = data["filepath"].astype(str).tolist()

    else:

        file_names = [
            f"Fichier_{i + 1}"
            for i in range(len(data))
        ]

    X = data[feature_names].copy()

    X = X.apply(
        pd.to_numeric,
        errors="coerce"
    )

    if X.isnull().any().any():

        raise ValueError(
            "Certaines caractéristiques sont manquantes "
            "ou non numériques."
        )

    if not np.isfinite(X.to_numpy()).all():

        raise ValueError(
            "Les caractéristiques contiennent des valeurs infinies."
        )

    X_scaled = bundle["scaler"].transform(X)

    raw_predictions = bundle["model"].predict_proba(
        X_scaled
    )

    positive_index = list(
        bundle["model"].classes_
    ).index(1)

    raw_scores = raw_predictions[:, positive_index]

    calibrated_predictions = (
        bundle["calibrator"].predict_proba(
            raw_scores.reshape(-1, 1)
        )
    )

    calibrated_index = list(
        bundle["calibrator"].classes_
    ).index(1)

    scores = calibrated_predictions[:, calibrated_index]

    config = bundle["config"]

    decision_threshold = config["decision_threshold"]
    medium_threshold = config["medium_threshold"]
    high_threshold = config["high_threshold"]

    def get_risk_level(score):

        if score >= high_threshold:
            return "Élevé"

        elif score >= medium_threshold:
            return "Moyen"

        return "Faible"

    results = pd.DataFrame({

        "file_name": file_names,

        "bug_score": scores,

        "raw_score": raw_scores,

        "risk_level": [
            get_risk_level(score)
            for score in scores
        ],

        "is_bug_predicted": (
            scores >= decision_threshold
        )
    })

    results["features"] = [
        row.to_dict()
        for _, row in X.iterrows()
    ]

    return results.sort_values(
        by="bug_score",
        ascending=False
    ).reset_index(drop=True)


# ============================================================
# 9. ANALYSE DES FICHIERS PYTHON ET DES ARCHIVES ZIP
# ============================================================

def analyze_uploaded_files(uploaded_files):

    if not uploaded_files:

        raise ValueError(
            "Aucun fichier importé."
        )

    records = []

    skipped_files = []

    for uploaded_file in uploaded_files:

        filename = uploaded_file.name.lower()

        # Fichier Python individuel
        if filename.endswith(".py"):

            source = decode_python_file(
                uploaded_file.getvalue()
            )

            result = analyze_python_source(
                source,
                uploaded_file.name
            )

            if result is None:

                skipped_files.append(
                    uploaded_file.name
                )

            else:

                records.append(result)

        # Archive ZIP
        elif filename.endswith(".zip"):

            zip_records, zip_skipped = read_zip_files(
                uploaded_file
            )

            records.extend(zip_records)
            skipped_files.extend(zip_skipped)

        else:

            raise ValueError(
                f"Format non supporté : {uploaded_file.name}. "
                "Formats acceptés : ZIP et PY."
            )

    if not records:

        details = ""

        if skipped_files:
            details = (
                "\nFichiers ignorés : "
                + ", ".join(skipped_files[:10])
            )

        raise ValueError(
            "Aucun fichier Python valide n'a été trouvé. "
            "Vérifiez que votre archive contient des fichiers .py "
            "et que leur syntaxe est analysable."
            + details
        )

    # Construction du DataFrame des caractéristiques
    data = pd.DataFrame(records)

    # Vérification des 23 caractéristiques
    feature_names = get_feature_names()

    missing = [
        name
        for name in feature_names
        if name not in data.columns
    ]

    if missing:

        raise ValueError(
            "Caractéristiques manquantes : "
            + ", ".join(missing)
        )

    # Prédiction avec le bundle existant
    results = predict_dataframe(data)

    # Conserver les informations sur les fichiers ignorés
    results.attrs["skipped_files"] = skipped_files
    results.attrs["analyzed_files"] = len(records)

    return results
