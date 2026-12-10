"""Train and evaluate Phase 3 ML baselines for 24h, 48h, and 72h horizons.

Models
------
1. Seasonal Naive (24h & 168h): simple floor benchmark.
2. Ridge Regression (StandardScaler fitted on train only): linear baseline.
3. LightGBM (Optuna-tuned + P10/P50/P90 quantile models).
4. XGBoost (Optuna-tuned).

All experiments are logged to MLflow, trained models saved under models/,
test-set predictions saved under data/processed/, and metrics written to
reports/ml_baseline_metrics.json.

Usage:
    python -m src.models.train_ml_baselines
    python -m src.models.train_ml_baselines --n-trials 20
"""

from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import joblib
import lightgbm as lgb
import mlflow
import numpy as np
import optuna
import pandas as pd
import xgboost as xgb
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from src.features.build_features import time_ordered_split
from src.models.metrics import (
    compute_point_metrics,
    compute_quantile_metrics,
    rmse_improvement_pct,
)
from src.utils.config import ROOT, load_config, path_from_config

optuna.logging.set_verbosity(optuna.logging.WARNING)
warnings.filterwarnings("ignore", category=UserWarning)

NON_FEATURE_COLS = {"target", "horizon"}


def get_feature_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if c not in NON_FEATURE_COLS]


def tune_lightgbm(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    n_trials: int,
    seed: int,
    n_jobs: int = 4,
) -> tuple[lgb.LGBMRegressor, dict]:
    def objective(trial: optuna.Trial) -> float:
        params = {
            "objective": "regression",
            "metric": "rmse",
            "n_estimators": 1200,
            "learning_rate": trial.suggest_float("learning_rate", 0.015, 0.12, log=True),
            "num_leaves": trial.suggest_int("num_leaves", 15, 95),
            "max_depth": trial.suggest_int("max_depth", 4, 10),
            "min_child_samples": trial.suggest_int("min_child_samples", 20, 150),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "subsample_freq": 1,
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
            "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 10.0, log=True),
            "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 10.0, log=True),
            "random_state": seed,
            "n_jobs": n_jobs,
            "verbose": -1,
        }
        model = lgb.LGBMRegressor(**params)
        model.fit(
            X_train,
            y_train,
            eval_set=[(X_val, y_val)],
            callbacks=[lgb.early_stopping(40, verbose=False)],
        )
        preds = model.predict(X_val)
        return float(np.sqrt(np.mean((y_val.values - preds) ** 2)))

    study = optuna.create_study(
        direction="minimize", sampler=optuna.samplers.TPESampler(seed=seed)
    )
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

    best_params = {
        "objective": "regression",
        "metric": "rmse",
        "n_estimators": 1500,
        "subsample_freq": 1,
        "random_state": seed,
        "n_jobs": n_jobs,
        "verbose": -1,
        **study.best_params,
    }
    best_model = lgb.LGBMRegressor(**best_params)
    best_model.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        callbacks=[lgb.early_stopping(50, verbose=False)],
    )
    best_params["best_iteration"] = int(best_model.best_iteration_)
    return best_model, best_params


def train_lightgbm_quantiles(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    base_params: dict,
    quantiles: list[float],
) -> dict[float, lgb.LGBMRegressor]:
    models = {}
    clean_base = {
        k: v for k, v in base_params.items() if k not in {"objective", "metric", "best_iteration"}
    }
    for q in quantiles:
        q_model = lgb.LGBMRegressor(
            objective="quantile",
            alpha=q,
            metric="quantile",
            **clean_base,
        )
        q_model.fit(
            X_train,
            y_train,
            eval_set=[(X_val, y_val)],
            callbacks=[lgb.early_stopping(50, verbose=False)],
        )
        models[q] = q_model
    return models


def tune_xgboost(
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_val: pd.DataFrame,
    y_val: pd.Series,
    n_trials: int,
    seed: int,
    n_jobs: int = 4,
) -> tuple[xgb.XGBRegressor, dict]:
    def objective(trial: optuna.Trial) -> float:
        params = {
            "objective": "reg:squarederror",
            "eval_metric": "rmse",
            "tree_method": "hist",
            "n_estimators": 1200,
            "early_stopping_rounds": 40,
            "learning_rate": trial.suggest_float("learning_rate", 0.015, 0.12, log=True),
            "max_depth": trial.suggest_int("max_depth", 3, 9),
            "min_child_weight": trial.suggest_float("min_child_weight", 5.0, 100.0, log=True),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
            "reg_alpha": trial.suggest_float("reg_alpha", 1e-3, 10.0, log=True),
            "reg_lambda": trial.suggest_float("reg_lambda", 1e-3, 10.0, log=True),
            "random_state": seed,
            "n_jobs": n_jobs,
        }
        model = xgb.XGBRegressor(**params)
        model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=False)
        preds = model.predict(X_val)
        return float(np.sqrt(np.mean((y_val.values - preds) ** 2)))

    study = optuna.create_study(
        direction="minimize", sampler=optuna.samplers.TPESampler(seed=seed)
    )
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)

    best_params = {
        "objective": "reg:squarederror",
        "eval_metric": "rmse",
        "tree_method": "hist",
        "n_estimators": 1500,
        "early_stopping_rounds": 50,
        "random_state": seed,
        "n_jobs": n_jobs,
        **study.best_params,
    }
    best_model = xgb.XGBRegressor(**best_params)
    best_model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=False)
    best_params["best_iteration"] = int(best_model.best_iteration)
    return best_model, best_params


def log_mlflow_run(
    run_name: str,
    horizon: int,
    model_name: str,
    params: dict,
    val_metrics: dict,
    test_metrics: dict,
) -> None:
    with mlflow.start_run(run_name=run_name):
        mlflow.log_params({"horizon": horizon, "model": model_name, **params})
        mlflow.log_metrics({f"val_{k}": v for k, v in val_metrics.items()})
        mlflow.log_metrics({f"test_{k}": v for k, v in test_metrics.items()})


def run_horizon(horizon: int, cfg: dict, n_trials: int, n_jobs: int = 4) -> dict:
    seed = int(cfg["project"]["random_seed"])
    proc_dir = path_from_config("processed_dir")
    models_dir = ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(proc_dir / f"features_h{horizon}.parquet")
    splits = time_ordered_split(df, cfg, embargo_hours=horizon)
    feature_cols = get_feature_cols(df)

    X_train, y_train = splits["train"][feature_cols], splits["train"]["target"]
    X_val, y_val = splits["val"][feature_cols], splits["val"]["target"]
    X_test, y_test = splits["test"][feature_cols], splits["test"]["target"]

    print(
        f"\n=== Horizon h={horizon}h === "
        f"(train={len(X_train)}, val={len(X_val)}, test={len(X_test)}, features={len(feature_cols)})"
    )

    preds_test = pd.DataFrame(
        {
            "target_time": X_test.index + pd.Timedelta(hours=horizon),
            "y_true": y_test.values,
        },
        index=X_test.index,
    )

    horizon_results: dict = {
        "split_sizes": {
            "train": int(len(X_train)),
            "val": int(len(X_val)),
            "test": int(len(X_test)),
        },
        "models": {},
    }

    # 1. Seasonal Naive baselines (24h and 168h)
    for label, col in [
        ("seasonal_naive_24h", "ci_same_hour_last_day"),
        ("seasonal_naive_168h", "ci_same_hour_last_week"),
    ]:
        val_m = compute_point_metrics(y_val, X_val[col])
        test_m = compute_point_metrics(y_test, X_test[col])
        preds_test[label] = X_test[col].values
        horizon_results["models"][label] = {"val": val_m, "test": test_m}
        log_mlflow_run(f"{label}_h{horizon}", horizon, label, {}, val_m, test_m)
        print(f"  {label:<22} | test MAE={test_m['mae']:5.2f} RMSE={test_m['rmse']:5.2f} MAPE={test_m['mape_pct']:5.2f}%")

    best_naive_rmse = min(
        horizon_results["models"]["seasonal_naive_24h"]["test"]["rmse"],
        horizon_results["models"]["seasonal_naive_168h"]["test"]["rmse"],
    )

    # 2. Ridge Regression (StandardScaler fitted ONLY on train)
    ridge = Pipeline([
        ("scaler", StandardScaler()),
        ("ridge", RidgeCV(alphas=np.logspace(-1, 5, 25))),
    ])
    ridge.fit(X_train, y_train)
    val_m = compute_point_metrics(y_val, ridge.predict(X_val))
    test_pred = ridge.predict(X_test)
    test_m = compute_point_metrics(y_test, test_pred)
    test_m["rmse_improvement_vs_naive_pct"] = rmse_improvement_pct(best_naive_rmse, test_m["rmse"])
    preds_test["ridge"] = test_pred
    horizon_results["models"]["ridge"] = {
        "val": val_m,
        "test": test_m,
        "best_alpha": float(ridge.named_steps["ridge"].alpha_),
    }
    joblib.dump(ridge, models_dir / f"ridge_h{horizon}.joblib")
    log_mlflow_run(
        f"ridge_h{horizon}",
        horizon,
        "ridge",
        {"alpha": float(ridge.named_steps["ridge"].alpha_)},
        val_m,
        test_m,
    )
    print(
        f"  {'ridge':<22} | test MAE={test_m['mae']:5.2f} RMSE={test_m['rmse']:5.2f} "
        f"MAPE={test_m['mape_pct']:5.2f}% (vs naive: {test_m['rmse_improvement_vs_naive_pct']:+.1f}%)"
    )

    # 3. LightGBM (Optuna tuned)
    lgb_model, lgb_params = tune_lightgbm(X_train, y_train, X_val, y_val, n_trials, seed, n_jobs=n_jobs)
    val_m = compute_point_metrics(y_val, lgb_model.predict(X_val))
    test_pred = lgb_model.predict(X_test)
    test_m = compute_point_metrics(y_test, test_pred)
    test_m["rmse_improvement_vs_naive_pct"] = rmse_improvement_pct(best_naive_rmse, test_m["rmse"])
    preds_test["lightgbm"] = test_pred

    # LightGBM Quantiles (P10, P50, P90)
    quantiles = cfg["models"]["quantiles"]
    q_models = train_lightgbm_quantiles(X_train, y_train, X_val, y_val, lgb_params, quantiles)
    q_preds = {q: m.predict(X_test) for q, m in q_models.items()}
    # Enforce monotonic quantile ordering (P10 <= P50 <= P90)
    stacked = np.sort(np.vstack([q_preds[0.1], q_preds[0.5], q_preds[0.9]]), axis=0)
    preds_test["lgbm_p10"], preds_test["lgbm_p50"], preds_test["lgbm_p90"] = stacked
    q_metrics = compute_quantile_metrics(y_test.values, stacked[0], stacked[1], stacked[2])

    horizon_results["models"]["lightgbm"] = {
        "val": val_m,
        "test": test_m,
        "quantiles_test": q_metrics,
        "best_params": lgb_params,
    }
    joblib.dump(lgb_model, models_dir / f"lightgbm_h{horizon}.joblib")
    joblib.dump(q_models, models_dir / f"lightgbm_quantiles_h{horizon}.joblib")
    log_mlflow_run(
        f"lightgbm_h{horizon}",
        horizon,
        "lightgbm",
        {k: v for k, v in lgb_params.items() if isinstance(v, (int, float, str))},
        val_m,
        {**test_m, **q_metrics},
    )
    print(
        f"  {'lightgbm':<22} | test MAE={test_m['mae']:5.2f} RMSE={test_m['rmse']:5.2f} "
        f"MAPE={test_m['mape_pct']:5.2f}% (vs naive: {test_m['rmse_improvement_vs_naive_pct']:+.1f}%) "
        f"| PI80 cov={q_metrics['coverage_80_pct']:.1f}%"
    )

    # 4. XGBoost (Optuna tuned)
    xgb_model, xgb_params = tune_xgboost(X_train, y_train, X_val, y_val, n_trials, seed, n_jobs=n_jobs)
    val_m = compute_point_metrics(y_val, xgb_model.predict(X_val))
    test_pred = xgb_model.predict(X_test)
    test_m = compute_point_metrics(y_test, test_pred)
    test_m["rmse_improvement_vs_naive_pct"] = rmse_improvement_pct(best_naive_rmse, test_m["rmse"])
    preds_test["xgboost"] = test_pred
    horizon_results["models"]["xgboost"] = {
        "val": val_m,
        "test": test_m,
        "best_params": xgb_params,
    }
    joblib.dump(xgb_model, models_dir / f"xgboost_h{horizon}.joblib")
    log_mlflow_run(
        f"xgboost_h{horizon}",
        horizon,
        "xgboost",
        {k: v for k, v in xgb_params.items() if isinstance(v, (int, float, str))},
        val_m,
        test_m,
    )
    print(
        f"  {'xgboost':<22} | test MAE={test_m['mae']:5.2f} RMSE={test_m['rmse']:5.2f} "
        f"MAPE={test_m['mape_pct']:5.2f}% (vs naive: {test_m['rmse_improvement_vs_naive_pct']:+.1f}%)"
    )

    preds_test.to_parquet(proc_dir / f"predictions_ml_h{horizon}.parquet")
    return horizon_results


def main() -> None:
    cfg = load_config()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n-trials", type=int, default=12, help="Optuna trials per model/horizon")
    parser.add_argument("--n-jobs", type=int, default=4, help="CPU threads for LightGBM/XGBoost")
    args = parser.parse_args()

    raw_uri = cfg["models"]["mlflow_tracking_uri"]
    if raw_uri.startswith("sqlite:///"):
        db_rel = raw_uri.removeprefix("sqlite:///")
        tracking_uri = f"sqlite:///{(ROOT / db_rel).as_posix()}"
    else:
        tracking_uri = raw_uri
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(cfg["models"]["mlflow_experiment_name"])

    all_results: dict = {"horizons": {}}
    m2_pass = True

    for h in cfg["features"]["horizons_hours"]:
        res = run_horizon(h, cfg, n_trials=args.n_trials, n_jobs=args.n_jobs)
        all_results["horizons"][f"{h}h"] = res
        best_tree_gain = max(
            res["models"]["lightgbm"]["test"]["rmse_improvement_vs_naive_pct"],
            res["models"]["xgboost"]["test"]["rmse_improvement_vs_naive_pct"],
        )
        if best_tree_gain < 20.0:
            m2_pass = False

    all_results["m2_trees_beat_naive_by_20pct_rmse"] = m2_pass
    out_path = ROOT / "reports" / "ml_baseline_metrics.json"
    out_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"\nSaved metrics -> {out_path.relative_to(ROOT)}")
    print(f"Milestone M2 (>=20% RMSE improvement over Seasonal Naive across 24h-72h): {m2_pass}")


if __name__ == "__main__":
    main()
