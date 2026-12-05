from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DOCS_DATA_DIR = ROOT / "docs" / "data"
YEARS = (2024, 2025, 2026)

KEEP_COLUMNS = [
    "APPROVAL_ID",
    "APPROVAL_TYPE",
    "APPROVAL_CREATE_DATE",
    "APPROVAL_ISSUE_DATE",
    "APPROVAL_VALUATION",
    "APPROVAL_DU_NET_CHANGE",
    "APPROVAL_ADU_TOTAL",
    "GIS_LATITUDE",
    "GIS_LONGITUDE",
]


def load_raw() -> pd.DataFrame:
    frames = []
    for year in YEARS:
        path = RAW_DIR / f"approvals_issued_{year}.csv"
        if not path.exists():
            raise FileNotFoundError(f"Missing {path}. Run scripts/download_data.sh first.")
        frame = pd.read_csv(path, usecols=KEEP_COLUMNS, low_memory=False)
        frame["source_year"] = year
        frames.append(frame)

    approvals = pd.concat(frames, ignore_index=True)
    approvals = approvals.drop_duplicates(subset="APPROVAL_ID", keep="last")
    approvals["issue_date"] = pd.to_datetime(
        approvals["APPROVAL_ISSUE_DATE"], errors="coerce"
    )
    approvals["create_date"] = pd.to_datetime(
        approvals["APPROVAL_CREATE_DATE"], errors="coerce"
    )
    approvals = approvals[approvals["issue_date"].dt.year.isin(YEARS)].copy()

    approvals["processing_days"] = (
        approvals["issue_date"] - approvals["create_date"]
    ).dt.days
    approvals.loc[
        ~approvals["processing_days"].between(0, 3650), "processing_days"
    ] = np.nan

    for column in ["APPROVAL_VALUATION", "APPROVAL_DU_NET_CHANGE", "APPROVAL_ADU_TOTAL"]:
        approvals[column] = pd.to_numeric(approvals[column], errors="coerce").fillna(0)

    approvals["housing_units"] = (
        approvals["APPROVAL_DU_NET_CHANGE"].clip(lower=0)
        + approvals["APPROVAL_ADU_TOTAL"].clip(lower=0)
    )
    approvals["month"] = approvals["issue_date"].dt.to_period("M").dt.to_timestamp()
    return approvals


def monthly_summary(approvals: pd.DataFrame) -> pd.DataFrame:
    monthly = (
        approvals.groupby("month")
        .agg(
            approvals=("APPROVAL_ID", "nunique"),
            median_processing_days=("processing_days", "median"),
            valuation=("APPROVAL_VALUATION", "sum"),
            housing_units=("housing_units", "sum"),
        )
        .reset_index()
        .sort_values("month")
    )
    return monthly


def design_matrix(dates: pd.Series | pd.DatetimeIndex, start: pd.Timestamp) -> np.ndarray:
    dates = pd.DatetimeIndex(dates)
    trend = (dates.year - start.year) * 12 + (dates.month - start.month)
    month = dates.month.to_numpy()
    return np.column_stack(
        [
            np.ones(len(dates)),
            trend,
            np.sin(2 * np.pi * month / 12),
            np.cos(2 * np.pi * month / 12),
        ]
    )


def forecast_counts(monthly: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float | str]]:
    today = pd.Timestamp.today().normalize()
    current_month = today.to_period("M").to_timestamp()
    complete = monthly[monthly["month"] < current_month].copy()
    if len(complete) < 12:
        raise ValueError("At least 12 complete months are needed for the forecast.")

    holdout_size = min(6, max(3, len(complete) // 5))
    training = complete.iloc[:-holdout_size]
    holdout = complete.iloc[-holdout_size:]
    start = complete["month"].min()

    beta_train = np.linalg.lstsq(
        design_matrix(training["month"], start),
        training["approvals"].to_numpy(),
        rcond=None,
    )[0]
    holdout_prediction = np.maximum(
        0, design_matrix(holdout["month"], start) @ beta_train
    )
    mae = float(np.mean(np.abs(holdout["approvals"] - holdout_prediction)))
    mape = float(
        np.mean(
            np.abs(holdout["approvals"] - holdout_prediction)
            / np.maximum(holdout["approvals"], 1)
        )
    )

    beta_full = np.linalg.lstsq(
        design_matrix(complete["month"], start),
        complete["approvals"].to_numpy(),
        rcond=None,
    )[0]
    future_dates = pd.date_range(current_month, periods=6, freq="MS")
    future_values = np.maximum(0, design_matrix(future_dates, start) @ beta_full)
    forecast = pd.DataFrame(
        {
            "month": future_dates,
            "forecast": np.round(future_values).astype(int),
        }
    )
    evaluation = {
        "model": "linear trend with annual seasonality",
        "holdout_months": int(holdout_size),
        "mae": round(mae, 1),
        "mape": round(mape, 3),
    }
    return forecast, evaluation


def approval_type_summary(approvals: pd.DataFrame) -> pd.DataFrame:
    cleaned = approvals.assign(
        approval_type=approvals["APPROVAL_TYPE"].fillna("Unknown").str.strip()
    )
    top = (
        cleaned.groupby("approval_type")
        .agg(approvals=("APPROVAL_ID", "nunique"))
        .reset_index()
        .sort_values("approvals", ascending=False)
        .head(10)
    )
    return top


def main() -> None:
    approvals = load_raw()
    monthly = monthly_summary(approvals)
    forecast, evaluation = forecast_counts(monthly)
    approval_types = approval_type_summary(approvals)

    latest_complete_month = (
        pd.Timestamp.today().to_period("M").to_timestamp() - pd.offsets.MonthBegin(1)
    )
    latest = monthly[monthly["month"] == latest_complete_month]
    if latest.empty:
        latest = monthly.iloc[[-1]]

    result = {
        "generated_at": pd.Timestamp.now().isoformat(timespec="seconds"),
        "source": "City of San Diego Open Data Portal",
        "summary": {
            "approvals": int(approvals["APPROVAL_ID"].nunique()),
            "date_start": approvals["issue_date"].min().strftime("%Y-%m-%d"),
            "date_end": approvals["issue_date"].max().strftime("%Y-%m-%d"),
            "latest_month": latest.iloc[0]["month"].strftime("%B %Y"),
            "latest_approvals": int(latest.iloc[0]["approvals"]),
            "latest_processing_days": round(float(latest.iloc[0]["median_processing_days"]), 1),
            "housing_units": int(approvals["housing_units"].sum()),
        },
        "monthly": [
            {
                "month": row.month.strftime("%Y-%m"),
                "approvals": int(row.approvals),
                "processing_days": None
                if pd.isna(row.median_processing_days)
                else round(float(row.median_processing_days), 1),
                "valuation": round(float(row.valuation), 2),
                "housing_units": int(row.housing_units),
            }
            for row in monthly.itertuples()
        ],
        "forecast": [
            {"month": row.month.strftime("%Y-%m"), "approvals": int(row.forecast)}
            for row in forecast.itertuples()
        ],
        "forecast_evaluation": evaluation,
        "approval_types": [
            {"type": row.approval_type, "approvals": int(row.approvals)}
            for row in approval_types.itertuples()
        ],
        "notes": [
            "The forecast is a descriptive baseline, not an official City projection.",
            "The current partial month is excluded from model fitting.",
            "Housing units are based on positive dwelling-unit and ADU fields in the permit records.",
        ],
    }

    DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    output = DOCS_DATA_DIR / "dashboard.json"
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result["summary"], indent=2))
    print(json.dumps(result["forecast_evaluation"], indent=2))


if __name__ == "__main__":
    main()

