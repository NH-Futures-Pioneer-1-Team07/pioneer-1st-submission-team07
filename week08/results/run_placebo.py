"""10,000회 날짜 셔플 플라시보 검정 재현 스크립트.

사용 예:
    python results/run_placebo.py \
        --daily results/daily.csv \
        --db ../pioneer-1st-code-team07/backend/alt_hedge/snapshots/alt_hedge_inputs_2026-11-30.sqlite \
        --out results/placebo_summary.csv
"""

from __future__ import annotations

import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import numpy as np
import pandas as pd


def run_placebo(daily_path: Path, db_path: Path, n_runs: int = 10000, seed: int = 42) -> pd.DataFrame:
    daily = pd.read_csv(daily_path)
    strategy = daily[daily["strategy"] == "strategy"].set_index("date")
    base = daily[daily["strategy"].isin(["h_base_only", "h_mkt_only"])].set_index("date")

    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        market = pd.read_sql("SELECT date, spot_open, spot_close FROM market_daily", conn).set_index("date")
        fut = pd.read_sql("SELECT date, fut_code, expiry, open, close FROM futures_daily", conn)

    market = market.reindex(strategy.index)
    monthly = fut[fut["fut_code"] != "CONT"].drop_duplicates(["date", "expiry"]).set_index(["date", "expiry"])
    continuous = fut[fut["fut_code"] == "CONT"].drop_duplicates(["date", "expiry"]).set_index(["date", "expiry"])

    size = strategy["n_intraday"].to_numpy(float)
    unit = np.empty(len(strategy))
    for i, (day, row) in enumerate(strategy.iterrows()):
        if size[i]:
            unit[i] = (row["intraday_pnl"] - row["intraday_cost"]) / size[i]
            continue
        prices = market.loc[day, ["spot_open", "spot_close"]]
        for feed in (monthly, continuous):
            if (day, row["expiry"]) in feed.index:
                quote = feed.loc[(day, row["expiry"]), ["open", "close"]]
                if quote.notna().all():
                    prices = quote
                    break
        o, c = prices.to_numpy(float)
        unit[i] = 10.0 * (o - c) - 0.005 * (o + c)

    base_pnl = base["total_pnl"].to_numpy(float)
    prior_equity = (base["equity"] / (1.0 + base["ret"])).to_numpy(float)
    actual_vol = float(np.std(strategy["ret"].to_numpy(float), ddof=1) * np.sqrt(252) * 100.0)
    actual_net_pnl = float((strategy["intraday_pnl"] - strategy["intraday_cost"]).sum())
    train_mask = strategy.index < "2025"

    rng = np.random.default_rng(seed)
    rows = []
    for mode, stratified in (("full_shuffle", False), ("stratified_train_valid", True)):
        vols = np.empty(n_runs)
        nets = np.empty(n_runs)
        for j in range(n_runs):
            if stratified:
                perm = np.empty_like(size)
                perm[train_mask] = rng.permutation(size[train_mask])
                perm[~train_mask] = rng.permutation(size[~train_mask])
            else:
                perm = rng.permutation(size)
            contrib = perm * unit
            vols[j] = np.std((base_pnl + contrib) / prior_equity, ddof=1) * np.sqrt(252) * 100.0
            nets[j] = contrib.sum()
        rows.append(
            {
                "mode": mode,
                "runs": n_runs,
                "seed": seed,
                "actual_ann_vol_pct": round(actual_vol, 4),
                "shuffle_ann_vol_mean_pct": round(float(vols.mean()), 4),
                "shuffle_ann_vol_p05_pct": round(float(np.percentile(vols, 5)), 4),
                "ann_vol_one_sided_p": round(float(np.mean(vols <= actual_vol)), 4),
                "actual_intraday_net_pnl_krw": round(actual_net_pnl, 1),
                "shuffle_intraday_net_pnl_mean_krw": round(float(nets.mean()), 1),
                "intraday_net_pnl_one_sided_p": round(float(np.mean(nets >= actual_net_pnl)), 4),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--daily", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    out_df = run_placebo(args.daily, args.db, n_runs=args.runs, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(args.out, index=False)
    print(out_df.to_string(index=False))


if __name__ == "__main__":
    main()
