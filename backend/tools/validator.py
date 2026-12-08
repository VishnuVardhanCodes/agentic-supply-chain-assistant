"""Data quality validation, outlier detection, and stock anomaly checks."""

from typing import Any, Dict, List
import numpy as np


class DataValidator:
    """Validates SKU records, supplier health, and historical demand series."""

    @staticmethod
    def validate_sku_record(sku_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate integrity of SKU parameters and flag operational anomalies."""
        issues: List[str] = []
        warnings: List[str] = []

        current_stock = int(sku_data.get("current_stock", 0))
        in_transit = int(sku_data.get("in_transit_stock", 0))
        reserved = int(sku_data.get("reserved_stock", 0))
        unit_cost = float(sku_data.get("unit_cost", 0.0))
        selling_price = float(sku_data.get("selling_price", 0.0))
        lead_time = float(sku_data.get("lead_time_days", 0.0))
        moq = int(sku_data.get("moq", 1))

        if current_stock < 0:
            issues.append("Negative on-hand inventory detected.")
        if reserved > current_stock + in_transit:
            warnings.append("Reserved units exceed current + in-transit inventory.")
        if unit_cost <= 0:
            issues.append("Unit cost must be strictly positive.")
        if selling_price < unit_cost:
            warnings.append("Negative gross margin: selling price is below unit cost.")
        if lead_time <= 0 or lead_time > 120:
            warnings.append(f"Unusual supplier lead time ({lead_time} days).")
        if moq < 1:
            issues.append("Minimum order quantity (MOQ) must be >= 1.")

        return {
            "is_valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
        }

    @staticmethod
    def inspect_demand_series(
        units_sold: List[int],
        stockout_flags: List[bool] | None = None,
    ) -> Dict[str, Any]:
        """Detect demand spikes, censored stockout days, and zero-inflation."""
        if not units_sold:
            return {
                "data_points": 0,
                "anomaly_count": 0,
                "stockout_days": 0,
                "zero_demand_days": 0,
                "z_score_outliers": [],
                "cleaned_series": [],
                "quality_score": 0.0,
            }

        arr = np.array(units_sold, dtype=float)
        flags = stockout_flags or [False] * len(units_sold)

        mean = float(np.mean(arr))
        std = float(np.std(arr)) if len(arr) > 1 else 0.0
        outliers: List[Dict[str, Any]] = []

        if std > 1e-6:
            z_scores = (arr - mean) / std
            for idx, z in enumerate(z_scores):
                if abs(z) >= 2.5:
                    outliers.append(
                        {"day_index": idx, "value": float(arr[idx]), "z_score": round(float(z), 2)}
                    )

        # Impute censored stockout days using rolling median of non-stockout days
        non_stockout = [v for v, s in zip(arr, flags) if not s and v > 0]
        replacement_val = float(np.median(non_stockout)) if non_stockout else mean

        cleaned = []
        stockout_days = 0
        for val, is_stockout in zip(arr, flags):
            if is_stockout:
                stockout_days += 1
                cleaned.append(max(val, replacement_val))
            else:
                cleaned.append(float(val))

        zero_days = int(np.sum(arr == 0))
        penalty = min(0.4, (len(outliers) * 0.03) + (stockout_days * 0.015))
        quality_score = round(max(0.5, 1.0 - penalty), 3)

        return {
            "data_points": len(units_sold),
            "anomaly_count": len(outliers),
            "stockout_days": stockout_days,
            "zero_demand_days": zero_days,
            "z_score_outliers": outliers[:10],
            "cleaned_series": [round(x, 2) for x in cleaned],
            "quality_score": quality_score,
        }

    @staticmethod
    def validate_csv_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Validate uploaded CSV rows for bulk SKU ingestion."""
        required_cols = {"sku_code", "name", "category", "current_stock", "unit_cost", "selling_price"}
        if not rows:
            return {"valid": False, "error": "CSV file contains no data rows.", "valid_rows": [], "errors": []}

        missing = required_cols - set(rows[0].keys())
        if missing:
            return {
                "valid": False,
                "error": f"Missing required CSV columns: {', '.join(sorted(missing))}",
                "valid_rows": [],
                "errors": [],
            }

        valid_rows: List[Dict[str, Any]] = []
        errors: List[str] = []

        for idx, row in enumerate(rows, start=1):
            try:
                parsed = {
                    "sku_code": str(row["sku_code"]).strip(),
                    "name": str(row["name"]).strip(),
                    "category": str(row["category"]).strip(),
                    "warehouse": str(row.get("warehouse") or "US-East-DC").strip(),
                    "current_stock": int(float(row["current_stock"])),
                    "in_transit_stock": int(float(row.get("in_transit_stock") or 0)),
                    "unit_cost": float(row["unit_cost"]),
                    "selling_price": float(row["selling_price"]),
                    "lead_time_days": float(row.get("lead_time_days") or 7.0),
                    "moq": int(float(row.get("moq") or 10)),
                    "avg_daily_demand": float(row.get("avg_daily_demand") or 12.0),
                }
                check = DataValidator.validate_sku_record(parsed)
                if check["is_valid"]:
                    valid_rows.append(parsed)
                else:
                    errors.append(f"Row {idx} ({parsed['sku_code']}): {'; '.join(check['issues'])}")
            except (ValueError, TypeError) as exc:
                errors.append(f"Row {idx}: invalid numeric/field value ({exc})")

        return {
            "valid": len(valid_rows) > 0,
            "valid_rows": valid_rows,
            "errors": errors,
        }
