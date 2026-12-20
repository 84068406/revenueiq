# RevenueIQ Data Dictionary

| Entity | Key Columns | Purpose |
|---|---|---|
| `orders` | `external_order_id`, `order_date`, `gross_amount`, `discount_amount`, `tax_amount`, `shipping_cost`, `refund_amount`, `net_revenue`, `cogs_amount`, `payment_status`, `is_duplicate_flag` | Canonical financial transaction ledger |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price`, `discount_amount`, `line_revenue`, `line_cogs` | Product-level line revenue and cost attribution |
| `customers` | `external_id`, `name`, `region`, `country`, `segment_tier`, `first_order_date` | Customer master supporting RFM & cohort analysis |
| `products` | `sku`, `name`, `category_name`, `list_price`, `unit_cost`, `is_recurring` | SKU catalog supporting profitability & Pareto |
| `expenses` | `expense_date`, `category`, `department`, `vendor`, `amount`, `budget_amount`, `is_fixed` | Operating expenditure ledger & break-even inputs |
| `leakage_findings` | `category`, `severity`, `confidence_type`, `estimated_amount`, `evidence`, `recommended_action`, `status` | Confirmed vs suspected revenue leakage audits |
| `anomalies` | `detection_date`, `domain`, `method`, `severity`, `metric_value`, `expected_value`, `deviation_pct`, `status` | Isolation Forest, Z-Score & IQR statistical outliers |
| `forecast_runs` | `target`, `horizon_days`, `selected_model`, `metrics_json`, `model_comparison`, `assumptions` | ML benchmark metadata and winning model artifact |
| `saved_scenarios` | `name`, `scenario_type`, `parameters`, `results` | Persisted what-if simulations for side-by-side comparison |
