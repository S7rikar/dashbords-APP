import re
import pandas as pd
import numpy as np

class AggregationType:
    SUM = 'SUM'
    AVERAGE = 'AVERAGE'
    COUNT = 'COUNT'
    MIN = 'MIN'
    MAX = 'MAX'

class AggregationEngine:
    """
    Semantic Metric & Aggregation Classification System.
    Determines appropriate aggregation rules (SUM, AVERAGE, COUNT, etc.)
    based on column names, data types, value distributions, unique ratios,
    and domain context.
    """

    # Keyword patterns for AVERAGE
    AVG_PATTERNS = [
        r'unit[_\s]?price', r'price[_\s]?per', r'cost[_\s]?per', r'rate[_\s]?per',
        r'rating', r'score', r'satisfaction', r'grade', r'star',
        r'pct', r'percent', r'percentage', r'%', r'ratio', r'fraction',
        r'usage', r'utilization', r'load', r'capacity',
        r'response[_\s]?time', r'latency', r'duration', r'delay', r'lag', r'ms$', r'seconds$',
        r'per[_\s]?sec', r'per[_\s]?second', r'rps$', r'tps$', r'fps$', r'speed', r'throughput', r'rate',
        r'tenure', r'age', r'years', r'months', r'avg', r'average'
    ]

    # Keyword patterns for SUM
    SUM_PATTERNS = [
        r'units[_\s]?sold', r'quantity', r'qty', r'units$', r'volume', r'item[_\s]?count',
        r'revenue', r'sales', r'profit', r'cost$', r'expense', r'amount$', r'total',
        r'hours', r'overtime', r'training', r'budget', r'count$'
    ]

    # Keyword patterns for ID/COUNT
    ID_PATTERNS = [
        r'id$', r'code$', r'number$', r'num$', r'uuid$', r'sku$', r'index$', r'^id[_\s]', r'^emp', r'^ord'
    ]

    @classmethod
    def classify_column(cls, col_name: str, series: pd.Series, total_rows: int = 0) -> dict:
        col_clean = str(col_name).strip()
        col_lower = col_clean.lower()
        unique_count = int(series.nunique(dropna=True)) if not series.empty else 0
        total_non_null = int(series.dropna().count())
        unique_ratio = (unique_count / total_non_null) if total_non_null > 0 else 0.0

        # Check if column is datetime
        if pd.api.types.is_datetime64_any_dtype(series):
            return {
                'name': col_clean,
                'data_type': 'datetime',
                'semantic_type': 'datetime',
                'default_aggregation': AggregationType.COUNT,
                'unit_prefix': '',
                'unit_suffix': '',
                'is_numeric': False,
                'is_id': False
            }

        # Check if non-numeric
        if not pd.api.types.is_numeric_dtype(series):
            is_id_name = any(re.search(pat, col_lower) for pat in cls.ID_PATTERNS)
            return {
                'name': col_clean,
                'data_type': 'categorical' if not is_id_name else 'identifier',
                'semantic_type': 'categorical' if not is_id_name else 'identifier',
                'default_aggregation': AggregationType.COUNT,
                'unit_prefix': '',
                'unit_suffix': '',
                'is_numeric': False,
                'is_id': is_id_name
            }

        # It's numeric! Check for ID / Identifier first
        is_id_name = any(re.search(pat, col_lower) for pat in cls.ID_PATTERNS)
        if is_id_name:
            return {
                'name': col_clean,
                'data_type': 'numeric',
                'semantic_type': 'identifier',
                'default_aggregation': AggregationType.COUNT,
                'unit_prefix': '',
                'unit_suffix': '',
                'is_numeric': True,
                'is_id': True
            }

        # Detect Currency / Unit Suffix
        unit_prefix = '$' if any(kw in col_lower for kw in ['revenue', 'sales', 'profit', 'cost', 'price', 'salary', 'income', 'budget', 'amount', 'expense']) else ''
        unit_suffix = ''
        if any(kw in col_lower for kw in ['pct', 'percent', 'percentage', '%']):
            unit_suffix = '%'
        elif any(kw in col_lower for kw in ['ms', 'latency', 'response time']):
            unit_suffix = ' ms'
        elif any(kw in col_lower for kw in ['per sec', 'per_sec', 'rps']):
            unit_suffix = ' /sec'

        # Check specific AVG patterns
        if any(re.search(pat, col_lower) for pat in cls.AVG_PATTERNS):
            return {
                'name': col_clean,
                'data_type': 'numeric',
                'semantic_type': 'average_metric',
                'default_aggregation': AggregationType.AVERAGE,
                'unit_prefix': unit_prefix,
                'unit_suffix': unit_suffix,
                'is_numeric': True,
                'is_id': False
            }

        # Check specific SUM patterns
        if any(re.search(pat, col_lower) for pat in cls.SUM_PATTERNS):
            return {
                'name': col_clean,
                'data_type': 'numeric',
                'semantic_type': 'sum_metric',
                'default_aggregation': AggregationType.SUM,
                'unit_prefix': unit_prefix,
                'unit_suffix': unit_suffix,
                'is_numeric': True,
                'is_id': False
            }

        # Fallback for generic numeric:
        if pd.api.types.is_float_dtype(series) or unit_prefix or unit_suffix:
            default_agg = AggregationType.AVERAGE
        else:
            default_agg = AggregationType.SUM

        return {
            'name': col_clean,
            'data_type': 'numeric',
            'semantic_type': 'generic_numeric',
            'default_aggregation': default_agg,
            'unit_prefix': unit_prefix,
            'unit_suffix': unit_suffix,
            'is_numeric': True,
            'is_id': False
        }

    @classmethod
    def classify_dataset(cls, df: pd.DataFrame) -> dict:
        total_rows = len(df)
        classifications = {}
        for col in df.columns:
            classifications[col] = cls.classify_column(col, df[col], total_rows)
        return classifications

    @classmethod
    def aggregate_series(cls, series: pd.Series, agg_type: str) -> float:
        num_s = pd.to_numeric(series, errors='coerce').dropna()
        if num_s.empty:
            return 0.0
        
        if agg_type == AggregationType.SUM:
            return float(num_s.sum())
        elif agg_type == AggregationType.AVERAGE:
            return float(num_s.mean())
        elif agg_type == AggregationType.COUNT:
            return float(len(series))
        elif agg_type == AggregationType.MIN:
            return float(num_s.min())
        elif agg_type == AggregationType.MAX:
            return float(num_s.max())
        else:
            return float(num_s.sum())

    @classmethod
    def aggregate_group(cls, df: pd.DataFrame, group_col: str, val_col: str, agg_type: str) -> pd.DataFrame:
        if df.empty or group_col not in df.columns or val_col not in df.columns:
            return pd.DataFrame(columns=[group_col, val_col])

        temp_df = df[[group_col, val_col]].copy()
        temp_df[val_col] = pd.to_numeric(temp_df[val_col], errors='coerce')
        
        if agg_type == AggregationType.AVERAGE:
            grouped = temp_df.groupby(group_col, as_index=False)[val_col].mean()
        elif agg_type == AggregationType.COUNT:
            grouped = temp_df.groupby(group_col, as_index=False)[val_col].count()
        elif agg_type == AggregationType.MIN:
            grouped = temp_df.groupby(group_col, as_index=False)[val_col].min()
        elif agg_type == AggregationType.MAX:
            grouped = temp_df.groupby(group_col, as_index=False)[val_col].max()
        else: # SUM
            grouped = temp_df.groupby(group_col, as_index=False)[val_col].sum()
            
        return grouped.dropna()

    @classmethod
    def get_kpi_title(cls, col_name: str, agg_type: str) -> str:
        col_clean = str(col_name).strip()
        col_lower = col_clean.lower()

        if col_lower.startswith('total ') or col_lower.startswith('avg ') or col_lower.startswith('average ') or col_lower.startswith('minimum ') or col_lower.startswith('maximum '):
            return col_clean

        if agg_type == AggregationType.SUM:
            return f"Total {col_clean}"
        elif agg_type == AggregationType.AVERAGE:
            return f"Average {col_clean}"
        elif agg_type == AggregationType.MIN:
            return f"Minimum {col_clean}"
        elif agg_type == AggregationType.MAX:
            return f"Maximum {col_clean}"
        elif agg_type == AggregationType.COUNT:
            return f"Count of {col_clean}"
        return col_clean

    @classmethod
    def get_chart_title(cls, val_col: str, group_col: str, agg_type: str) -> str:
        kpi_title = cls.get_kpi_title(val_col, agg_type)
        return f"{kpi_title} by {group_col}"

    @classmethod
    def format_value(cls, val: float, classification: dict = None, agg_type: str = None) -> str:
        if val is None or np.isnan(val):
            return "0"

        prefix = classification.get('unit_prefix', '') if classification else ''
        suffix = classification.get('unit_suffix', '') if classification else ''

        abs_val = abs(val)
        if abs_val >= 1_000_000:
            formatted_num = f"{val / 1_000_000:.2f}M"
        elif abs_val >= 1_000:
            formatted_num = f"{val / 1_000:.1f}K"
        elif isinstance(val, float) and val % 1 != 0:
            formatted_num = f"{val:,.2f}"
        else:
            formatted_num = f"{int(val):,}"

        return f"{prefix}{formatted_num}{suffix}"
