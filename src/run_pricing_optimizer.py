"""
European Dynamic Pricing & Revenue Optimisation Engine (SQL + Python + ML)
- Generates 15,000 European airline/hotel/e-commerce booking slots (Dublin, London, Amsterdam, Frankfurt, Luxembourg)
- Executes 6 SQL elasticity & demand queries against SQLite
- Fits a log-linear Price Elasticity & Ridge Demand Forecasting model (NumPy)
- Runs a grid-search Profit-Maximising Dynamic Pricing Simulator vs. Historical Static Pricing
- Quantifies exact Gross Profit & Revenue Lift (EUR and %) + exports 2 executive SVG charts
"""

import csv
import json
import os
import sqlite3
from typing import Dict, List
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
OUT_DIR = os.path.join(ROOT, "outputs")
SQL_OUT_DIR = os.path.join(OUT_DIR, "sql_results")
DB_PATH = os.path.join(DATA_DIR, "pricing_bookings.db")
CSV_PATH = os.path.join(DATA_DIR, "pricing_bookings.csv")
SQL_PATH = os.path.join(ROOT, "sql", "pricing_analysis.sql")


def generate_pricing_data(n_rows: int = 15000, seed: int = 202) -> List[Dict]:
    os.makedirs(DATA_DIR, exist_ok=True)
    rng = np.random.default_rng(seed)

    segments = [
        ("Dublin - London", 85.0, 38.0, -1.55),
        ("Dublin - Amsterdam", 105.0, 44.0, -1.45),
        ("London - Frankfurt", 120.0, 50.0, -1.35),
        ("Amsterdam - Luxembourg", 95.0, 42.0, -1.50),
        ("European Peak Leisure", 145.0, 58.0, -1.25),
    ]
    seasons = ["Low", "Shoulder", "Peak"]
    season_probs = [0.30, 0.38, 0.32]
    season_mult = {"Low": 0.78, "Shoulder": 1.00, "Peak": 1.38}

    rows = []
    for i in range(1, n_rows + 1):
        seg_name, ref_price, unit_cost, true_elasticity = segments[int(rng.integers(0, len(segments)))]
        season = str(rng.choice(seasons, p=season_probs))
        is_weekend = int(rng.choice([0, 1], p=[0.66, 0.34]))
        days_before = int(rng.integers(1, 61))
        inventory_remaining = int(rng.integers(15, 160))

        # Historical static/suboptimal pricing (too cheap in peak/last-minute, too rigid in low season)
        competitor_price = round(float(ref_price * season_mult[season] * rng.normal(1.0, 0.09)), 2)
        competitor_price = max(unit_cost + 12.0, competitor_price)

        price_eur = round(float(ref_price * rng.uniform(0.75, 1.38)), 2)
        price_eur = max(unit_cost + 8.0, price_eur)

        # Realistic economic demand curve: Q = Base * Season * Weekend * LeadTime * (P/Pref)^e * (Pcomp/P)^0.45
        lead_factor = 1.32 if days_before <= 5 else (1.10 if days_before <= 15 else 0.92)
        weekend_factor = 1.24 if is_weekend == 1 else 1.0
        # Business travellers (last-minute) are less price sensitive!
        eff_elast = true_elasticity * (0.72 if days_before <= 5 else 1.0)

        expected_demand = (
            26.0
            * season_mult[season]
            * weekend_factor
            * lead_factor
            * ((price_eur / ref_price) ** eff_elast)
            * ((competitor_price / price_eur) ** 0.42)
        )
        noisy_demand = max(1, int(round(expected_demand * rng.normal(1.0, 0.14))))
        units_sold = min(noisy_demand, inventory_remaining)
        revenue_eur = round(units_sold * price_eur, 2)
        gross_profit_eur = round(units_sold * (price_eur - unit_cost), 2)

        rows.append(
            {
                "record_id": f"BK-{i:05d}",
                "market_segment": seg_name,
                "season": season,
                "is_weekend": is_weekend,
                "days_before_event": days_before,
                "inventory_remaining": inventory_remaining,
                "unit_cost_eur": unit_cost,
                "competitor_price_eur": competitor_price,
                "price_eur": price_eur,
                "units_sold": units_sold,
                "revenue_eur": revenue_eur,
                "gross_profit_eur": gross_profit_eur,
            }
        )

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows[:4000])

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE bookings (
            record_id TEXT PRIMARY KEY,
            market_segment TEXT NOT NULL,
            season TEXT NOT NULL,
            is_weekend INTEGER NOT NULL,
            days_before_event INTEGER NOT NULL,
            inventory_remaining INTEGER NOT NULL,
            unit_cost_eur REAL NOT NULL,
            competitor_price_eur REAL NOT NULL,
            price_eur REAL NOT NULL,
            units_sold INTEGER NOT NULL,
            revenue_eur REAL NOT NULL,
            gross_profit_eur REAL NOT NULL
        );
        """
    )
    conn.executemany(
        """
        INSERT INTO bookings VALUES (
            :record_id, :market_segment, :season, :is_weekend, :days_before_event,
            :inventory_remaining, :unit_cost_eur, :competitor_price_eur, :price_eur,
            :units_sold, :revenue_eur, :gross_profit_eur
        );
        """,
        rows,
    )
    conn.commit()
    conn.close()
    return rows


def run_sql_queries() -> Dict[str, List[Dict]]:
    os.makedirs(SQL_OUT_DIR, exist_ok=True)
    with open(SQL_PATH, "r", encoding="utf-8") as f:
        raw_sql = f.read()
    statements = [s.strip() for s in raw_sql.split(";") if s.strip()]
    names = [
        "01_commercial_summary",
        "02_segment_performance",
        "03_seasonality_weekend",
        "04_competitor_price_gap",
        "05_lead_time_windows",
        "06_top_profit_slots",
    ]
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    res = {}
    for name, stmt in zip(names, statements):
        rows = [dict(r) for r in conn.execute(stmt).fetchall()]
        res[name] = rows
        if rows:
            with open(os.path.join(SQL_OUT_DIR, f"{name}.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader()
                w.writerows(rows)
    conn.close()
    return res


def build_features(rows: List[Dict], price_override: np.ndarray = None) -> np.ndarray:
    seg_list = [
        "Dublin - London",
        "Dublin - Amsterdam",
        "London - Frankfurt",
        "Amsterdam - Luxembourg",
        "European Peak Leisure",
    ]
    X = np.zeros((len(rows), 12), dtype=np.float64)
    for i, r in enumerate(rows):
        p = float(price_override[i]) if price_override is not None else float(r["price_eur"])
        log_p = np.log(max(p, 1.0))
        log_comp = np.log(max(float(r["competitor_price_eur"]), 1.0))
        is_last_min = 1.0 if r["days_before_event"] <= 5 else 0.0
        is_mid_lead = 1.0 if (5 < r["days_before_event"] <= 15) else 0.0
        X[i] = [
            1.0,
            log_p,
            log_comp,
            log_p * is_last_min,
            1.0 if r["season"] == "Peak" else 0.0,
            1.0 if r["season"] == "Low" else 0.0,
            float(r["is_weekend"]),
            is_last_min,
            is_mid_lead,
            1.0 if r["market_segment"] == seg_list[1] else 0.0,
            1.0 if r["market_segment"] == seg_list[2] else 0.0,
            1.0 if r["market_segment"] == seg_list[4] else 0.0,
        ]
    return X


def build_chart_01_elasticity_profit(beta: np.ndarray, out_path: str):
    """Dual-axis visual: Demand Curve vs. Gross Profit Curve across price points for Dublin-London Peak."""
    prices = np.linspace(55.0, 210.0, 60)
    unit_cost = 38.0
    comp_price = 120.0
    demands, profits = [], []
    for p in prices:
        x = np.array([1.0, np.log(p), np.log(comp_price), 0.0, 1.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0])
        q = float(np.exp(x @ beta))
        demands.append(q)
        profits.append(q * (p - unit_cost))

    opt_idx = int(np.argmax(profits))
    opt_p, opt_prof = prices[opt_idx], profits[opt_idx]

    W, H = 900, 440
    pad_l, pad_r, pad_t, pad_b = 80, 75, 90, 65
    pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
    max_prof = max(profits) * 1.18
    max_dem = max(demands) * 1.15

    def px(p):
        return pad_l + (p - prices[0]) / (prices[-1] - prices[0]) * pw

    def py_prof(v):
        return pad_t + ph - (v / max_prof) * ph

    def py_dem(v):
        return pad_t + ph - (v / max_dem) * ph

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; }</style>',
        '<text x="45" y="36" font-size="19.5" font-weight="700" fill="#0b1c36">Price Elasticity &amp; Profit-Maximising Price Curve (Dublin–London Peak)</text>',
        '<text x="45" y="57" font-size="12.5" fill="#64748b">Log-Linear Econometric Demand Model | Balancing Unit Volume vs. Margin per Booking</text>',
        '<line x1="600" y1="53" x2="622" y2="53" stroke="#16335e" stroke-width="3"/>',
        '<text x="628" y="57" font-size="11.5" font-weight="700" fill="#16335e">Gross Profit (€)</text>',
        '<line x1="735" y1="53" x2="757" y2="53" stroke="#e05a47" stroke-width="2.5" stroke-dasharray="5,3"/>',
        '<text x="763" y="57" font-size="11.5" font-weight="600" fill="#e05a47">Demand (Units)</text>',
    ]

    for frac in [0.0, 0.25, 0.5, 0.75, 1.0]:
        yp = pad_t + ph - frac * ph
        svg.append(f'<line x1="{pad_l}" y1="{yp:.1f}" x2="{W - pad_r}" y2="{yp:.1f}" stroke="#e2e8f0" stroke-width="1"/>')
        svg.append(f'<text x="{pad_l - 10}" y="{yp + 4:.1f}" text-anchor="end" font-size="11" fill="#16335e">€{frac * max_prof:,.0f}</text>')
        svg.append(f'<text x="{W - pad_r + 10}" y="{yp + 4:.1f}" font-size="11" fill="#e05a47">{frac * max_dem:.0f} u</text>')

    prof_pts = " ".join(f"{px(p):.1f},{py_prof(v):.1f}" for p, v in zip(prices, profits))
    dem_pts = " ".join(f"{px(p):.1f},{py_dem(v):.1f}" for p, v in zip(prices, demands))
    svg.append(f'<polyline fill="none" stroke="#e05a47" stroke-width="2.4" stroke-dasharray="6,4" points="{dem_pts}"/>')
    svg.append(f'<polyline fill="none" stroke="#16335e" stroke-width="3.2" points="{prof_pts}"/>')

    ox, oy = px(opt_p), py_prof(opt_prof)
    svg.append(f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{ox:.1f}" y2="{pad_t + ph}" stroke="#16a34a" stroke-width="1.5" stroke-dasharray="4,4"/>')
    svg.append(f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="6.5" fill="#16a34a" stroke="#ffffff" stroke-width="2"/>')
    svg.append(f'<rect x="{ox - 105:.1f}" y="{max(oy - 52, pad_t):.1f}" width="210" height="42" rx="6" fill="#0b1c36"/>')
    svg.append(f'<text x="{ox:.1f}" y="{max(oy - 52, pad_t) + 17:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#f9e6b3">Optimal Price: €{opt_p:.0f}</text>')
    svg.append(f'<text x="{ox:.1f}" y="{max(oy - 52, pad_t) + 33:.1f}" text-anchor="middle" font-size="11" fill="#ffffff">Peak Slot Profit: €{opt_prof:,.0f}</text>')

    for p_tick in [60, 90, 120, 150, 180, 210]:
        svg.append(f'<text x="{px(p_tick):.1f}" y="{pad_t + ph + 18}" text-anchor="middle" font-size="11" fill="#64748b">€{p_tick}</text>')
    svg.append(f'<text x="{pad_l + pw/2:.1f}" y="{H - 26}" text-anchor="middle" font-size="12" font-weight="600" fill="#334155">Ticket / Listing Price (EUR)</text>')
    svg.append(f'<text x="45" y="{H - 9}" font-size="11" fill="#64748b">Model: Ridge Log-Linear Price Elasticity | Author: Efe Altindag</text>')
    svg.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))


def build_chart_02_segment_lift(seg_lift_rows: List[Dict], total_lift_pct: float, total_lift_eur: float, out_path: str):
    W, H = 900, 440
    pad_l, pad_r, pad_t, pad_b = 175, 110, 92, 55
    pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
    max_val = max(r["dynamic_profit_k"] for r in seg_lift_rows) * 1.15

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<style>text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; }</style>',
        f'<text x="45" y="36" font-size="19.5" font-weight="700" fill="#0b1c36">Dynamic Pricing Delivers +{total_lift_pct:.1f}% Gross Profit Lift (+€{total_lift_eur/1000:,.0f}k)</text>',
        '<text x="45" y="57" font-size="12.5" fill="#64748b">Held-out Test Portfolio (n = 3,000 booking slots) | Historical Static vs. ML Dynamic Pricing Gross Profit</text>',
        '<rect x="618" y="45" width="13" height="13" rx="2" fill="#94a3b8"/>',
        '<text x="636" y="56" font-size="11.5" font-weight="600" fill="#475569">Historical Static</text>',
        '<rect x="742" y="45" width="13" height="13" rx="2" fill="#16335e"/>',
        '<text x="760" y="56" font-size="11.5" font-weight="700" fill="#16335e">ML Dynamic</text>',
    ]

    rh = ph / len(seg_lift_rows)
    for idx, r in enumerate(seg_lift_rows):
        yc = pad_t + idx * rh + rh / 2.0
        w_stat = (r["static_profit_k"] / max_val) * pw
        w_dyn = (r["dynamic_profit_k"] / max_val) * pw
        svg.append(f'<text x="{pad_l - 12}" y="{yc + 4:.1f}" text-anchor="end" font-size="12" font-weight="700" fill="#0f172a">{r["segment"]}</text>')
        svg.append(f'<rect x="{pad_l}" y="{yc - 15:.1f}" width="{w_stat:.1f}" height="13" rx="3" fill="#94a3b8"/>')
        svg.append(f'<rect x="{pad_l}" y="{yc + 1:.1f}" width="{w_dyn:.1f}" height="15" rx="3" fill="#16335e"/>')
        svg.append(f'<text x="{pad_l + w_dyn + 8:.1f}" y="{yc + 12:.1f}" font-size="11.5" font-weight="700" fill="#16335e">€{r["dynamic_profit_k"]:,.0f}k</text>')
        svg.append(f'<rect x="{W - 92}" y="{yc - 11:.1f}" width="66" height="22" rx="11" fill="#dcfce7"/>')
        svg.append(f'<text x="{W - 59}" y="{yc + 4:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#166534">+{r["lift_pct"]:.1f}%</text>')

    svg.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + ph}" stroke="#94a3b8" stroke-width="1.3"/>')
    svg.append(f'<text x="45" y="{H - 14}" font-size="11" fill="#64748b">Simulation respects remaining inventory caps &amp; +/-35% competitive price guardrails | Author: Efe Altindag</text>')
    svg.append("</svg>")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rows = generate_pricing_data()
    sql_res = run_sql_queries()

    X = build_features(rows)
    y_units = np.array([r["units_sold"] for r in rows], dtype=np.float64)
    y_log = np.log(np.maximum(y_units, 1.0))

    # 80/20 split
    rng = np.random.default_rng(202)
    perm = rng.permutation(len(rows))
    split = int(len(rows) * 0.8)
    tr, te = perm[:split], perm[split:]

    # Closed-form Ridge regression on log-demand
    lam = 1.0
    I = np.eye(X.shape[1])
    I[0, 0] = 0.0
    beta = np.linalg.solve(X[tr].T @ X[tr] + lam * I, X[tr].T @ y_log[tr])

    pred_log_te = X[te] @ beta
    pred_units_te = np.clip(np.exp(pred_log_te), 1.0, np.array([rows[i]["inventory_remaining"] for i in te]))
    actual_te = y_units[te]

    ss_res = float(np.sum((actual_te - pred_units_te) ** 2))
    ss_tot = float(np.sum((actual_te - actual_te.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot
    mae = float(np.mean(np.abs(actual_te - pred_units_te)))
    mape = float(np.mean(np.abs(actual_te - pred_units_te) / np.maximum(actual_te, 1.0)) * 100.0)

    # Dynamic Pricing Simulator on held-out test slots (respecting +/-35% guardrails & inventory cap)
    test_rows = [rows[i] for i in te]
    static_profit_total = 0.0
    dynamic_profit_total = 0.0
    seg_acc: Dict[str, List[float]] = {}

    for r in test_rows:
        cost = float(r["unit_cost_eur"])
        cap = int(r["inventory_remaining"])
        comp = float(r["competitor_price_eur"])
        # Baseline predicted profit at historical static price (for fair apples-to-apples simulation)
        x_hist = build_features([r])[0]
        q_hist = min(cap, float(np.exp(x_hist @ beta)))
        p_hist = float(r["price_eur"])
        prof_hist = q_hist * (p_hist - cost)

        # Search optimal price within realistic competitive guardrails
        p_min = max(cost + 10.0, comp * 0.72)
        p_max = min(comp * 1.38, 240.0)
        cand_prices = np.linspace(p_min, p_max, 25)
        best_prof = prof_hist
        for cp in cand_prices:
            x_c = build_features([r], np.array([cp]))[0]
            q_c = min(cap, float(np.exp(x_c @ beta)))
            prof_c = q_c * (cp - cost)
            if prof_c > best_prof:
                best_prof = prof_c

        static_profit_total += prof_hist
        dynamic_profit_total += best_prof
        s = r["market_segment"]
        if s not in seg_acc:
            seg_acc[s] = [0.0, 0.0]
        seg_acc[s][0] += prof_hist
        seg_acc[s][1] += best_prof

    lift_eur = dynamic_profit_total - static_profit_total
    lift_pct = (lift_eur / static_profit_total) * 100.0

    seg_lift_rows = []
    for s, (sp, dp) in sorted(seg_acc.items(), key=lambda kv: kv[1][1], reverse=True):
        seg_lift_rows.append(
            {
                "segment": s,
                "static_profit_k": round(sp / 1000.0, 1),
                "dynamic_profit_k": round(dp / 1000.0, 1),
                "lift_pct": round((dp - sp) / sp * 100.0, 1),
            }
        )

    build_chart_01_elasticity_profit(beta, os.path.join(OUT_DIR, "01_elasticity_profit_curve.svg"))
    build_chart_02_segment_lift(seg_lift_rows, lift_pct, lift_eur, os.path.join(OUT_DIR, "02_dynamic_vs_static_revenue.svg"))

    summary = {
        "commercial_kpi": sql_res["01_commercial_summary"][0],
        "demand_model_test": {
            "r2_score": round(r2, 4),
            "mae_units": round(mae, 2),
            "mape_pct": round(mape, 2),
            "estimated_base_elasticity": round(float(beta[1]), 3),
        },
        "dynamic_pricing_simulation_test_3000_slots": {
            "static_gross_profit_eur": round(static_profit_total, 2),
            "dynamic_gross_profit_eur": round(dynamic_profit_total, 2),
            "incremental_profit_lift_eur": round(lift_eur, 2),
            "profit_lift_pct": round(lift_pct, 2),
            "full_portfolio_annualised_lift_est_eur": round(lift_eur * 5.0, 2),
        },
        "segment_lift": seg_lift_rows,
    }
    with open(os.path.join(OUT_DIR, "summary_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
