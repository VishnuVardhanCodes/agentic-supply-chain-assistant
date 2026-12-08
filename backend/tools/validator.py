"""CSV DataFrame validation for inventory_data.csv, sales_history.csv, and suppliers.csv."""

from typing import Dict, List, Optional
import pandas as pd


REQUIRED_INVENTORY_COLS = {
    "sku_id",
    "name",
    "category",
    "on_hand_stock",
    "incoming_stock",
    "backlog",
    "lead_time",
    "unit_cost",
    "holding_cost",
    "shortage_cost",
}

REQUIRED_SALES_COLS = {"sku_id", "sale_date", "quantity_sold"}

REQUIRED_SUPPLIER_COLS = {
    "supplier_id",
    "name",
    "category",
    "unit_price",
    "lead_time",
    "moq",
    "reliability_score",
}


def validate_uploaded_dataframes(
    inventory_df: Optional[pd.DataFrame] = None,
    sales_df: Optional[pd.DataFrame] = None,
    suppliers_df: Optional[pd.DataFrame] = None,
) -> Dict[str, object]:
    """Validate uploaded supply chain CSV DataFrames and return structured report."""
    errors: List[str] = []
    warnings: List[str] = []
    record_counts: Dict[str, int] = {}

    if inventory_df is None and sales_df is None and suppliers_df is None:
        return {
            "valid": False,
            "errors": ["At least one CSV file must be provided."],
            "warnings": [],
            "record_counts": {},
        }

    if inventory_df is not None:
        record_counts["inventory_rows"] = int(len(inventory_df))
        missing = REQUIRED_INVENTORY_COLS - set(inventory_df.columns)
        if missing:
            errors.append(f"inventory_data.csv missing columns: {', '.join(sorted(missing))}")
        else:
            if inventory_df[list(REQUIRED_INVENTORY_COLS)].isnull().any().any():
                null_cols = [
                    c for c in REQUIRED_INVENTORY_COLS if inventory_df[c].isnull().any()
                ]
                errors.append(f"inventory_data.csv contains null values in: {', '.join(sorted(null_cols))}")

            dups = inventory_df["sku_id"][inventory_df["sku_id"].duplicated()].tolist()
            if dups:
                errors.append(f"inventory_data.csv has duplicate sku_id(s): {', '.join(map(str, dups[:10]))}")

            neg_stock = inventory_df[pd.to_numeric(inventory_df["on_hand_stock"], errors="coerce") < 0]
            if len(neg_stock) > 0:
                errors.append(
                    f"inventory_data.csv has {len(neg_stock)} row(s) with negative on_hand_stock."
                )

            bad_lt = inventory_df[pd.to_numeric(inventory_df["lead_time"], errors="coerce") <= 0]
            if len(bad_lt) > 0:
                errors.append(
                    f"inventory_data.csv has {len(bad_lt)} row(s) with lead_time <= 0."
                )

            high_backlog = inventory_df[
                pd.to_numeric(inventory_df["backlog"], errors="coerce")
                > pd.to_numeric(inventory_df["on_hand_stock"], errors="coerce")
            ]
            if len(high_backlog) > 0:
                warnings.append(
                    f"{len(high_backlog)} SKU(s) currently have backlog exceeding on_hand_stock."
                )

    if sales_df is not None:
        record_counts["sales_rows"] = int(len(sales_df))
        missing = REQUIRED_SALES_COLS - set(sales_df.columns)
        if missing:
            errors.append(f"sales_history.csv missing columns: {', '.join(sorted(missing))}")
        else:
            if sales_df[list(REQUIRED_SALES_COLS)].isnull().any().any():
                errors.append("sales_history.csv contains null values in required columns.")
            neg_sales = sales_df[pd.to_numeric(sales_df["quantity_sold"], errors="coerce") < 0]
            if len(neg_sales) > 0:
                errors.append(f"sales_history.csv has {len(neg_sales)} negative quantity_sold row(s).")

    if suppliers_df is not None:
        record_counts["supplier_rows"] = int(len(suppliers_df))
        missing = REQUIRED_SUPPLIER_COLS - set(suppliers_df.columns)
        if missing:
            errors.append(f"suppliers.csv missing columns: {', '.join(sorted(missing))}")
        else:
            if suppliers_df[list(REQUIRED_SUPPLIER_COLS)].isnull().any().any():
                errors.append("suppliers.csv contains null values in required columns.")
            dups = suppliers_df["supplier_id"][suppliers_df["supplier_id"].duplicated()].tolist()
            if dups:
                errors.append(f"suppliers.csv has duplicate supplier_id(s): {', '.join(map(str, dups[:10]))}")
            bad_lt = suppliers_df[pd.to_numeric(suppliers_df["lead_time"], errors="coerce") <= 0]
            if len(bad_lt) > 0:
                errors.append(f"suppliers.csv has {len(bad_lt)} row(s) with lead_time <= 0.")
            bad_rel = suppliers_df[
                (pd.to_numeric(suppliers_df["reliability_score"], errors="coerce") <= 0)
                | (pd.to_numeric(suppliers_df["reliability_score"], errors="coerce") > 1.0)
            ]
            if len(bad_rel) > 0:
                warnings.append("suppliers.csv has reliability_score outside (0, 1].")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "record_counts": record_counts,
    }
