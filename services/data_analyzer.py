import pandas as pd
import numpy as np
from datetime import datetime

from services.aggregation_engine import AggregationEngine

class DataAnalyzer:
    """
    Analyzes DataFrame structure, column types, missing values,
    and relationships/patterns for AI chart selection and KPI generation.
    """

    @staticmethod
    def analyze(df: pd.DataFrame) -> dict:
        total_rows, total_cols = df.shape
        columns_meta = {}
        
        datetime_cols = []
        numeric_cols = []
        categorical_cols = []
        text_cols = []

        classifications = AggregationEngine.classify_dataset(df)

        for col in df.columns:
            series = df[col]
            null_count = int(series.isna().sum())
            null_pct = round((null_count / total_rows) * 100, 2) if total_rows > 0 else 0
            unique_count = int(series.nunique())

            # Type Detection
            col_type = DataAnalyzer._detect_column_type(series, unique_count, total_rows)

            if col_type == 'datetime':
                datetime_cols.append(col)
            elif col_type == 'numeric':
                numeric_cols.append(col)
            elif col_type == 'categorical':
                categorical_cols.append(col)
            else:
                text_cols.append(col)

            # Sample values sanitized for JSON
            sample_vals = [x for x in series.dropna().unique()[:5]]
            sample_vals = [DataAnalyzer._sanitize_val(v) for v in sample_vals]

            columns_meta[col] = {
                'name': col,
                'type': col_type,
                'null_count': null_count,
                'null_pct': null_pct,
                'unique_count': unique_count,
                'sample_values': sample_vals,
                'classification': classifications.get(col, {})
            }

        # Calculate numerical correlations if >= 2 numeric columns
        correlations = {}
        if len(numeric_cols) >= 2:
            num_df = df[numeric_cols].dropna()
            if not num_df.empty:
                corr_matrix = num_df.corr().round(3).fillna(0)
                for col1 in numeric_cols:
                    for col2 in numeric_cols:
                        if col1 != col2 and col1 < col2:
                            val = float(corr_matrix.loc[col1, col2])
                            if abs(val) > 0.3: # filter non-trivial correlations
                                correlations[f"{col1} vs {col2}"] = val

        return {
            'total_rows': total_rows,
            'total_cols': total_cols,
            'columns': columns_meta,
            'classifications': classifications,
            'datetime_cols': datetime_cols,
            'numeric_cols': numeric_cols,
            'categorical_cols': categorical_cols,
            'text_cols': text_cols,
            'correlations': correlations
        }

    @staticmethod
    def _detect_column_type(series: pd.Series, unique_count: int, total_rows: int) -> str:
        # Check if already numeric
        if pd.api.types.is_numeric_dtype(series):
            # If binary or low unique counts with string-like meaning, could be categorical
            if unique_count <= 10 and total_rows > 20:
                # Keep numeric if numbers are typical measurements or currency
                return 'numeric'
            return 'numeric'

        # Check for datetime conversion
        if pd.api.types.is_datetime64_any_dtype(series):
            return 'datetime'

        # Try converting string series to datetime
        non_nulls = series.dropna().astype(str)
        if len(non_nulls) > 0:
            sample_subset = non_nulls.head(20)
            parsed_count = 0
            for val in sample_subset:
                if len(val) >= 4 and any(char.isdigit() for char in val):
                    try:
                        pd.to_datetime(val, format='mixed', errors='raise')
                        parsed_count += 1
                    except (ValueError, TypeError):
                        pass
            if parsed_count / len(sample_subset) > 0.7:
                return 'datetime'

        # Check for categorical vs text
        if unique_count <= max(15, int(total_rows * 0.2)):
            return 'categorical'

        return 'text'

    @staticmethod
    def _sanitize_val(val):
        if pd.isna(val):
            return None
        if isinstance(val, (np.integer, np.int64)):
            return int(val)
        if isinstance(val, (np.floating, np.float64)):
            return float(val)
        if isinstance(val, (pd.Timestamp, datetime)):
            return val.strftime('%Y-%m-%d')
        return str(val)
