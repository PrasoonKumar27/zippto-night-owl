"""Execute the 12 SQL business questions, unit economics, experiment readout, and bonus analyses.

All numbers are persisted to:
- data/cleaned/results_12_questions.json
- data/cleaned/analysis_results.json
- sql/12_questions.sql
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT / "data" / "cleaned"
SQL_DIR = ROOT / "sql"
SQL_DIR.mkdir(parents=True, exist_ok=True)


def welch_ci(x: np.ndarray, y: np.ndarray, alpha: float = 0.05) -> dict:
    """Two-sample Welch t-test and confidence interval for mean(x) - mean(y)."""
    nx, ny = len(x), len(y)
    mx, my = float(np.mean(x)), float(np.mean(y))
    vx, vy = float(np.var(x, ddof=1)), float(np.var(y, ddof=1))
    diff = mx - my
    se = float(np.sqrt(vx / nx + vy / ny))
    denom = (vx / nx) ** 2 / (nx - 1) + (vy / ny) ** 2 / (ny - 1)
    if denom == 0 or se == 0:
        df = float(nx + ny - 2)
        t_stat = float("inf") if diff > 0 else (float("-inf") if diff < 0 else 0.0)
        p_val = 0.0 if diff != 0 else 1.0
        ci_low, ci_high = diff, diff
    else:
        df = (vx / nx + vy / ny) ** 2 / denom
        t_stat = diff / se
        p_val = float(2 * stats.t.sf(abs(t_stat), df))
        t_crit = float(stats.t.ppf(1 - alpha / 2, df))
        ci_low, ci_high = diff - t_crit * se, diff + t_crit * se
    lift_pct = (diff / my * 100.0) if my != 0 else np.nan
    return {
        "mean_treatment": round(mx, 6),
        "mean_control": round(my, 6),
        "diff": round(diff, 6),
        "lift_pct": round(lift_pct, 4) if not np.isnan(lift_pct) else None,
        "se": round(se, 6),
        "t_stat": round(t_stat, 4),
        "df": round(float(df), 1),
        "p_value": p_val,
        "ci_low": round(ci_low, 6),
        "ci_high": round(ci_high, 6),
    }


def prop_z_test(k1: int, n1: int, k2: int, n2: int, alpha: float = 0.05) -> dict:
    p1, p2 = k1 / n1, k2 / n2
    diff = p1 - p2
    p_pool = (k1 + k2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * stats.norm.sf(abs(z)))
    se_unpool = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    return {
        "rate_treatment_pct": round(p1 * 100, 4),
        "rate_control_pct": round(p2 * 100, 4),
        "diff_pp": round(diff * 100, 4),
        "lift_pct": round((p1 - p2) / p2 * 100, 4) if p2 > 0 else None,
        "z_stat": round(float(z), 4),
        "p_value": p_val,
        "ci_low_pp": round((diff - z_crit * se_unpool) * 100, 4),
        "ci_high_pp": round((diff + z_crit * se_unpool) * 100, 4),
    }


QUERIES = {
    "Q01": (
        "How many delivered orders are there after cleaning (all 16 weeks)?",
        """SELECT COUNT(*) AS delivered_orders
FROM clean_delivered_orders;""",
    ),
    "Q02": (
        "What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.",
        """SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;""",
    ),
    "Q03": (
        "What share of orders since launch are night orders (%)?",
        """SELECT
    COUNT(*) AS total_orders,
    SUM(is_night) AS night_orders,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
FROM clean_delivered_orders
WHERE since_launch = 1;""",
    ),
    "Q04": (
        "What is the average order value (GMV) of night orders and of day orders since launch?",
        """SELECT
    day_part,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;""",
    ),
    "Q05": (
        "What is the on-time % (delivered within promised minutes) for night and day orders since launch?",
        """SELECT
    day_part,
    COUNT(*) AS orders,
    SUM(is_on_time) AS on_time_orders,
    ROUND(100.0 * SUM(is_on_time) / COUNT(*), 2) AS on_time_pct
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;""",
    ),
    "Q06": (
        "What is the contribution margin per order for night and day orders since launch?",
        """WITH order_rollup AS (
    SELECT
        day_part,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM clean_delivered_orders
    WHERE since_launch = 1
    GROUP BY day_part
),
store_cost AS (
    SELECT SUM(fixed_cost_inr) AS total_night_store_cost
    FROM night_store_nights
)
SELECT
    o.day_part,
    o.orders,
    ROUND(o.net_revenue / o.orders, 2) AS net_revenue_per_order,
    ROUND(o.rider_cost / o.orders, 2) AS rider_cost_per_order,
    ROUND(o.packaging_cost / o.orders, 2) AS packaging_cost_per_order,
    ROUND(CASE WHEN o.day_part = 'Night' THEN s.total_night_store_cost / o.orders ELSE 0.0 END, 2) AS night_store_cost_per_order,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost -
           CASE WHEN o.day_part = 'Night' THEN s.total_night_store_cost ELSE 0.0 END) / o.orders, 2) AS contribution_margin_per_order
FROM order_rollup o
CROSS JOIN store_cost s
ORDER BY o.day_part DESC;""",
    ),
    "Q07": (
        "Which city has the most negative contribution margin per night order?",
        """WITH city_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM clean_delivered_orders
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY city
),
city_store_cost AS (
    SELECT city, SUM(fixed_cost_inr) AS night_store_cost
    FROM night_store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - s.night_store_cost) / o.night_orders, 2) AS cm_per_night_order,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - s.night_store_cost, 2) AS total_night_cm
FROM city_orders o
JOIN city_store_cost s ON o.city = s.city
ORDER BY cm_per_night_order ASC;""",
    ),
    "Q08": (
        "What is the night repeat rate: of customers with >=1 night order since launch, what % placed 2+?",
        """WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;""",
    ),
    "Q09": (
        "What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?",
        """SELECT
    day_part,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct
FROM clean_delivered_orders
WHERE since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;""",
    ),
    "Q10": (
        "How many duplicate order rows did you remove?",
        """SELECT
    COUNT(*) - COUNT(DISTINCT order_id || '|' || status) AS duplicate_rows_removed,
    (SELECT COUNT(*) FROM (SELECT * FROM raw_orders GROUP BY 1,2,3,4,5,6,7,8,9,10,11,12,13,14,15 HAVING COUNT(*) > 1)) AS exact_dup_groups
FROM raw_orders;""",
    ),
    "Q11": (
        "How many raw rows have timestamps stamped in UTC?",
        """SELECT
    COUNT(*) AS utc_raw_rows,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM raw_orders), 2) AS pct_of_raw_rows
FROM raw_orders
WHERE created_at LIKE '%Z' AND source_system = 'legacy_pos';""",
    ),
    "Q12": (
        "Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift.",
        """WITH night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
),
user_level AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(n.night_orders, 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
),
agg AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM user_level
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_user,
    ROUND(100.0 * (
        MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
        - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
    ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (), 2) AS lift_pct
FROM agg
ORDER BY experiment_group DESC;""",
    ),
}


def main() -> None:
    conn = sqlite3.connect(CLEAN_DIR / "zippto.db")

    # 1. Run all 12 SQL queries and save sql file
    sql_lines = ["-- Zippto Night Owl: All 12 Business Questions (SQLite / Standard SQL)", ""]
    q_results = {}
    for qid, (question, query) in QUERIES.items():
        df = pd.read_sql_query(query, conn)
        q_results[qid] = {
            "question": question,
            "sql": query,
            "rows": df.to_dict(orient="records"),
        }
        sql_lines.append(f"-- {qid}: {question}")
        sql_lines.append(query)
        sql_lines.append("")

    (SQL_DIR / "12_questions.sql").write_text("\n".join(sql_lines), encoding="utf-8")
    with open(CLEAN_DIR / "results_12_questions.json", "w", encoding="utf-8") as f:
        json.dump(q_results, f, indent=2)

    # Load full cleaned tables for rich Python/SciPy analysis
    orders = pd.read_parquet(CLEAN_DIR / "orders_delivered.parquet")
    store_nights = pd.read_parquet(CLEAN_DIR / "night_store_nights.parquet")
    exp = pd.read_csv(ROOT / "data" / "raw" / "experiment_assignment.csv")
    customers = pd.read_csv(ROOT / "data" / "raw" / "customers.csv")

    post = orders[orders["since_launch"] == 1].copy()
    pre = orders[orders["since_launch"] == 0].copy()

    # 2. Unit Economics breakdown (M2)
    def summarize_ue(df: pd.DataFrame, group_cols: list[str], add_store_cost: bool = False) -> list[dict]:
        g = df.groupby(group_cols, as_index=False).agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            gross_margin_goods=("gross_margin_goods", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost=("night_store_cost", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            on_time_orders=("is_on_time", "sum"),
            delivered_minutes_avg=("delivered_minutes", "mean"),
        )
        g["aov"] = g["gmv"] / g["orders"]
        g["discount_per_order"] = g["discount"] / g["orders"]
        g["gross_margin_per_order"] = g["gross_margin_goods"] / g["orders"]
        g["delivery_fee_per_order"] = g["delivery_fee"] / g["orders"]
        g["net_rev_per_order"] = g["net_revenue"] / g["orders"]
        g["rider_cost_per_order"] = g["rider_cost"] / g["orders"]
        g["packaging_cost_per_order"] = g["packaging_cost"] / g["orders"]
        g["store_cost_per_order"] = g["night_store_cost"] / g["orders"]
        g["cm_before_store_per_order"] = (g["net_revenue"] - g["rider_cost"] - g["packaging_cost"]) / g["orders"]
        g["cm_per_order"] = g["contribution_margin"] / g["orders"]
        g["on_time_pct"] = 100.0 * g["on_time_orders"] / g["orders"]
        g["refund_rate_pct"] = 100.0 * g["refund_gmv"] / g["gmv"]
        return g.round(2).to_dict(orient="records")

    ue_day_night = summarize_ue(post, ["day_part"])
    ue_hour_band = summarize_ue(post, ["hour_band"])
    ue_city_day_night = summarize_ue(post, ["city", "day_part"])
    ue_week_day_night = summarize_ue(orders, ["week_num", "week_start", "day_part"])
    ue_city_night_store = (
        store_nights.groupby("city", as_index=False)
        .agg(
            store_nights=("fixed_cost_inr", "count"),
            night_orders=("night_orders", "sum"),
            total_store_cost=("fixed_cost_inr", "sum"),
        )
    )
    ue_city_night_store["orders_per_store_night"] = (
        ue_city_night_store["night_orders"] / ue_city_night_store["store_nights"]
    ).round(2)
    ue_city_night_store["store_cost_per_order"] = (
        ue_city_night_store["total_store_cost"] / ue_city_night_store["night_orders"]
    ).round(2)

    # Break-even orders per store-night calculation (by city and overall)
    night_post = post[post["is_night"] == 1]
    be_rows = []
    for city_name, sub in night_post.groupby("city"):
        cm_var = float(sub["cm_before_store_cost"].mean())
        actual_opsn = float(len(sub) / (4 * 56))
        be_opsn = 2300.0 / cm_var if cm_var > 0 else np.nan
        be_rows.append({
            "city": city_name,
            "avg_aov": round(float(sub["gmv"].mean()), 2),
            "avg_net_rev": round(float(sub["net_revenue"].mean()), 2),
            "cm_before_store_cost": round(cm_var, 2),
            "actual_orders_per_store_night": round(actual_opsn, 2),
            "breakeven_orders_per_store_night": round(be_opsn, 2) if not np.isnan(be_opsn) else None,
            "gap_to_breakeven": round(be_opsn - actual_opsn, 2) if not np.isnan(be_opsn) else None,
            "pct_below_breakeven": round((be_opsn - actual_opsn) / be_opsn * 100, 1) if not np.isnan(be_opsn) else None,
        })
    overall_cm_var = float(night_post["cm_before_store_cost"].mean())
    overall_opsn = float(len(night_post) / (16 * 56))
    overall_be_opsn = 2300.0 / overall_cm_var if overall_cm_var > 0 else np.nan
    breakeven_overall = {
        "avg_aov": round(float(night_post["gmv"].mean()), 2),
        "avg_net_rev": round(float(night_post["net_revenue"].mean()), 2),
        "cm_before_store_cost": round(overall_cm_var, 2),
        "actual_orders_per_store_night": round(overall_opsn, 2),
        "breakeven_orders_per_store_night": round(overall_be_opsn, 2),
        "breakeven_aov_at_current_volume": round(
            float((2300.0 / overall_opsn + night_post["rider_cost"].mean() + night_post["packaging_cost"].mean() - night_post["delivery_fee"].mean()) / 0.22 + night_post["discount"].mean()),
            2,
        ),
    }

    # 3. Experiment Readout (M4)
    exp_users = exp.merge(customers[["customer_id", "city", "signup_date"]], on="customer_id", how="left")

    # Randomisation checks: SRM + city balance + pre-launch balance
    grp_counts = exp_users["experiment_group"].value_counts()
    n_treat = int(grp_counts["free_delivery"])
    n_ctrl = int(grp_counts["control"])
    srm_chi2, srm_p = stats.chisquare([n_treat, n_ctrl], [len(exp_users) / 2, len(exp_users) / 2])

    city_ct = pd.crosstab(exp_users["city"], exp_users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    pre_user = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum")
    )
    exp_pre = exp_users.merge(pre_user, on="customer_id", how="left")
    exp_pre["pre_orders"] = exp_pre["pre_orders"].fillna(0)
    exp_pre["pre_gmv"] = exp_pre["pre_gmv"].fillna(0.0)
    pre_orders_test = welch_ci(
        exp_pre.loc[exp_pre["experiment_group"] == "free_delivery", "pre_orders"].values,
        exp_pre.loc[exp_pre["experiment_group"] == "control", "pre_orders"].values,
    )
    pre_gmv_test = welch_ci(
        exp_pre.loc[exp_pre["experiment_group"] == "free_delivery", "pre_gmv"].values,
        exp_pre.loc[exp_pre["experiment_group"] == "control", "pre_gmv"].values,
    )

    # Post-launch user-level night metrics
    post_night_user = (
        post[post["is_night"] == 1]
        .groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_rev=("net_revenue", "sum"),
            night_cm=("contribution_margin", "sum"),
            night_cm_var=("cm_before_store_cost", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
        )
    )
    exp_post = exp_users.merge(post_night_user, on="customer_id", how="left")
    for c in ["night_orders", "night_gmv", "night_net_rev", "night_cm", "night_cm_var", "night_delivery_fee"]:
        exp_post[c] = exp_post[c].fillna(0.0)
    exp_post["converted_night"] = (exp_post["night_orders"] >= 1).astype(int)

    t_mask = exp_post["experiment_group"] == "free_delivery"
    c_mask = exp_post["experiment_group"] == "control"

    conv_test = prop_z_test(
        int(exp_post.loc[t_mask, "converted_night"].sum()), n_treat,
        int(exp_post.loc[c_mask, "converted_night"].sum()), n_ctrl,
    )
    orders_per_user_test = welch_ci(
        exp_post.loc[t_mask, "night_orders"].values,
        exp_post.loc[c_mask, "night_orders"].values,
    )
    # Frequency among night converters only
    freq_test = welch_ci(
        exp_post.loc[t_mask & (exp_post["converted_night"] == 1), "night_orders"].values,
        exp_post.loc[c_mask & (exp_post["converted_night"] == 1), "night_orders"].values,
    )
    # Order-level AOV & CM among night orders
    night_t = post[(post["is_night"] == 1) & (post["experiment_group"] == "free_delivery")]
    night_c = post[(post["is_night"] == 1) & (post["experiment_group"] == "control")]
    aov_test = welch_ci(night_t["gmv"].values, night_c["gmv"].values)
    cm_order_test = welch_ci(night_t["contribution_margin"].values, night_c["contribution_margin"].values)
    cm_var_order_test = welch_ci(night_t["cm_before_store_cost"].values, night_c["cm_before_store_cost"].values)
    deliv_fee_test = welch_ci(night_t["delivery_fee"].values, night_c["delivery_fee"].values)
    # User-level CM per assigned user (all assigned users)
    cm_var_user_test = welch_ci(
        exp_post.loc[t_mask, "night_cm_var"].values,
        exp_post.loc[c_mask, "night_cm_var"].values,
    )

    # Novelty effect week-by-week (weeks 9–16)
    novelty_rows = []
    for wk in sorted(post["week_num"].unique()):
        wk_night = (
            post[(post["week_num"] == wk) & (post["is_night"] == 1)]
            .groupby("customer_id", as_index=False)
            .agg(night_orders=("order_id", "count"))
        )
        eu = exp_users[["customer_id", "experiment_group"]].merge(wk_night, on="customer_id", how="left")
        eu["night_orders"] = eu["night_orders"].fillna(0)
        eu["conv"] = (eu["night_orders"] > 0).astype(int)
        wt = eu[eu["experiment_group"] == "free_delivery"]
        wc = eu[eu["experiment_group"] == "control"]
        res = welch_ci(wt["night_orders"].values, wc["night_orders"].values)
        novelty_rows.append({
            "week_num": int(wk),
            "week_start": str(post.loc[post["week_num"] == wk, "week_start"].iloc[0]),
            "treat_orders_per_user": round(res["mean_treatment"], 5),
            "ctrl_orders_per_user": round(res["mean_control"], 5),
            "lift_pct": res["lift_pct"],
            "p_value": round(res["p_value"], 6),
            "treat_night_orders": int(wt["night_orders"].sum()),
            "ctrl_night_orders": int(wc["night_orders"].sum()),
            "treat_conv_pct": round(float(wt["conv"].mean() * 100), 3),
            "ctrl_conv_pct": round(float(wc["conv"].mean() * 100), 3),
        })

    # 4. Bonus 1: Do night users order more during the day too? (Pre vs Post DiD)
    night_cust_ids = set(post.loc[post["is_night"] == 1, "customer_id"])
    day_pre = pre[pre["is_night"] == 0].groupby("customer_id").size()
    day_post = post[post["is_night"] == 0].groupby("customer_id").size()
    # Users active in both pre and post or all customers
    did_df = customers[["customer_id"]].copy()
    did_df["is_night_user"] = did_df["customer_id"].isin(night_cust_ids).astype(int)
    did_df["pre_day_orders"] = did_df["customer_id"].map(day_pre).fillna(0)
    did_df["post_day_orders"] = did_df["customer_id"].map(day_post).fillna(0)
    did_df["delta_day_orders"] = did_df["post_day_orders"] - did_df["pre_day_orders"]

    nu = did_df[did_df["is_night_user"] == 1]
    du = did_df[did_df["is_night_user"] == 0]
    did_test = welch_ci(nu["delta_day_orders"].values, du["delta_day_orders"].values)
    # Also check by experiment group (causal check!)
    post_day_user = post[post["is_night"] == 0].groupby("customer_id").size()
    exp_day = exp_pre[["customer_id", "experiment_group", "pre_orders"]].copy()
    exp_day["post_day_orders"] = exp_day["customer_id"].map(post_day_user).fillna(0)
    exp_day["delta_day"] = exp_day["post_day_orders"] - exp_day["pre_orders"]
    exp_day_test = welch_ci(
        exp_day.loc[exp_day["experiment_group"] == "free_delivery", "delta_day"].values,
        exp_day.loc[exp_day["experiment_group"] == "control", "delta_day"].values,
    )

    bonus_halo = {
        "night_users_count": int(len(nu)),
        "day_only_users_count": int(len(du)),
        "night_users_pre_day_orders_avg": round(float(nu["pre_day_orders"].mean()), 3),
        "night_users_post_day_orders_avg": round(float(nu["post_day_orders"].mean()), 3),
        "day_only_pre_day_orders_avg": round(float(du["pre_day_orders"].mean()), 3),
        "day_only_post_day_orders_avg": round(float(du["post_day_orders"].mean()), 3),
        "did_delta_night_vs_day_only": did_test,
        "causal_free_delivery_day_orders_did": exp_day_test,
    }

    # 5. Bonus 2: 4-week night demand forecast (Weeks 17–20)
    wk_night_ts = (
        post[post["is_night"] == 1]
        .groupby(["week_num", "week_start"], as_index=False)
        .agg(night_orders=("order_id", "count"), gmv=("gmv", "sum"))
        .sort_values("week_num")
    )
    x = wk_night_ts["week_num"].values.astype(float)
    y = wk_night_ts["night_orders"].values.astype(float)
    slope, intercept, r_val, p_val, std_err = stats.linregress(x, y)
    # Prediction interval for next 4 weeks
    n = len(x)
    x_mean = np.mean(x)
    ssx = np.sum((x - x_mean) ** 2)
    y_hat = intercept + slope * x
    s_resid = np.sqrt(np.sum((y - y_hat) ** 2) / (n - 2)) if n > 2 else 0.0
    t_crit = stats.t.ppf(0.975, df=n - 2) if n > 2 else 1.96

    forecast_rows = []
    last_start = pd.Timestamp(wk_night_ts["week_start"].iloc[-1])
    for i, fw in enumerate(range(17, 21), start=1):
        pred = intercept + slope * fw
        se_pred = s_resid * np.sqrt(1 + 1 / n + (fw - x_mean) ** 2 / ssx)
        forecast_rows.append({
            "week_num": fw,
            "week_start": (last_start + pd.Timedelta(days=7 * i)).strftime("%Y-%m-%d"),
            "forecast_night_orders": round(float(pred), 0),
            "ci_low": round(float(pred - t_crit * se_pred), 0),
            "ci_high": round(float(pred + t_crit * se_pred), 0),
            "orders_per_store_night": round(float(pred / (16 * 7)), 2),
        })

    # Also build a compact summary of the data for the dashboard's Ask-the-Data chat
    analysis = {
        "unit_economics": {
            "day_vs_night": ue_day_night,
            "by_hour_band": ue_hour_band,
            "by_city_day_night": ue_city_day_night,
            "by_week_day_night": ue_week_day_night,
            "night_store_utilization": ue_city_night_store.to_dict(orient="records"),
            "breakeven_by_city": be_rows,
            "breakeven_overall": breakeven_overall,
        },
        "experiment": {
            "randomisation": {
                "n_free_delivery": n_treat,
                "n_control": n_ctrl,
                "srm_chi2": round(float(srm_chi2), 4),
                "srm_p_value": round(float(srm_p), 4),
                "city_chi2": round(float(city_chi2), 4),
                "city_p_value": round(float(city_p), 4),
                "pre_orders_balance": pre_orders_test,
                "pre_gmv_balance": pre_gmv_test,
            },
            "metrics": {
                "conversion_rate": conv_test,
                "night_orders_per_user": orders_per_user_test,
                "frequency_among_converters": freq_test,
                "aov_night_orders": aov_test,
                "delivery_fee_per_night_order": deliv_fee_test,
                "cm_before_store_per_night_order": cm_var_order_test,
                "cm_per_night_order": cm_order_test,
                "cm_before_store_per_assigned_user": cm_var_user_test,
            },
            "novelty_by_week": novelty_rows,
        },
        "bonus_daytime_halo": bonus_halo,
        "bonus_forecast": {
            "history": wk_night_ts.to_dict(orient="records"),
            "trend_slope_per_week": round(float(slope), 2),
            "r_squared": round(float(r_val ** 2), 4),
            "p_value": round(float(p_val), 4),
            "forecast_weeks_17_20": forecast_rows,
        },
    }

    with open(CLEAN_DIR / "analysis_results.json", "w", encoding="utf-8") as f:
        json.dump(analysis, f, indent=2)

    conn.close()

    # Print key headline results
    print("=== 12 BUSINESS QUESTIONS ===")
    for qid, res in q_results.items():
        print(f"{qid}: {res['question']}")
        for r in res["rows"]:
            print("   ", r)

    print("\n=== BREAKEVEN OVERALL ===")
    print(breakeven_overall)
    print("\n=== EXPERIMENT SUMMARY ===")
    print("SRM p-val:", analysis["experiment"]["randomisation"]["srm_p_value"])
    print("City balance p-val:", analysis["experiment"]["randomisation"]["city_p_value"])
    print("Pre-launch orders/user p-val:", analysis["experiment"]["randomisation"]["pre_orders_balance"]["p_value"])
    for k, v in analysis["experiment"]["metrics"].items():
        print(f"  {k}: treat={v.get('mean_treatment', v.get('rate_treatment_pct'))}, ctrl={v.get('mean_control', v.get('rate_control_pct'))}, lift%={v.get('lift_pct')}, p={v.get('p_value'):.4g}")

    print("\n=== NOVELTY BY WEEK ===")
    for row in novelty_rows:
        print(f"  Wk {row['week_num']}: treat={row['treat_orders_per_user']}, ctrl={row['ctrl_orders_per_user']}, lift={row['lift_pct']}%, p={row['p_value']}")

    print("\n=== BONUS: DAYTIME HALO ===")
    print("Night vs Day-only DiD delta:", did_test["diff"], "p=", did_test["p_value"])
    print("Causal Free Delivery Day DiD delta:", exp_day_test["diff"], "p=", exp_day_test["p_value"])

    print("\n=== BONUS: FORECAST ===")
    print("Slope/wk:", round(slope, 1), "R2:", round(r_val**2, 3), "p:", round(p_val, 4))
    for r in forecast_rows:
        print(" ", r)


if __name__ == "__main__":
    main()
