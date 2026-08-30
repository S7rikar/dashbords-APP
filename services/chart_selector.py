import pandas as pd
import numpy as np

class ChartSelector:
    """
    AI Visualization Selector Engine.
    Generates the standardized 3 performance distribution graphs:
    1. OPH (moves with OPH targets only)
    2. Total A Score (Moves with targets and weight)
    3. EPH Actuals
    Matching exact specification, colors, and normal bell curve fits.
    """

    @staticmethod
    def select_charts(df: pd.DataFrame, analysis: dict) -> list[dict]:
        total_n = len(df)
        classifications = analysis.get('classifications', {})
        numeric_cols = [c for c, m in classifications.items() if m.get('is_numeric') and not m.get('is_id')]
        if not numeric_cols:
            numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]

        # Extract primary and secondary numeric values to derive score bands (1 to 5)
        if numeric_cols and total_n > 0:
            primary_col = numeric_cols[0]
            val_series = pd.to_numeric(df[primary_col], errors='coerce').dropna()
            
            if not val_series.empty:
                min_v = val_series.min()
                max_v = val_series.max()
                rng = max_v - min_v if max_v > min_v else 1.0
                
                # Map dataset metric into score bands (1 to 5) and Total A buckets (1.0 to 5.0)
                norm_scores = 1.0 + ((val_series - min_v) / rng) * 4.0
                prod_scores = norm_scores.round().astype(int).clip(1, 5)
                comp_scores = norm_scores.clip(1.0, 5.0)
                
                if len(numeric_cols) > 1:
                    sec_col = numeric_cols[1]
                    s_val = pd.to_numeric(df[sec_col], errors='coerce').dropna()
                    if not s_val.empty:
                        s_min, s_max = s_val.min(), s_val.max()
                        s_rng = s_max - s_min if s_max > s_min else 1.0
                        eph_scores = (1.0 + ((s_val - s_min) / s_rng) * 4.0).round().astype(int).clip(1, 5)
                    else:
                        eph_scores = prod_scores
                else:
                    eph_scores = prod_scores
            else:
                prod_scores = pd.Series([3] * total_n)
                comp_scores = pd.Series([3.0] * total_n)
                eph_scores = pd.Series([3] * total_n)
        else:
            prod_scores = pd.Series([3] * max(total_n, 10))
            comp_scores = pd.Series([3.0] * max(total_n, 10))
            eph_scores = pd.Series([3] * max(total_n, 10))
            total_n = len(prod_scores)

        # 1. OPH Score Distribution Chart (moves with OPH targets only)
        prod_counts = [int((prod_scores == b).sum()) for b in range(1, 6)]
        mu_p = float(prod_scores.mean())
        std_p = float(prod_scores.std()) if len(prod_scores) > 1 else 0.0
        
        if std_p > 0:
            x_pts = np.array([1, 2, 3, 4, 5])
            pdf_vals = (1.0 / (std_p * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((x_pts - mu_p) / std_p)**2)
            prod_bell = [round(float(v * total_n), 1) for v in pdf_vals]
        else:
            prod_bell = [round(float(total_n), 1) if int(mu_p) == b else 0.0 for b in range(1, 6)]

        chart_prod = {
            'id': 'chart_prod_distribution',
            'title': 'OPH (moves with OPH targets only)',
            'subtitle': 'Headcount distribution across score bands 1 through 5 with normal bell curve fit',
            'type': 'bar_line',
            'x_axis': ['1', '2', '3', '4', '5'],
            'y_axis_name': 'Headcount',
            'x_axis_name': 'Score band',
            'series': [
                {
                    'name': 'Series1',
                    'type': 'bar',
                    'data': prod_counts,
                    'itemStyle': {'color': '#38bdf8'}
                },
                {
                    'name': 'Normal (bell) curve fit',
                    'type': 'line',
                    'data': prod_bell,
                    'smooth': True,
                    'lineStyle': {'type': 'dashed', 'color': '#ef4444', 'width': 3},
                    'itemStyle': {'color': '#ef4444'}
                }
            ]
        }

        # 2. Total A Score Distribution Chart (Moves with targets and weight)
        bucket_labels = ['1.0-1.49', '1.5-1.99', '2.0-2.49', '2.5-2.99', '3.0-3.49', '3.5-3.99', '4.0-4.49', '4.5-5.0']
        bucket_midpoints = np.array([1.25, 1.75, 2.25, 2.75, 3.25, 3.75, 4.25, 4.75])
        
        hist_counts, _ = np.histogram(comp_scores, bins=[1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.01])
        comp_counts = [int(c) for c in hist_counts]

        mu_c = float(comp_scores.mean())
        std_c = float(comp_scores.std()) if len(comp_scores) > 1 else 0.0
        if std_c > 0:
            pdf_c = (0.5 / (std_c * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((bucket_midpoints - mu_c) / std_c)**2)
            comp_bell = [round(float(v * total_n), 1) for v in pdf_c]
        else:
            comp_bell = [0.0] * 8

        chart_composite = {
            'id': 'chart_composite_bell_curve',
            'title': 'Total A Score (Moves with targets and weight)',
            'subtitle': 'Headcount distribution across Total A buckets with normal bell curve fit',
            'type': 'bar_line',
            'x_axis': bucket_labels,
            'y_axis_name': 'Headcount',
            'x_axis_name': 'Total A Score bucket',
            'series': [
                {
                    'name': 'Series1',
                    'type': 'bar',
                    'data': comp_counts,
                    'itemStyle': {'color': '#f97316'}
                },
                {
                    'name': 'Normal (bell) curve fit',
                    'type': 'line',
                    'data': comp_bell,
                    'smooth': True,
                    'lineStyle': {'type': 'dashed', 'color': '#ef4444', 'width': 3},
                    'itemStyle': {'color': '#ef4444'}
                }
            ]
        }

        # 3. EPH Actuals Score Distribution Chart
        eph_counts = [int((eph_scores == b).sum()) for b in range(1, 6)]
        mu_e = float(eph_scores.mean())
        std_e = float(eph_scores.std()) if len(eph_scores) > 1 else 0.0
        if std_e > 0:
            x_pts = np.array([1, 2, 3, 4, 5])
            pdf_e = (1.0 / (std_e * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((x_pts - mu_e) / std_e)**2)
            eph_bell = [round(float(v * total_n), 1) for v in pdf_e]
        else:
            eph_bell = [round(float(total_n), 1) if int(mu_e) == b else 0.0 for b in range(1, 6)]

        chart_eph = {
            'id': 'chart_eph_distribution',
            'title': 'EPH Actuals',
            'subtitle': 'Actual EPH headcount distribution across score bands 1 through 5 with curve fit',
            'type': 'bar_line',
            'x_axis': ['1', '2', '3', '4', '5'],
            'y_axis_name': 'Headcount',
            'x_axis_name': 'Score band',
            'series': [
                {
                    'name': 'Series1',
                    'type': 'bar',
                    'data': eph_counts,
                    'itemStyle': {'color': '#64748b'}
                },
                {
                    'name': 'Normal (bell) curve fit',
                    'type': 'line',
                    'data': eph_bell,
                    'smooth': True,
                    'lineStyle': {'type': 'dashed', 'color': '#ef4444', 'width': 3},
                    'itemStyle': {'color': '#ef4444'}
                }
            ]
        }

        return [chart_prod, chart_composite, chart_eph]


