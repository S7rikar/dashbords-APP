import os
import pandas as pd
import numpy as np
from services.file_parser import FileParser
from services.data_analyzer import DataAnalyzer
from services.kpi_engine import KPIEngine
from services.chart_selector import ChartSelector

class DashboardBuilder:
    """
    Orchestrates parsing, analysis, KPI computation, and AI chart selection
    into a complete JSON response payload for the frontend.
    """

    @staticmethod
    def build_dashboard(filepath: str, sheet_name: str = None) -> dict:
        filename = os.path.basename(filepath)
        sheet_names = FileParser.get_sheet_names(filepath)
        
        selected_sheet = sheet_name if (sheet_name and sheet_name in sheet_names) else sheet_names[0]
        
        # Parse data
        df = FileParser.parse_file(filepath, sheet_name=selected_sheet)
        
        # Analyze structure & column types
        analysis = DataAnalyzer.analyze(df)
        
        # Compute KPIs
        kpis = KPIEngine.compute_kpis(df, analysis)
        
        # AI Select Charts
        charts = ChartSelector.select_charts(df, analysis)
        
        # Prepare filter metadata
        filter_options = DashboardBuilder._extract_filter_options(df, analysis)
        
        # Prepare table records (limit to 1000 for fast browser rendering, or full if small)
        records_df = df.head(1000).copy()
        # Convert timestamps/objects to string
        for col in records_df.columns:
            if pd.api.types.is_datetime64_any_dtype(records_df[col]):
                records_df[col] = records_df[col].dt.strftime('%Y-%m-%d')
            elif records_df[col].dtype == object:
                records_df[col] = records_df[col].astype(str)
        
        # Sanitize NaNs
        records = records_df.replace({np.nan: None}).to_dict(orient='records')
        columns_list = [{'data': col, 'title': col} for col in df.columns]

        return {
            'status': 'success',
            'file_name': filename,
            'selected_sheet': selected_sheet,
            'available_sheets': sheet_names,
            'classifications': analysis.get('classifications', {}),
            'summary': {
                'total_rows': analysis['total_rows'],
                'total_cols': analysis['total_cols'],
                'column_types': {k: v['type'] for k, v in analysis['columns'].items()},
                'correlations': analysis['correlations']
            },
            'kpis': kpis,
            'charts': charts,
            'filters': filter_options,
            'table': {
                'columns': columns_list,
                'records': records
            }
        }

    @staticmethod
    def _extract_filter_options(df: pd.DataFrame, analysis: dict) -> dict:
        filters = {}
        
        # Date range filter if date columns exist
        datetime_cols = analysis.get('datetime_cols', [])
        if datetime_cols:
            date_col = datetime_cols[0]
            valid_dates = pd.to_datetime(df[date_col], errors='coerce').dropna()
            if not valid_dates.empty:
                filters['date_filter'] = {
                    'column': date_col,
                    'min_date': valid_dates.min().strftime('%Y-%m-%d'),
                    'max_date': valid_dates.max().strftime('%Y-%m-%d')
                }

        # Categorical dropdown filters (for columns with <= 30 unique values)
        categorical_cols = analysis.get('categorical_cols', [])
        filters['category_filters'] = []
        for cat in categorical_cols:
            unique_vals = [str(x) for x in df[cat].dropna().unique() if str(x).strip()]
            if 1 < len(unique_vals) <= 30:
                filters['category_filters'].append({
                    'column': cat,
                    'options': sorted(unique_vals)
                })

        return filters
