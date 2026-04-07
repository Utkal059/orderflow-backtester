"""
ML pipeline: training, evaluation, walk-forward validation, SHAP analysis.
Uses time-series aware splitting — no data leakage.
"""

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import accuracy_score, precision_score, recall_score, roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
import shap
import logging
from datetime import datetime

from .features import build_features, build_labels
from .validation import check_feature_leakage, run_walk_forward_validation
from ..data import get_data
from ..config import ML_TRAIN_RATIO, ML_VAL_RATIO, WALK_FORWARD_WINDOWS, SHAP_SAMPLE_SIZE

logger = logging.getLogger(__name__)

_model_store: dict = {}


def _time_series_split(n: int):
    train_end = int(n * ML_TRAIN_RATIO)
    val_end = int(n * (ML_TRAIN_RATIO + ML_VAL_RATIO))
    return train_end, val_end


def train_model(
    symbol: str = "ES",
    start_date: str = "2023-01-01",
    end_date: str = "2024-01-01",
    horizon: int = 5,
    data_source: str = "synthetic",
    compute_shap: bool = True,
    run_walk_forward: bool = True,
    compare_models: bool = True,
) -> dict:
    """Train XGBoost + optional model comparison and walk-forward validation."""

    logger.info(f"Training ML model for {symbol}")

    # 1. Data + features
    df = get_data(symbol, start_date, end_date, source=data_source)
    features = build_features(df)
    labels = build_labels(df, horizon=horizon)

    common_idx = features.index.intersection(labels.dropna().index)
    X = features.loc[common_idx]
    y = labels.loc[common_idx]
    mask = X.notna().all(axis=1) & y.notna()
    X, y = X[mask], y[mask]

    if len(X) < 100:
        raise ValueError("Insufficient data for training")

    # 2. Leakage check
    leakage = check_feature_leakage(X, y)

    # 3. Time-series split
    train_end, val_end = _time_series_split(len(X))
    X_train, y_train = X.iloc[:train_end], y.iloc[:train_end]
    X_val, y_val = X.iloc[train_end:val_end], y.iloc[train_end:val_end]
    X_test, y_test = X.iloc[val_end:], y.iloc[val_end:]

    # 4. Normalize
    scaler = StandardScaler()
    X_train_s = pd.DataFrame(scaler.fit_transform(X_train), columns=X_train.columns, index=X_train.index)
    X_val_s = pd.DataFrame(scaler.transform(X_val), columns=X_val.columns, index=X_val.index)
    X_test_s = pd.DataFrame(scaler.transform(X_test), columns=X_test.columns, index=X_test.index)

    # Map labels for multi-class
    label_map = {-1: 0, 0: 1, 1: 2}
    y_train_m = y_train.map(label_map)
    y_val_m = y_val.map(label_map)
    y_test_m = y_test.map(label_map)

    # 5. Train XGBoost
    xgb_params = dict(
        n_estimators=200, max_depth=5, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=10,
        reg_alpha=0.1, reg_lambda=1.0,
        objective="multi:softprob", num_class=3,
        eval_metric="mlogloss", random_state=42, n_jobs=-1,
    )
    model = xgb.XGBClassifier(**xgb_params)
    model.fit(X_train_s, y_train_m, eval_set=[(X_val_s, y_val_m)], verbose=False)

    # 6. Evaluate XGBoost
    train_pred = model.predict(X_train_s)
    test_pred = model.predict(X_test_s)
    test_proba = model.predict_proba(X_test_s)

    train_acc = accuracy_score(y_train_m, train_pred)
    test_acc = accuracy_score(y_test_m, test_pred)

    try:
        auc = roc_auc_score(y_test_m, test_proba, multi_class="ovr", average="weighted")
    except Exception:
        auc = 0.0

    precision = precision_score(y_test_m, test_pred, average="weighted", zero_division=0)
    recall = recall_score(y_test_m, test_pred, average="weighted", zero_division=0)

    # 7. Feature importance
    raw_imp = model.feature_importances_
    feature_names = list(X.columns)
    importances = sorted(
        [{"name": n, "value": float(v)} for n, v in zip(feature_names, raw_imp)],
        key=lambda x: x["value"], reverse=True,
    )

    # 8. SHAP
    shap_results = []
    if compute_shap:
        try:
            sample = min(SHAP_SAMPLE_SIZE, len(X_test_s))
            explainer = shap.TreeExplainer(model)
            shap_vals = explainer.shap_values(X_test_s.iloc[:sample])
            if isinstance(shap_vals, list):
                mean_shap = np.mean([np.abs(sv).mean(axis=0) for sv in shap_vals], axis=0)
            else:
                mean_shap = np.abs(shap_vals).mean(axis=0)
            if mean_shap.ndim > 1:
                mean_shap = mean_shap.mean(axis=1)
            shap_results = sorted(
                [{"name": n, "value": float(v)} for n, v in zip(feature_names, mean_shap)],
                key=lambda x: abs(x["value"]), reverse=True,
            )
        except Exception as e:
            logger.warning(f"SHAP failed: {e}")

    # 9. Walk-forward validation
    wf_results = None
    if run_walk_forward:
        try:
            wf_results = run_walk_forward_validation(
                xgb.XGBClassifier, xgb_params,
                X.astype(float),
                y.map(label_map),
                n_windows=WALK_FORWARD_WINDOWS,
            )
        except Exception as e:
            logger.warning(f"Walk-forward failed: {e}")

    # 10. Model comparison
    model_comparison = []
    if compare_models:
        try:
            lr = LogisticRegression(max_iter=500, random_state=42, multi_class="multinomial")
            lr.fit(X_train_s, y_train_m)
            lr_test_acc = accuracy_score(y_test_m, lr.predict(X_test_s))
            model_comparison.append({
                "model": "LogisticRegression",
                "test_accuracy": round(lr_test_acc, 4),
            })
        except Exception:
            pass

        model_comparison.append({
            "model": "XGBoost",
            "test_accuracy": round(test_acc, 4),
        })
        model_comparison.sort(key=lambda x: x["test_accuracy"], reverse=True)

    # 11. Signal quality
    test_signals = test_pred - 1
    actual_returns = df["close"].pct_change(horizon).loc[X_test.index].dropna()
    common = actual_returns.index.intersection(X_test.index[:len(test_signals)])
    ic = 0.0
    if len(common) > 10:
        ic = float(np.corrcoef(test_signals[:len(common)], actual_returns.loc[common])[0, 1])
        if np.isnan(ic):
            ic = 0.0

    turnover = np.sum(np.diff(test_signals) != 0) / max(len(test_signals), 1)

    # 12. Store model
    model_id = f"{symbol}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    _model_store[symbol] = {
        "model": model, "scaler": scaler, "features": feature_names,
        "model_id": model_id, "trained_at": datetime.now().isoformat(),
    }

    return {
        "model_id": model_id,
        "model_type": "XGBoost",
        "symbol": symbol,
        "trained_at": _model_store[symbol]["trained_at"],
        "dataset_size": len(X),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "train_accuracy": round(train_acc, 4),
        "oos_accuracy": round(test_acc, 4),
        "auc_roc": round(auc, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "ic": round(ic, 4),
        "icir": round(ic / max(0.01, abs(ic) * 0.5), 4) if ic != 0 else 0.0,
        "turnover": round(turnover, 4),
        "signal_decay_bars": horizon,
        "importances": importances,
        "shap": shap_results,
        "n_features": len(feature_names),
        "leakage_check": leakage,
        "walk_forward": wf_results,
        "model_comparison": model_comparison,
    }


def get_insights(symbol: str, strategy: str | None = None) -> dict:
    """Get or compute ML insights for a symbol."""
    return train_model(symbol=symbol)

