"""
Supervised ML Swing Probability & Market Regime Classifier (scikit-learn Random Forest).
- Trained chronologically (strict 80/20 time-series split — zero lookahead bias) on NSE equities.
- Target label y = 1 if stock gains >= +4.0% within the next 15 trading sessions
  without first breaching a -3.0% stop-loss drawdown.
- Exposes real out-of-sample Accuracy, Precision, Recall, F1, ROC-AUC, and Feature Importances
  for both live inference and VTU BCS515B evaluation reporting.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.config import get_settings
from app.services.quant_engine import compute_atr, compute_rsi, safe_float

logger = logging.getLogger(__name__)

FEATURE_COLS = [
    "close_vs_sma20_pct",
    "close_vs_sma44_pct",
    "sma50_vs_sma200_pct",
    "rsi_14",
    "atr_pct",
    "ret_20d_pct",
    "ret_55d_pct",
    "dist_52w_high_pct",
    "vol_ratio_20d",
    "rs_55d_vs_nifty_pct",
]


def _model_paths() -> tuple[Path, Path]:
    data_dir = Path(__file__).resolve().parent.parent.parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "swing_regime_rf.joblib", data_dir / "swing_regime_metrics.json"


def build_feature_frame(stock_df: pd.DataFrame, nifty_df: pd.DataFrame) -> pd.DataFrame:
    df = stock_df.copy()
    df.index = df.index.normalize()
    df = df[~df.index.duplicated(keep="last")]

    n_close = nifty_df["Close"].copy()
    n_close.index = n_close.index.normalize()
    n_close = n_close[~n_close.index.duplicated(keep="last")]

    df["nifty_close"] = n_close.reindex(df.index).ffill()

    sma20 = df["Close"].rolling(20).mean()
    sma44 = df["Close"].rolling(44).mean()
    sma50 = df["Close"].rolling(50).mean()
    sma200 = df["Close"].rolling(200).mean()
    rsi14 = compute_rsi(df["Close"], 14)
    atr14 = compute_atr(df, 14)
    high_52w = df["High"].rolling(252, min_periods=60).max()
    vol20 = df["Volume"].rolling(20).mean().replace(0, np.nan)

    s_ret55 = df["Close"].pct_change(55)
    n_ret55 = df["nifty_close"].pct_change(55)

    feats = pd.DataFrame(index=df.index)
    feats["close_vs_sma20_pct"] = ((df["Close"] / sma20) - 1.0) * 100.0
    feats["close_vs_sma44_pct"] = ((df["Close"] / sma44) - 1.0) * 100.0
    feats["sma50_vs_sma200_pct"] = ((sma50 / sma200) - 1.0) * 100.0
    feats["rsi_14"] = rsi14
    feats["atr_pct"] = (atr14 / df["Close"]) * 100.0
    feats["ret_20d_pct"] = df["Close"].pct_change(20) * 100.0
    feats["ret_55d_pct"] = s_ret55 * 100.0
    feats["dist_52w_high_pct"] = ((high_52w - df["Close"]) / high_52w) * 100.0
    feats["vol_ratio_20d"] = (df["Volume"] / vol20).clip(0.1, 8.0)
    feats["rs_55d_vs_nifty_pct"] = (((1.0 + s_ret55) / (1.0 + n_ret55)) - 1.0) * 100.0
    return feats


def _build_forward_labels(df: pd.DataFrame, horizon: int = 15, target_pct: float = 0.04, stop_pct: float = 0.03) -> pd.Series:
    """Path-aware swing label: 1 if +4% target hits before -3% stop within 15 trading days."""
    closes = df["Close"].to_numpy(dtype=float)
    highs = df["High"].to_numpy(dtype=float)
    lows = df["Low"].to_numpy(dtype=float)
    n = len(df)
    labels = np.full(n, np.nan)

    for i in range(n - horizon):
        entry = closes[i]
        if entry <= 0:
            continue
        tp = entry * (1.0 + target_pct)
        sl = entry * (1.0 - stop_pct)
        outcome = 0.0
        for j in range(i + 1, i + 1 + horizon):
            if lows[j] <= sl:
                outcome = 0.0
                break
            if highs[j] >= tp:
                outcome = 1.0
                break
        labels[i] = outcome
    return pd.Series(labels, index=df.index)


class SwingRegimeMLModel:
    def __init__(self) -> None:
        self.pipeline: Optional[Pipeline] = None
        self.metrics: Dict[str, Any] = {}
        self._load_if_exists()

    def _load_if_exists(self) -> None:
        model_path, metrics_path = _model_paths()
        if model_path.exists() and metrics_path.exists():
            try:
                self.pipeline = joblib.load(model_path)
                self.metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            except Exception as exc:
                logger.warning("Failed to load cached ML model: %s", exc)

    def train_on_datasets(self, stock_frames: Dict[str, pd.DataFrame], nifty_df: pd.DataFrame) -> Dict[str, Any]:
        frames: List[pd.DataFrame] = []
        for sym, df in stock_frames.items():
            if df is None or len(df) < 260:
                continue
            f = build_feature_frame(df, nifty_df)
            f["target"] = _build_forward_labels(df)
            f["symbol"] = sym
            frames.append(f.dropna(subset=FEATURE_COLS + ["target"]))

        if not frames:
            raise ValueError("No valid NSE datasets with >= 260 daily bars available for ML training.")

        full = pd.concat(frames).sort_index()
        split_idx = int(len(full) * 0.80)
        train_df = full.iloc[:split_idx]
        test_df = full.iloc[split_idx:]

        X_train, y_train = train_df[FEATURE_COLS], train_df["target"].astype(int)
        X_test, y_test = test_df[FEATURE_COLS], test_df["target"].astype(int)

        pipe = Pipeline(
            steps=[
                ("scaler", StandardScaler()),
                (
                    "rf",
                    RandomForestClassifier(
                        n_estimators=200,
                        max_depth=6,
                        min_samples_leaf=15,
                        class_weight="balanced",
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
        pipe.fit(X_train, y_train)

        preds = pipe.predict(X_test)
        probs = pipe.predict_proba(X_test)[:, 1]
        roc = float(roc_auc_score(y_test, probs)) if len(np.unique(y_test)) > 1 else 0.5

        importances = pipe.named_steps["rf"].feature_importances_
        feat_imp = sorted(
            [{"feature": c, "importance": round(float(imp), 4)} for c, imp in zip(FEATURE_COLS, importances)],
            key=lambda x: x["importance"],
            reverse=True,
        )

        metrics = {
            "model_type": "RandomForestClassifier (scikit-learn, chronological 80/20 split)",
            "symbols_trained": sorted(list(stock_frames.keys())),
            "train_samples": int(len(train_df)),
            "test_samples": int(len(test_df)),
            "positive_class_rate_pct": safe_float(y_test.mean() * 100.0),
            "accuracy_pct": safe_float(accuracy_score(y_test, preds) * 100.0),
            "precision_pct": safe_float(precision_score(y_test, preds, zero_division=0) * 100.0),
            "recall_pct": safe_float(recall_score(y_test, preds, zero_division=0) * 100.0),
            "f1_score": safe_float(f1_score(y_test, preds, zero_division=0), digits=3),
            "roc_auc": safe_float(roc, digits=3),
            "feature_importances": feat_imp,
        }

        model_path, metrics_path = _model_paths()
        joblib.dump(pipe, model_path)
        metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

        self.pipeline = pipe
        self.metrics = metrics
        return metrics

    def predict_latest(self, stock_df: pd.DataFrame, nifty_df: pd.DataFrame) -> Dict[str, Any]:
        if self.pipeline is None:
            return {"trained": False, "ml_swing_probability_pct": None, "ml_signal": "MODEL_NOT_TRAINED"}

        feats = build_feature_frame(stock_df, nifty_df).dropna(subset=FEATURE_COLS)
        if feats.empty:
            return {"trained": True, "ml_swing_probability_pct": None, "ml_signal": "INSUFFICIENT_BARS"}

        latest = feats.iloc[[-1]][FEATURE_COLS]
        prob = float(self.pipeline.predict_proba(latest)[0][1]) * 100.0
        signal = "HIGH_PROBABILITY_SWING" if prob >= 58.0 else ("NEUTRAL_WATCH" if prob >= 45.0 else "LOW_PROBABILITY_AVOID")
        return {
            "trained": True,
            "ml_swing_probability_pct": safe_float(prob),
            "ml_signal": signal,
            "model_roc_auc": self.metrics.get("roc_auc"),
        }


ml_regime_model = SwingRegimeMLModel()