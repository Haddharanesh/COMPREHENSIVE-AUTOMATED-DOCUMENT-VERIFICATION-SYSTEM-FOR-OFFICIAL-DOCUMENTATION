"""Train Random Forest risk classifier.

Usage:
  python -m app.ml.train_risk_classifier --dataset datasets/risk_features.csv
  python -m app.ml.train_risk_classifier --synthetic  # generate demo training data
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


FEATURE_NAMES = [
    "font_score",
    "layout_score",
    "colour_score",
    "texture_score",
    "ela_score",
    "cnn_manipulated_prob",
    "ocr_validation_score",
    "missing_field_ratio",
    "format_fail_flag",
    "date_fail_flag",
]


def generate_synthetic(n: int = 600, seed: int = 42):
    rng = np.random.default_rng(seed)
    X = []
    y = []
    for _ in range(n):
        label = int(rng.choice([0, 1, 2], p=[0.45, 0.35, 0.20]))
        if label == 0:
            base = rng.normal(0.15, 0.08, size=len(FEATURE_NAMES))
        elif label == 1:
            base = rng.normal(0.4, 0.12, size=len(FEATURE_NAMES))
        else:
            base = rng.normal(0.7, 0.12, size=len(FEATURE_NAMES))
        base = np.clip(base, 0, 1)
        base[-2] = float(rng.random() < (0.05 + 0.2 * label))
        base[-1] = float(rng.random() < (0.05 + 0.25 * label))
        X.append(base)
        y.append(label)
    return np.array(X, dtype=np.float64), np.array(y, dtype=np.int64)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train risk Random Forest")
    parser.add_argument("--dataset", type=Path, default=None, help="CSV with feature columns + label")
    parser.add_argument("--synthetic", action="store_true", help="Train on synthetic labelled features")
    parser.add_argument("--output-dir", type=Path, default=Path("trained_models"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    import joblib
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import (
        classification_report,
        confusion_matrix,
        f1_score,
        precision_score,
        recall_score,
    )
    from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

    from app.ml.risk_classifier import METRICS_FILENAME, MODEL_FILENAME

    if args.dataset and args.dataset.exists():
        import csv

        rows = list(csv.DictReader(args.dataset.open(encoding="utf-8")))
        X = np.array([[float(r[c]) for c in FEATURE_NAMES] for r in rows], dtype=np.float64)
        label_map = {"Low Risk": 0, "Medium Risk": 1, "High Risk": 2, "0": 0, "1": 1, "2": 2}
        y = np.array([label_map[str(r["label"])] for r in rows], dtype=np.int64)
    elif args.synthetic:
        X, y = generate_synthetic(seed=args.seed)
        print("Training on synthetic labelled feature vectors (for bootstrap only).")
    else:
        raise SystemExit("Provide --dataset CSV or --synthetic")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=args.seed, stratify=y
    )

    clf = RandomForestClassifier(
        n_estimators=200,
        max_depth=12,
        class_weight="balanced",
        random_state=args.seed,
        n_jobs=-1,
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=args.seed)
    cv_scores = cross_val_score(clf, X_train, y_train, cv=cv, scoring="f1_weighted")
    clf.fit(X_train, y_train)
    y_pred = clf.predict(X_test)

    metrics = {
        "precision": float(precision_score(y_test, y_pred, average="weighted", zero_division=0)),
        "recall": float(recall_score(y_test, y_pred, average="weighted", zero_division=0)),
        "f1_score": float(f1_score(y_test, y_pred, average="weighted", zero_division=0)),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "classification_report": classification_report(
            y_test,
            y_pred,
            target_names=["Low Risk", "Medium Risk", "High Risk"],
            zero_division=0,
        ),
        "cv_f1_mean": float(cv_scores.mean()),
        "cv_f1_std": float(cv_scores.std()),
        "feature_importances": {
            name: round(float(v), 4) for name, v in zip(FEATURE_NAMES, clf.feature_importances_)
        },
        "train_size": int(len(X_train)),
        "test_size": int(len(X_test)),
        "synthetic": bool(args.synthetic),
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(clf, args.output_dir / MODEL_FILENAME)
    (args.output_dir / METRICS_FILENAME).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"Saved model to {args.output_dir / MODEL_FILENAME}")
    print(json.dumps({k: metrics[k] for k in ('precision', 'recall', 'f1_score', 'cv_f1_mean', 'confusion_matrix')}, indent=2))


if __name__ == "__main__":
    main()
