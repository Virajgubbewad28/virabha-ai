"""
Train Virabha AI's Random Forest Swing Probability Classifier on live NSE history.
Run from backend/:
    PYTHONPATH=. python3 scripts/train_ml_model.py
"""

import asyncio
import json

from app.services.market_data import fetch_daily_ohlcv
from app.services.ml_regime import ml_regime_model

TRAIN_UNIVERSE = [
    "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN",
    "SUNPHARMA", "CIPLA", "TVSMOTOR", "M&M", "DLF", "BAJFINANCE",
]


async def main() -> None:
    print("Fetching NIFTY 50 benchmark...")
    nifty_df, _, _, _ = await fetch_daily_ohlcv("NIFTY50")

    frames = {}
    for sym in TRAIN_UNIVERSE:
        try:
            df, src, _, _ = await fetch_daily_ohlcv(sym)
            frames[sym] = df
            print(f"  Loaded {sym}: {len(df)} sessions ({src})")
        except Exception as exc:
            print(f"  Skipped {sym}: {exc}")

    metrics = ml_regime_model.train_on_datasets(frames, nifty_df)
    print("\n=== Virabha AI Random Forest Evaluation (Chronological Holdout) ===")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    asyncio.run(main())