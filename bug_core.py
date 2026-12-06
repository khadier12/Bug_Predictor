"""Logique d'analyse de Bug Predictor (sans interface) : lecture du ZIP, caractéristiques, prédiction."""
import ast
import json
import os
import re
import sys
import warnings
import zipfile
from pathlib import Path, PurePosixPath

import joblib
import numpy as np
import pandas as pd
from xgboost import XGBClassifier

MODELS_PATH = Path(os.environ.get("BUG_PREDICTOR_MODELS", "/content/drive/MyDrive/Bug_Predictor/models"))
IGNORED_DIRS = {".git", "venv", ".venv", "env", "__pycache__", "site-packages", "node_modules", "__MACOSX"}
MAX_FILE_BYTES = 1_000_000

# ------------------------------------------------------------------ caractéristiques (comme à l'entraînement)
LONG_FUNCTION_LINES = 50
AST_FEATURES = ["n_imports", "n_external_imports", "n_modules", "n_functions",
                "n_classes", "n_methods", "n_long_functions", "n_if", "n_elif",
                "n_for", "n_while", "n_try", "n_except", "n_return"]
FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
TRY_NODES = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)


def extract_ast_features(source):
    result = dict.fromkeys(AST_FEATURES, 0)
    result["parse_error"] = 0
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        result["parse_error"] = 1
        return result

    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            result["n_imports"] += 1
            names = [a.name.split(".")[0] for a in node.names]
            modules.update(names)
            result["n_external_imports"] += any(n not in sys.stdlib_module_names for n in names)
        elif isinstance(node, ast.ImportFrom):
            result["n_imports"] += 1
            name = (node.module or "").split(".")[0]
            modules.add("." * node.level + name)
            if node.level == 0:
                result["n_external_imports"] += name not in sys.stdlib_module_names
        elif isinstance(node, FUNCTION_NODES):
            result["n_functions"] += 1
            result["n_long_functions"] += (node.end_lineno - node.lineno + 1) > LONG_FUNCTION_LINES
        elif isinstance(node, ast.ClassDef):
            result["n_classes"] += 1
            result["n_methods"] += sum(isinstance(c, FUNCTION_NODES) for c in node.body)
        elif isinstance(node, ast.If):
            result["n_if"] += 1
            child = node.orelse
            if (len(child) == 1 and isinstance(child[0], ast.If)
                    and child[0].col_offset == node.col_offset):
                result["n_elif"] += 1
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            result["n_for"] += 1
        elif isinstance(node, ast.While):
            result["n_while"] += 1
        elif isinstance(node, TRY_NODES):
            result["n_try"] += 1
        elif isinstance(node, ast.ExceptHandler):
            result["n_except"] += 1
        elif isinstance(node, ast.Return):
            result["n_return"] += 1

    result["n_if"] -= result["n_elif"]
    result["n_modules"] = len(modules)
    return result


def extract_features(source):
    source = source if isinstance(source, str) else ""
    lines = source.splitlines()
    lengths = [len(line) for line in lines]
    n_blank = sum(not line.strip() for line in lines)
    n_comments = sum(line.lstrip().startswith("#") for line in lines)
    result = {
        "n_chars": len(source),
        "n_lines": len(lines),
        "n_nonempty_lines": len(lines) - n_blank,
        "n_blank_lines": n_blank,
        "avg_line_length": float(np.mean(lengths)) if lengths else 0.0,
        "max_line_length": max(lengths, default=0),
        "n_comment_lines": n_comments,
        "comment_ratio": n_comments / max(len(lines), 1),
        "n_tabs": source.count("\t"),
        "n_todo": len(re.findall(r"(?i)TODO|FIXME|XXX", source)),
    }
    result.update(extract_ast_features(source))
    return result


# ------------------------------------------------------------------ lecture du projet (ZIP)
def read_zip(zip_source):
    """Lit un ZIP et renvoie (liste des fichiers .py, infos). Ignore .git, venv, __pycache__..."""
    entries, ignored, other = [], 0, 0
    with zipfile.ZipFile(zip_source) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            parts = PurePosixPath(info.filename).parts
            if IGNORED_DIRS & set(parts):
                ignored += 1
                continue
            if not info.filename.endswith(".py"):
                other += 1
                continue
            if info.file_size > MAX_FILE_BYTES:
                source = None
            else:
                source = archive.read(info).decode("utf-8", errors="replace")
            entries.append({"chemin": info.filename, "taille": info.file_size, "source": source})
    return entries, {"ignores": ignored, "non_python": other}


def _display_paths(paths):
    """Retire le dossier racine commun (ex. « mon_projet/ ») pour un affichage plus lisible."""
    split = [PurePosixPath(p).parts for p in paths]
    if split and all(len(s) > 1 for s in split) and len({s[0] for s in split}) == 1:
        return ["/".join(s[1:]) for s in split]
    return ["/".join(s) for s in split]


def analyse_entries(entries):
    """Ajoute le statut et les caractéristiques de chaque fichier ; renvoie un tableau."""
    rows = []
    shown = _display_paths([e["chemin"] for e in entries])
    for entry, path in zip(entries, shown):
        source = entry["source"]
        entry["features"] = None
        if source is None:
            statut, raison = "Trop volumineux", f"plus de {MAX_FILE_BYTES // 1000} Ko"
        elif not source.strip():
            statut, raison = "Vide", "fichier vide"
        else:
            features = extract_features(source)
            if features["parse_error"]:
                statut, raison = "Non analysable", "erreur de syntaxe Python"
            else:
                statut, raison, entry["features"] = "À analyser", "", features
        folder = str(PurePosixPath(path).parent)
        rows.append({
            "fichier": path,
            "dossier": "(racine)" if folder == "." else folder,
            "taille_Ko": round(entry["taille"] / 1024, 1),
            "lignes": len(source.splitlines()) if source else 0,
            "statut": statut,
            "raison": raison,
        })
    return pd.DataFrame(rows, columns=["fichier", "dossier", "taille_Ko", "lignes", "statut", "raison"])


# ------------------------------------------------------------------ prédiction (XGBoost final)
def to_logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p)).reshape(-1, 1)


def load_model_bundle():
    config = json.loads((MODELS_PATH / "final_config.json").read_text())
    if config["model"] != "xgboost":
        raise ValueError(f"Le modèle final est « {config['model']} » ; l'application utilise XGBoost.")
    model = XGBClassifier()
    model.load_model(MODELS_PATH / "xgboost.json")
    return {
        "model": model,
        "calibrator": joblib.load(MODELS_PATH / "calibrator.joblib"),
        "scaler": joblib.load(MODELS_PATH / "scaler.joblib"),
        "names": json.loads((MODELS_PATH / "features.json").read_text()),
        "config": config,
    }


def risk_level(p, config):
    if p >= config["high_threshold"]:
        return "Élevé"
    if p >= config["medium_threshold"]:
        return "Moyen"
    return "Faible"


def predict_entries(entries, bundle):
    """Renvoie {chemin: probabilité calibrée} pour les fichiers au statut « À analyser »."""
    todo = [e for e in entries if e.get("features")]
    if not todo:
        return {}
    X = pd.DataFrame([[e["features"][n] for n in bundle["names"]] for e in todo], columns=bundle["names"])
    X = bundle["scaler"].transform(X).astype("float32")
    raw = bundle["model"].predict_proba(X)[:, 1]
    calibrated = bundle["calibrator"].predict_proba(to_logit(raw))[:, 1]
    return {e["chemin"]: float(p) for e, p in zip(todo, calibrated)}
