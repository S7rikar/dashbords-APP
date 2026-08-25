import pandas as pd
import numpy as np
from services.aggregation_engine import AggregationEngine, AggregationType

class ChartSelector:
    """
    AI Visualization Selector Engine.
    Analyzes dataset patterns and suggests optimal ECharts configurations
    using semantic metric aggregations.
    """

    @staticmethod
    def select_charts(df: pd.DataFrame, analysis: dict) -> list[dict]:
        charts = []
        datetime_cols = analysis.get('datetime_cols', [])
        categorical_cols = analysis.get('categorical_cols', [])
        correlations = analysis.get('correlations', {})
        classifications = analysis.get('classifications') or AggregationEngine.classify_dataset(df)

        # Filter numeric columns to exclude IDs
        numeric_cols = [c for c, meta in classifications.items() if meta.get('is_numeric') and not meta.get('is_id')]

        # Filter categorical columns to prefer non-ID columns for grouping
        non_id_cats = [c for c in categorical_cols if not classifications.get(c, {}).get('is_id')]
        group_cats = non_id_cats if non_id_cats else categorical_cols

        # Rule 1: Time Series Trend Chart (Line / Area Chart)
        if datetime_cols and numeric_cols:
            date_col = datetime_cols[0]
            val_col = numeric_cols[0]
            agg_type = classifications[val_col].get('default_aggregation', AggregationType.SUM)
            
            temp_df = df.copy()
            temp_df[date_col] = pd.to_datetime(temp_df[date_col], errors='coerce')
            temp_df = temp_df.dropna(subset=[date_col]).sort_values(date_col)
            temp_df['date_str'] = temp_df[date_col].dt.strftime('%Y-%m-%d')
            
            grouped = AggregationEngine.aggregate_group(temp_df, 'date_str', val_col, agg_type)
            
            if len(grouped) > 1:
                title = f"{AggregationEngine.get_kpi_title(val_col, agg_type)} Trend over Time"
                charts.append({
                    'id': 'chart_time_series',
                    'title': title,
                    'subtitle': f"Time-series analysis by {date_col}",
                    'type': 'line',
                    'recommendation_reason': 'AI detected chronological time-series data pattern.',
                    'val_col': val_col,
                    'group_col': date_col,
                    'agg_type': agg_type,
                    'x_axis': grouped['date_str'].tolist(),
                    'series': [{
                        'name': AggregationEngine.get_kpi_title(val_col, agg_type),
                        'data': [round(float(x), 2) for x in grouped[val_col]],
                        'smooth': True,
                        'areaStyle': True
                    }]
                })

        # Rule 2: Category Comparison (Bar Chart)
        if group_cats and numeric_cols:
            cat_col = group_cats[0]
            val_col = numeric_cols[0] if len(numeric_cols) == 1 else (numeric_cols[1] if len(numeric_cols) > 1 else numeric_cols[0])
            agg_type = classifications[val_col].get('default_aggregation', AggregationType.SUM)

            grouped = AggregationEngine.aggregate_group(df, cat_col, val_col, agg_type)
            grouped = grouped.sort_values(by=val_col, ascending=False).head(12)
            
            title = AggregationEngine.get_chart_title(val_col, cat_col, agg_type)
            charts.append({
                'id': 'chart_cat_bar',
                'title': title,
                'subtitle': f"Category comparison ranking across top {len(grouped)} {cat_col}s",
                'type': 'bar',
                'recommendation_reason': 'AI detected categorical vs numerical metric comparison pattern.',
                'val_col': val_col,
                'group_col': cat_col,
                'agg_type': agg_type,
                'x_axis': grouped[cat_col].astype(str).tolist(),
                'series': [{
                    'name': AggregationEngine.get_kpi_title(val_col, agg_type),
                    'data': [round(float(x), 2) for x in grouped[val_col]]
                }]
            })

        # Rule 3: Proportional Distribution (Pie / Donut Chart)
        best_pie_cat = None
        best_score = float('inf')

        # Candidates are non-ID categorical columns
        candidate_cats = [c for c in group_cats if not classifications.get(c, {}).get('is_id')]
        if not candidate_cats:
            candidate_cats = [c for c in categorical_cols if not classifications.get(c, {}).get('is_id')]

        for cat in candidate_cats:
            u_cnt = df[cat].nunique(dropna=True)
            # Exclude high cardinality or single-value columns
            if 2 <= u_cnt <= 30:
                score = abs(u_cnt - 5)
                if score < best_score:
                    best_score = score
                    best_pie_cat = cat

        if best_pie_cat and numeric_cols:
            val_col = numeric_cols[0]
            agg_type = classifications[val_col].get('default_aggregation', AggregationType.SUM)

            grouped = AggregationEngine.aggregate_group(df, best_pie_cat, val_col, agg_type)
            
            # If categories exceed 10, keep top 9 and group rest into 'Other'
            if len(grouped) > 10:
                grouped_sorted = grouped.sort_values(by=val_col, ascending=False)
                top_part = grouped_sorted.iloc[:9]
                other_part = grouped_sorted.iloc[9:]
                
                if agg_type == AggregationType.AVERAGE:
                    other_val = other_part[val_col].mean()
                else:
                    other_val = other_part[val_col].sum()
                
                pie_data = [{'name': str(row[best_pie_cat]), 'value': round(float(row[val_col]), 2)} for _, row in top_part.iterrows()]
                pie_data.append({'name': 'Other', 'value': round(float(other_val), 2)})
            else:
                pie_data = [{'name': str(row[best_pie_cat]), 'value': round(float(row[val_col]), 2)} for _, row in grouped.iterrows()]
            
            title = f"{AggregationEngine.get_kpi_title(val_col, agg_type)} Distribution by {best_pie_cat}"
            charts.append({
                'id': 'chart_pie_distribution',
                'title': title,
                'subtitle': f"Proportional composition breakdown across {best_pie_cat}s",
                'type': 'pie',
                'recommendation_reason': f"AI detected suitable categorical variable ({df[best_pie_cat].nunique(dropna=True)} unique segments).",
                'val_col': val_col,
                'group_col': best_pie_cat,
                'agg_type': agg_type,
                'series_data': pie_data
            })

        # Rule 4: Multi-Variable Comparison (Grouped Bar Chart)
        if len(numeric_cols) >= 2 and group_cats:
            cat_col = group_cats[0]
            val1 = numeric_cols[0]
            val2 = numeric_cols[1]

            agg1 = classifications[val1].get('default_aggregation', AggregationType.SUM)
            agg2 = classifications[val2].get('default_aggregation', AggregationType.AVERAGE)

            g1 = AggregationEngine.aggregate_group(df, cat_col, val1, agg1)
            g2 = AggregationEngine.aggregate_group(df, cat_col, val2, agg2)

            merged = pd.merge(g1, g2, on=cat_col, how='inner').head(10)

            title1 = AggregationEngine.get_kpi_title(val1, agg1)
            title2 = AggregationEngine.get_kpi_title(val2, agg2)
            chart_title = f"{title1} & {title2} by {cat_col}"

            charts.append({
                'id': 'chart_multi_metric',
                'title': chart_title,
                'subtitle': f"Multi-metric side-by-side performance comparison",
                'type': 'multi_bar',
                'recommendation_reason': 'AI detected multiple numerical metrics suitable for grouped metric comparison.',
                'cat_col': cat_col,
                'val1_col': val1,
                'agg1_type': agg1,
                'val2_col': val2,
                'agg2_type': agg2,
                'x_axis': merged[cat_col].astype(str).tolist(),
                'series': [
                    {'name': title1, 'data': [round(float(x), 2) for x in merged[val1]]},
                    {'name': title2, 'data': [round(float(x), 2) for x in merged[val2]]}
                ]
            })

        # Rule 5: Scatter plot for correlations
        non_id_corrs = {}
        for pair, corr_val in correlations.items():
            v1, v2 = pair.split(' vs ')
            if v1 in numeric_cols and v2 in numeric_cols:
                non_id_corrs[pair] = corr_val

        if non_id_corrs:
            pair = list(non_id_corrs.keys())[0]
            val1, val2 = pair.split(' vs ')
            sub_df = df[[val1, val2]].dropna().head(100)
            scatter_data = [[round(float(r[val1]), 2), round(float(r[val2]), 2)] for _, r in sub_df.iterrows()]
            
            charts.append({
                'id': 'chart_scatter_correlation',
                'title': f"Correlation: {val1} vs {val2}",
                'subtitle': f"Correlation coefficient: {non_id_corrs[pair]}",
                'type': 'scatter',
                'recommendation_reason': 'AI detected significant statistical correlation between variables.',
                'val1_col': val1,
                'val2_col': val2,
                'x_axis_name': val1,
                'y_axis_name': val2,
                'series_data': scatter_data
            })

        # Fallback if no specific charts generated
        if not charts and numeric_cols:
            col = numeric_cols[0]
            agg_type = classifications[col].get('default_aggregation', AggregationType.SUM)
            charts.append({
                'id': 'chart_fallback_hist',
                'title': AggregationEngine.get_kpi_title(col, agg_type),
                'subtitle': 'Value frequency distribution',
                'type': 'bar',
                'recommendation_reason': 'AI fallback distribution plot.',
                'val_col': col,
                'agg_type': agg_type,
                'x_axis': [str(i) for i in range(len(df[col].dropna().head(20)))],
                'series': [{'name': col, 'data': [round(float(x), 2) for x in df[col].dropna().head(20)]}]
            })

        return charts

