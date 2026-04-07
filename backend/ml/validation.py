"""
Walk-forward validation and feature leakage detection.
Critical for credible ML in finance — standard CV causes lookahead bias.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score
import logging

logger = logging.getLogger(__name__)


def walk_forward_split(n: int, n_windows: int = 5, train_pct: float = 0.7):
    """
    Generate walk-forward train/test splits.
    Each window: train on historical, test on next unseen period.
    Windows advance through time with NO overlap in test sets.

    Yields: (train_indices, test_indices) for each window
    """
    window_size = n // n_windows
    min_train = max(int(n * 0.3), 100)

    for w in range(n_windows):
        test_start = (w + 1) * window_size - window_size // 3
        test_end = min(test_start + window_size // 3, n)
        train_end = test_start

        if train_end < min_train:
            continue
        if test_end <= test_start:
            continue

        train_idx = list(range(0, train_end))
        test_idx = list(range(test_start, test_end))

        yield train_idx, test_idx


def check_feature_leakage(X: pd.DataFrame, y: pd.Series) -> dict:
    """
    Check for potential feature leakage.
    Returns warnings for features that are suspiciously correlated with the target.
    """
    warnings = []
    leakage_score = 0

    for col in X.columns:
        # Check correlation with target
        corr = X[col].corr(y)
        if abs(corr) > 0.8:
            warnings.append({
                "feature": col,
                "correlation": round(corr, 4),
                "severity": "HIGH",
                "reason": f"Suspiciously high correlation ({corr:.3f}) with target",
            })
            leakage_score += 3
        elif abs(corr) > 0.5:
            warnings.append({
                "feature": col,
                "correlation": round(corr, 4),
                "severity": "MEDIUM",
                "reason": f"High correlation ({corr:.3f}) — verify this is point-in-time",
            })
            leakage_score += 1

        # Check for perfect predictors (usually a bug)
        unique_ratio = X[col].nunique() / len(X)
        if unique_ratio < 0.01 and abs(corr) > 0.3:
            warnings.append({
                "feature": col,
                "severity": "MEDIUM",
                "reason": f"Very low cardinality ({X[col].nunique()} unique values) with target correlation",
            })

    return {
        "leakage_score": leakage_score,
        "clean": leakage_score == 0,
        "warnings": warnings,
    }


def run_walk_forward_validation(
    model_class,
    model_params: dict,
    X: pd.DataFrame,
    y: pd.Series,
    n_windows: int = 5,
) -> dict:
    """
    Run walk-forward validation.
    Returns per-window metrics and aggregate statistics.
    """
    from sklearn.preprocessing import StandardScaler

    results = []

    for i, (train_idx, test_idx) in enumerate(walk_forward_split(len(X), n_windows)):
        X_train = X.iloc[train_idx]
        y_train = y.iloc[train_idx]
        X_test = X.iloc[test_idx]
        y_test = y.iloc[test_idx]

        # Normalize
        scaler = StandardScaler()
        X_train_s = pd.DataFrame(
            scaler.fit_transform(X_train), columns=X_train.columns, index=X_train.index
        )
        X_test_s = pd.DataFrame(
            scaler.transform(X_test), columns=X_test.columns, index=X_test.index
        )

        # Train
        model = model_class(**model_params)
        model.fit(X_train_s, y_train)

        # Evaluate
        train_pred = model.predict(X_train_s)
        test_pred = model.predict(X_test_s)

        train_acc = accuracy_score(y_train, train_pred)
        test_acc = accuracy_score(y_test, test_pred)

        results.append({
            "window": i + 1,
            "train_size": len(train_idx),
            "test_size": len(test_idx),
            "train_accuracy": round(train_acc, 4),
            "test_accuracy": round(test_acc, 4),
            "overfit_ratio": round(train_acc / max(test_acc, 0.01), 4),
        })

        logger.info(
            f"WF window {i+1}: train_acc={train_acc:.3f}, test_acc={test_acc:.3f}, "
            f"overfit={train_acc/max(test_acc, 0.01):.2f}x"
        )

    # Aggregate
    test_accs = [r["test_accuracy"] for r in results]
    overfit_ratios = [r["overfit_ratio"] for r in results]

    return {
        "windows": results,
        "mean_test_accuracy": round(float(np.mean(test_accs)), 4) if test_accs else 0,
        "std_test_accuracy": round(float(np.std(test_accs)), 4) if test_accs else 0,
        "mean_overfit_ratio": round(float(np.mean(overfit_ratios)), 4) if overfit_ratios else 0,
        "stable": bool(np.std(test_accs) < 0.05) if len(test_accs) > 1 else False,
    }

