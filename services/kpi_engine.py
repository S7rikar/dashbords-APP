import pandas as pd
import numpy as np
from services.aggregation_engine import AggregationEngine, AggregationType

class KPIEngine:
    """
    Computes key performance indicators (KPIs) dynamically
    from numeric and date columns using the AggregationEngine.
    """

    @staticmethod
    def compute_kpis(df: pd.DataFrame, analysis_meta: dict) -> list[dict]:
        kpis = []
        total_rows = len(df)
        classifications = analysis_meta.get('classifications') or AggregationEngine.classify_dataset(df)

        # 1. Row count KPI
        kpis.append({
            'id': 'kpi_total_records',
            'title': 'Total Records',
            'value': f"{total_rows:,}",
            'subtitle': 'Rows in dataset',
            'icon': 'fa-database',
            'color': 'primary'
        })

        if df.empty:
            return kpis

        numeric_cols = [c for c, meta in classifications.items() if meta.get('is_numeric') and not meta.get('is_id')]

        colors = ['success', 'info', 'warning', 'primary', 'secondary']

        for idx, col in enumerate(numeric_cols):
            meta = classifications[col]
            series = pd.to_numeric(df[col], errors='coerce').dropna()
            if series.empty:
                continue

            agg_type = meta.get('default_aggregation', AggregationType.SUM)
            primary_val = AggregationEngine.aggregate_series(series, agg_type)
            title = AggregationEngine.get_kpi_title(col, agg_type)
            formatted_val = AggregationEngine.format_value(primary_val, meta, agg_type)

            # Subtitle information
            if agg_type == AggregationType.SUM:
                avg_val = series.mean()
                sub_fmt = AggregationEngine.format_value(avg_val, meta, AggregationType.AVERAGE)
                subtitle = f"Avg: {sub_fmt}"
            else:
                min_fmt = AggregationEngine.format_value(series.min(), meta, AggregationType.MIN)
                max_fmt = AggregationEngine.format_value(series.max(), meta, AggregationType.MAX)
                subtitle = f"Range: {min_fmt} - {max_fmt}"

            # Icon selection
            col_lower = col.lower()
            if meta.get('unit_prefix') == '$':
                icon = 'fa-dollar-sign'
            elif meta.get('unit_suffix') == '%':
                icon = 'fa-percent'
            elif any(kw in col_lower for kw in ['time', 'latency', 'duration', 'ms', 'speed', 'rate', 'sec']):
                icon = 'fa-clock'
            elif any(kw in col_lower for kw in ['score', 'rating', 'satisfaction', 'grade']):
                icon = 'fa-star'
            else:
                icon = 'fa-chart-bar'

            color = colors[idx % len(colors)]
            if 'profit' in col_lower or 'revenue' in col_lower:
                color = 'success'

            kpis.append({
                'id': f"kpi_{col.lower().replace(' ', '_')}",
                'title': title,
                'value': formatted_val,
                'subtitle': subtitle,
                'icon': icon,
                'color': color,
                'column': col,
                'agg_type': agg_type
            })

            if len(kpis) >= 6:
                break

        return kpis[:6]

