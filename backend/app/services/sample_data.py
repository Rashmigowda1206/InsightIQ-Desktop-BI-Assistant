from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd


PRODUCTS = [
    ("PRD-101", "QuantumBook Pro 16", "Electronics", 1499.0, 960.0, 1.35),
    ("PRD-102", "AeroNoise ANC Headphones", "Electronics", 299.0, 145.0, 1.45),
    ("PRD-103", "UltraView 4K Monitor", "Electronics", 549.0, 320.0, 1.25),
    ("PRD-104", "SmartHome Hub Gen 3", "Electronics", 189.0, 108.0, 0.72),  # Intentional recent softening
    ("PRD-201", "ErgoMesh Executive Chair", "Office Furniture", 469.0, 235.0, 1.20),
    ("PRD-202", "Apex Standing Desk", "Office Furniture", 699.0, 410.0, 1.15),
    ("PRD-203", "Modular Acoustic Panel", "Office Furniture", 149.0, 72.0, 0.95),
    ("PRD-301", "InsightCloud Team License", "Software & SaaS", 240.0, 38.0, 1.55),
    ("PRD-302", "VaultGuard Endpoint Suite", "Software & SaaS", 160.0, 24.0, 1.30),
    ("PRD-303", "FlowSync Automation Pro", "Software & SaaS", 120.0, 19.0, 1.10),
    ("PRD-401", "DockStation Thunderbolt 5", "Accessories", 229.0, 128.0, 1.28),
    ("PRD-402", "MechKey Tactile Wireless", "Accessories", 139.0, 62.0, 1.18),
    ("PRD-403", "ProStream 4K Webcam", "Accessories", 159.0, 92.0, 0.85),
    ("PRD-501", "Enterprise Onboarding Pack", "Services", 890.0, 390.0, 1.12),
    ("PRD-502", "Annual Priority SLA", "Services", 520.0, 140.0, 1.22),
]

REGIONS = ["North", "South", "East", "West", "Central"]
REGION_WEIGHTS = [0.19, 0.31, 0.21, 0.18, 0.11]
PAYMENT_METHODS = ["Credit Card", "Wire Transfer", "UPI / Instant Pay", "Corporate Invoice", "Debit Card"]
PAYMENT_WEIGHTS = [0.38, 0.22, 0.18, 0.14, 0.08]


def generate_sample_retail_csv(output_path: Path, n_rows: int = 10000, seed: int = 42) -> Path:
    """Generate a realistic ~10,000-row retail & B2B sales dataset with seasonal & regional dynamics."""
    rng = np.random.default_rng(seed)

    start_date = date(2025, 1, 1)
    end_date = date(2026, 12, 15)
    total_days = (end_date - start_date).days + 1

    # Generate dates with realistic upward growth + weekend boost + Q4 seasonal surge
    day_offsets = rng.integers(0, total_days, size=n_rows)
    dates = [start_date + timedelta(days=int(d)) for d in day_offsets]

    # Sort chronologically so Order_IDs are clean and monotonic
    order_idx = np.argsort(day_offsets)
    dates = [dates[i] for i in order_idx]
    day_offsets = day_offsets[order_idx]

    customer_pool = [f"CUST-{i:04d}" for i in range(1, 1451)]
    # Power-law customer weights so repeat buyers emerge naturally
    raw_cw = 1.0 / (np.arange(1, len(customer_pool) + 1) ** 0.55)
    cust_weights = raw_cw / raw_cw.sum()
    customer_ids = rng.choice(customer_pool, size=n_rows, p=cust_weights)

    prod_base_weights = np.array([p[5] for p in PRODUCTS])
    prod_base_weights = prod_base_weights / prod_base_weights.sum()

    rows = []
    for idx in range(n_rows):
        d = dates[idx]
        progress = day_offsets[idx] / max(total_days - 1, 1)

        # Region with intentional softening in North during late 2026
        reg_w = np.array(REGION_WEIGHTS, dtype=float)
        if progress > 0.72:
            reg_w[0] *= 0.65  # North dips slightly in recent months -> diagnostic insight!
            reg_w[1] *= 1.18  # South surges
        reg_w = reg_w / reg_w.sum()
        region = str(rng.choice(REGIONS, p=reg_w))

        # Product selection; SmartHome Hub Gen 3 slows in second half
        pw = prod_base_weights.copy()
        if progress > 0.65:
            pw[3] *= 0.42  # SmartHome Hub decline
            pw[7] *= 1.32  # SaaS expansion
        pw = pw / pw.sum()
        p_idx = int(rng.choice(len(PRODUCTS), p=pw))
        pid, pname, cat, base_price, base_cost, _ = PRODUCTS[p_idx]

        # Weekend + Q4 multiplier + growth trend
        is_weekend = d.weekday() >= 5
        q4_boost = 1.24 if d.month in (10, 11, 12) else (0.92 if d.month in (2, 7) else 1.0)
        trend_mult = 0.88 + 0.34 * progress
        qty_lam = (2.1 if cat in ("Accessories", "Software & SaaS") else 1.45) * q4_boost * (1.16 if is_weekend else 1.0)
        qty = int(max(1, min(14, rng.poisson(qty_lam) + 1)))

        discount = float(rng.choice([0.0, 0.0, 0.0, 0.05, 0.10, 0.15], p=[0.45, 0.15, 0.1, 0.15, 0.1, 0.05]))
        # Occasional anomaly spike in East/South Electronics
        price_noise = float(rng.normal(1.0, 0.035))
        unit_price = round(max(15.0, base_price * price_noise * (1.0 - discount)), 2)

        # North region had slight margin compression late 2026
        cost_mult = float(rng.normal(1.0, 0.04)) * (1.07 if (region == "North" and progress > 0.72) else 1.0)
        unit_cost = round(max(8.0, base_cost * cost_mult), 2)

        sales = round(qty * unit_price * trend_mult * (0.94 if region == "North" and progress > 0.72 else 1.0), 2)
        cost = round(qty * unit_cost * trend_mult, 2)
        profit = round(sales - cost, 2)

        payment = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_WEIGHTS))
        # Realistic tiny missing rate on Payment_Method (~0.25%) so data quality report is meaningful
        if idx % 411 == 17:
            payment = ""

        rows.append(
            {
                "Order_ID": f"ORD-{100000 + idx}",
                "Order_Date": d.isoformat(),
                "Customer_ID": str(customer_ids[idx]),
                "Product_ID": pid,
                "Product_Name": pname,
                "Category": cat,
                "Quantity": qty,
                "Unit_Price": unit_price,
                "Sales": sales,
                "Cost": cost,
                "Profit": profit,
                "Region": region,
                "Payment_Method": payment,
            }
        )

    df = pd.DataFrame(rows)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return output_path
