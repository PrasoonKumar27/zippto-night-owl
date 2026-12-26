"""Clean raw Zippto Night Owl data and build SQLite + Parquet analytics store.

Outputs:
- data/cleaned/orders_delivered.parquet
- data/cleaned/orders_refunds.parquet
- data/cleaned/night_store_nights.parquet
- data/cleaned/dq_summary.json
- data/cleaned/zippto.db
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CLEAN_DIR = ROOT / "data" / "cleaned"
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

LAUNCH_TS_IST = pd.Timestamp("2026-09-28 00:00:00")
WEEK1_START_IST = pd.Timestamp("2026-08-03 00:00:00")

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def parse_ist_timestamps(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Convert mixed UTC (legacy_pos, ending in 'Z') and naive IST (app) strings to naive IST."""
    utc_mask = df["created_at"].astype(str).str.endswith("Z")
    ist_ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    ist_ts.loc[utc_mask] = pd.to_datetime(
        df.loc[utc_mask, "created_at"], format="%Y-%m-%dT%H:%M:%SZ"
    ) + pd.Timedelta(hours=5, minutes=30)
    ist_ts.loc[~utc_mask] = pd.to_datetime(
        df.loc[~utc_mask, "created_at"], format="%Y-%m-%d %H:%M:%S"
    )
    return ist_ts, utc_mask


def standardize_city(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().map(CITY_MAP)


def assign_hour_band(hour: pd.Series) -> pd.Series:
    conditions = [
        hour.between(0, 3),
        hour.between(6, 11),
        hour.between(12, 16),
        hour.between(17, 21),
        hour.between(22, 23),
    ]
    choices = [
        "00-04 Night",
        "06-12 Morning",
        "12-17 Afternoon",
        "17-22 Evening",
        "22-24 Late Evening",
    ]
    return pd.Series(np.select(conditions, choices, default="04-06 Closed"), index=hour.index)


def main() -> None:
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv")
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    riders = pd.read_csv(RAW_DIR / "riders.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")
    rider_cost_df = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # ---- Raw DQ audit counts ----
    raw_rows = int(len(orders_raw))
    raw_utc_rows = int(orders_raw["created_at"].astype(str).str.endswith("Z").sum())
    raw_utc_legacy_pos = int((orders_raw["source_system"] == "legacy_pos").sum())
    assert raw_utc_rows == raw_utc_legacy_pos, "UTC Z suffix and legacy_pos mismatch!"

    exact_dup_rows = int(orders_raw.duplicated().sum())
    key_dup_rows = int(orders_raw.duplicated(subset=["order_id", "status"]).sum())
    raw_test_rows = int(orders_raw["is_test"].sum())
    raw_city_variants = int(orders_raw["city"].nunique())
    raw_non_canonical_city_rows = int(
        (~orders_raw["city"].isin(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"])).sum()
    )
    raw_status_counts = {k: int(v) for k, v in orders_raw["status"].value_counts().items()}

    # ---- Step 1: Parse timestamps to IST ----
    orders = orders_raw.copy()
    orders["created_at_ist"], orders["was_utc"] = parse_ist_timestamps(orders)
    assert orders["created_at_ist"].isna().sum() == 0, "Unparsed timestamps found!"

    # ---- Step 2: Standardize city spellings ----
    orders["city_raw"] = orders["city"]
    orders["city"] = standardize_city(orders["city"])
    assert orders["city"].isna().sum() == 0, "Unmapped city spelling found!"

    # ---- Step 3: Deduplicate by (order_id, status), preferring canonical city + app source ----
    orders["_prefer_app"] = (orders["source_system"] == "app").astype(int)
    orders["_prefer_canon_city"] = (orders["city_raw"] == orders["city"]).astype(int)
    orders = orders.sort_values(
        ["order_id", "status", "_prefer_app", "_prefer_canon_city"],
        ascending=[True, True, False, False],
    )
    dups_removed = int(orders.duplicated(subset=["order_id", "status"], keep="first").sum())
    orders_dedup = orders.drop_duplicates(subset=["order_id", "status"], keep="first").copy()
    orders_dedup.drop(columns=["_prefer_app", "_prefer_canon_city"], inplace=True)

    # ---- Step 4: Remove test orders ----
    test_removed_after_dedup = int(orders_dedup["is_test"].sum())
    orders_clean = orders_dedup[~orders_dedup["is_test"]].copy()

    # Check if any test rows exist in REFUNDED or CANCELLED
    clean_status_counts = {k: int(v) for k, v in orders_clean["status"].value_counts().items()}

    # ---- Step 5: Split by status ----
    delivered = orders_clean[orders_clean["status"] == "DELIVERED"].copy()
    cancelled = orders_clean[orders_clean["status"] == "CANCELLED"].copy()
    refunds = orders_clean[orders_clean["status"] == "REFUNDED"].copy()

    # Link refunds via base_order_id (strip trailing '-R')
    refunds["base_order_id"] = refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    refunds["refund_abs_gmv"] = refunds["gmv"].abs()
    refund_agg = (
        refunds.groupby("base_order_id", as_index=False)
        .agg(refund_gmv=("refund_abs_gmv", "sum"), refund_count=("order_id", "count"))
        .rename(columns={"base_order_id": "order_id"})
    )

    # Verify 100% linkage to delivered orders
    unlinked_refunds = int((~refunds["base_order_id"].isin(delivered["order_id"])).sum())

    # ---- Step 6: Enrich delivered orders ----
    delivered["order_date_ist"] = delivered["created_at_ist"].dt.strftime("%Y-%m-%d")
    delivered["ist_hour"] = delivered["created_at_ist"].dt.hour.astype(int)
    delivered["is_night"] = (delivered["ist_hour"] < 4).astype(int)
    delivered["day_part"] = np.where(delivered["is_night"] == 1, "Night", "Day")
    delivered["hour_band"] = assign_hour_band(delivered["ist_hour"])
    delivered["since_launch"] = (delivered["created_at_ist"] >= LAUNCH_TS_IST).astype(int)
    delivered["week_num"] = (
        ((delivered["created_at_ist"] - WEEK1_START_IST).dt.days // 7) + 1
    ).astype(int)
    delivered["week_start"] = (
        WEEK1_START_IST + pd.to_timedelta((delivered["week_num"] - 1) * 7, unit="D")
    ).dt.strftime("%Y-%m-%d")
    delivered["is_on_time"] = (delivered["delivered_minutes"] <= delivered["promised_minutes"]).astype(int)

    # Merge refunds, stores, experiment, rider cost
    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered["is_refunded"] = (delivered["refund_gmv"] > 0).astype(int)
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_gmv"]

    delivered = delivered.merge(
        stores[["store_id", "night_enabled"]], on="store_id", how="left"
    )
    delivered = delivered.merge(
        exp[["customer_id", "experiment_group"]], on="customer_id", how="left"
    )
    delivered = delivered.merge(
        rider_cost_df.rename(columns={"hour": "ist_hour", "rider_cost_per_order": "rider_cost"}),
        on="ist_hour",
        how="left",
    )

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    store_night_fixed = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    delivered["packaging_cost"] = pkg_cost
    delivered["gross_margin_goods"] = gm_rate * (delivered["gmv"] - delivered["discount"])
    delivered["net_revenue"] = delivered["gross_margin_goods"] + delivered["delivery_fee"]

    # Build complete store-nights grid since launch (16 night-enabled stores x 56 nights)
    night_stores = stores[stores["night_enabled"] == True].copy()
    launch_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D").strftime("%Y-%m-%d")
    grid = (
        night_stores[["store_id", "city"]]
        .assign(_k=1)
        .merge(pd.DataFrame({"order_date_ist": launch_dates, "_k": 1}), on="_k")
        .drop(columns=["_k"])
    )
    night_order_counts = (
        delivered[(delivered["since_launch"] == 1) & (delivered["is_night"] == 1)]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    store_nights = grid.merge(night_order_counts, on=["store_id", "order_date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["fixed_cost_inr"] = store_night_fixed
    store_nights["allocated_cost_per_order"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["fixed_cost_inr"] / store_nights["night_orders"],
        np.nan,
    )
    store_nights["week_num"] = (
        ((pd.to_datetime(store_nights["order_date_ist"]) - WEEK1_START_IST).dt.days // 7) + 1
    ).astype(int)

    # Check if any night orders came from non-night-enabled stores
    non_enabled_night_orders = int(
        delivered[(delivered["is_night"] == 1) & (delivered["night_enabled"] != True)].shape[0]
    )
    zero_order_store_nights = int((store_nights["night_orders"] == 0).sum())

    # Allocate night store cost onto night delivered orders since launch
    delivered = delivered.merge(
        store_nights[["store_id", "order_date_ist", "allocated_cost_per_order"]],
        on=["store_id", "order_date_ist"],
        how="left",
    )
    delivered["night_store_cost"] = np.where(
        (delivered["since_launch"] == 1) & (delivered["is_night"] == 1),
        delivered["allocated_cost_per_order"].fillna(0.0),
        0.0,
    )
    delivered.drop(columns=["allocated_cost_per_order"], inplace=True)

    delivered["contribution_margin"] = (
        delivered["net_revenue"]
        - delivered["rider_cost"]
        - delivered["packaging_cost"]
        - delivered["night_store_cost"]
    )

    # Variable contribution margin (before fixed night store cost) — useful diagnostic
    delivered["cm_before_store_cost"] = (
        delivered["net_revenue"] - delivered["rider_cost"] - delivered["packaging_cost"]
    )

    # Check UTC shift impact: how many delivered orders cross midnight or change day/night?
    utc_rows_deliv = orders_clean[orders_clean["status"] == "DELIVERED"].copy()
    raw_hour = pd.Series(0, index=utc_rows_deliv.index)
    u = utc_rows_deliv["was_utc"]
    raw_hour.loc[u] = pd.to_datetime(
        utc_rows_deliv.loc[u, "created_at"], format="%Y-%m-%dT%H:%M:%SZ"
    ).dt.hour
    raw_hour.loc[~u] = pd.to_datetime(
        utc_rows_deliv.loc[~u, "created_at"], format="%Y-%m-%d %H:%M:%S"
    ).dt.hour
    raw_is_night = (raw_hour < 4).astype(int)
    ist_is_night = (utc_rows_deliv["created_at_ist"].dt.hour < 4).astype(int)
    reclassified_day_night = int((raw_is_night != ist_is_night).sum())

    # ---- Save Parquet ----
    keep_cols = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at_ist",
        "order_date_ist",
        "source_system",
        "was_utc",
        "ist_hour",
        "hour_band",
        "is_night",
        "day_part",
        "since_launch",
        "week_num",
        "week_start",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_on_time",
        "refund_gmv",
        "is_refunded",
        "net_gmv",
        "night_enabled",
        "experiment_group",
        "gross_margin_goods",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "night_store_cost",
        "cm_before_store_cost",
        "contribution_margin",
    ]
    delivered_out = delivered[keep_cols].copy()
    delivered_out.to_parquet(CLEAN_DIR / "orders_delivered.parquet", index=False)
    refunds.to_parquet(CLEAN_DIR / "orders_refunds.parquet", index=False)
    store_nights.to_parquet(CLEAN_DIR / "night_store_nights.parquet", index=False)

    # ---- Save SQLite DB for direct SQL reproducibility ----
    db_path = CLEAN_DIR / "zippto.db"
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    orders_raw.to_sql("raw_orders", conn, index=False)
    delivered_out.assign(
        created_at_ist=delivered_out["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    ).to_sql("clean_delivered_orders", conn, index=False)
    refunds.assign(
        created_at_ist=refunds["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    ).to_sql("clean_refunds", conn, index=False)
    cancelled.assign(
        created_at_ist=cancelled["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    ).to_sql("clean_cancelled_orders", conn, index=False)
    store_nights.to_sql("night_store_nights", conn, index=False)
    customers.to_sql("customers", conn, index=False)
    stores.to_sql("stores", conn, index=False)
    riders.to_sql("riders", conn, index=False)
    exp.to_sql("experiment_assignment", conn, index=False)
    rider_cost_df.to_sql("cost_rider_by_hour", conn, index=False)
    conn.close()

    # ---- DQ Summary JSON ----
    dq_summary = {
        "raw_total_rows": raw_rows,
        "raw_status_counts": raw_status_counts,
        "raw_utc_rows_legacy_pos": raw_utc_rows,
        "delivered_reclassified_by_utc_to_ist": reclassified_day_night,
        "exact_full_row_duplicates": exact_dup_rows,
        "duplicates_by_order_id_status_removed": dups_removed,
        "non_exact_duplicates_missed_by_naive_dedup": dups_removed - exact_dup_rows,
        "raw_city_variants": raw_city_variants,
        "raw_non_canonical_city_rows": raw_non_canonical_city_rows,
        "raw_test_rows": raw_test_rows,
        "test_rows_removed_after_dedup": test_removed_after_dedup,
        "clean_all_statuses_rows": int(len(orders_clean)),
        "clean_status_counts": clean_status_counts,
        "clean_delivered_orders": int(len(delivered_out)),
        "clean_refund_rows": int(len(refunds)),
        "clean_cancelled_rows": int(len(cancelled)),
        "unlinked_refund_rows": unlinked_refunds,
        "non_enabled_night_orders": non_enabled_night_orders,
        "night_enabled_stores": int(len(night_stores)),
        "nights_since_launch": int(len(launch_dates)),
        "total_store_nights_since_launch": int(len(store_nights)),
        "zero_order_store_nights": zero_order_store_nights,
        "total_fixed_night_store_cost_inr": float(store_nights["fixed_cost_inr"].sum()),
    }
    with open(CLEAN_DIR / "dq_summary.json", "w", encoding="utf-8") as f:
        json.dump(dq_summary, f, indent=2)

    print(json.dumps(dq_summary, indent=2))


if __name__ == "__main__":
    main()
