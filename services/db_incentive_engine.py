import pandas as pd
import numpy as np

class DBIncentiveEngine:
    """
    Incentive Eligibility & KPI Floor Calculation Engine.
    Evaluates row-level eligibility and aggregates dashboard summary KPIs.
    """

    @classmethod
    def evaluate_incentive_and_floor(cls, df: pd.DataFrame) -> pd.DataFrame:
        """
        Evaluates row-level Incentive Eligibility and KPI Floor Failure.
        """
        df_eval = df.copy()

        eligible_list = []
        floor_failed_list = []

        for idx, row in df_eval.iterrows():
            ts = row.get('Total_Score')
            ps = row.get('Productivity_Score')
            qs = row.get('QA_Score')

            if pd.isna(ts) or pd.isna(ps) or pd.isna(qs):
                eligible_list.append(False)
                floor_failed_list.append(True)
                continue

            ts_val = float(ts)
            ps_val = float(ps)
            qs_val = float(qs)

            # Incentive Eligibility (Strict AND)
            is_eligible = (ts_val >= 4.2) and (ps_val >= 3.0) and (qs_val >= 3.0)
            eligible_list.append(is_eligible)

            # KPI Floor Failure (Strict OR)
            is_floor_failed = (ps_val < 3.0) or (qs_val < 3.0)
            floor_failed_list.append(is_floor_failed)

        df_eval['Incentive_Eligible'] = eligible_list
        df_eval['KPI_Floor_Failed'] = floor_failed_list
        return df_eval

    @classmethod
    def compute_summary_kpis(cls, df_eval: pd.DataFrame) -> dict:
        """
        Aggregates dashboard top-line KPIs for filtered population.
        Headcount is defined as distinct employee IDs (OmnisID).
        """
        if df_eval.empty:
            return {
                'headcount': 0,
                'total_records': 0,
                'avg_composite_score': 0.0,
                'pct_incentive_eligible': 0.0,
                'pct_failing_kpi_floor': 0.0
            }

        # Headcount = distinct OmnisID
        headcount = int(df_eval['OmnisID'].nunique()) if 'OmnisID' in df_eval.columns else len(df_eval)
        total_records = len(df_eval)

        # Average Composite Score
        valid_comp = df_eval['Total_Score'].dropna()
        avg_comp = float(valid_comp.mean()) if not valid_comp.empty else 0.0

        # % Meeting Incentive Threshold
        eligible_cnt = int(df_eval['Incentive_Eligible'].sum())
        pct_eligible = round((eligible_cnt / total_records) * 100.0, 1) if total_records > 0 else 0.0

        # % Failing KPI Floor
        failed_cnt = int(df_eval['KPI_Floor_Failed'].sum())
        pct_failed = round((failed_cnt / total_records) * 100.0, 1) if total_records > 0 else 0.0

        return {
            'headcount': headcount,
            'total_records': total_records,
            'avg_composite_score': round(avg_comp, 2),
            'pct_incentive_eligible': pct_eligible,
            'pct_failing_kpi_floor': pct_failed
        }
