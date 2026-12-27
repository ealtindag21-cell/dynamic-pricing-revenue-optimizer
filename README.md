# European Dynamic Pricing & Revenue Optimisation Engine (SQL + Python + ML)

An end-to-end **Revenue Management & Price Elasticity** project modelling **15,000 European travel & e-commerce booking slots (€46.47M revenue)** across major European corridors (**Dublin–London, Dublin–Amsterdam, London–Frankfurt, Amsterdam–Luxembourg, and European Peak Leisure**). Built around real-world pricing analytics workflows at **Booking.com, Ryanair, Uber, and Amazon**.

---

## Executive Summary

| Metric | Verified Result |
|---|---|
| **Portfolio Analysed** | 15,000 booking slots · 415,784 units sold · **€46.47M revenue** |
| **Baseline Gross Profit & Margin** | **€27.17M gross profit** (**58.47%** gross margin) |
| **Demand Forecasting Model (Test Set, n = 3,000)** | **R² = 0.863** · **MAE = 3.41 units** · **MAPE = 11.86%** |
| **Estimated Base Price Elasticity** | **-1.58** (with lower elasticity for last-minute business bookings) |
| **Dynamic Pricing Gross Profit Lift (Test Set)** | **+4.91% (+€253,085)** → **~€1.27M full-portfolio equivalent** |
| **Highest-Lift Corridors** | **Dublin–London (+5.9%)** & **Amsterdam–Luxembourg (+5.8%)** |

---

## Key Analytics & Visualisations

### 1. Price Elasticity & Profit-Maximising Curve
Rather than maximising raw unit sales or setting rigid static prices, the econometric log-linear model balances volume drop-off against margin expansion per booking to pinpoint the exact profit-maximising price under peak demand.

![Price Elasticity and Profit Curve](outputs/01_elasticity_profit_curve.svg)

---

### 2. ML Dynamic Pricing vs. Static Historical Pricing
Simulated across **3,000 held-out test slots** under strict real-world guardrails (respecting remaining inventory limits and competitive price ceilings), dynamic pricing improves gross profit across every European corridor.

![Dynamic vs Static Profit Lift](outputs/02_dynamic_vs_static_revenue.svg)

---

## Repository Structure

```text
dynamic-pricing-revenue-optimizer/
├── data/
│   └── pricing_bookings.csv         # 4,000-row sample CSV (full 15k SQLite DB built via script)
├── sql/
│   └── pricing_analysis.sql         # 6 SQL queries (Segment, Seasonality, Competitor Gap, Window Fns)
├── src/
│   └── run_pricing_optimizer.py     # Data generator, SQLite runner, Ridge elasticity model & simulator
├── outputs/
│   ├── 01_elasticity_profit_curve.svg
│   ├── 02_dynamic_vs_static_revenue.svg
│   ├── summary_metrics.json
│   └── sql_results/                 # CSV exports of all 6 SQL queries
├── requirements.txt
└── README.md
```

## Run Locally

```bash
pip install -r requirements.txt
python3 src/run_pricing_optimizer.py
```

**Author:** Efe Altindag — BSc (Hons) Computer Science, University of the West of England (UWE Bristol)
