import os
import pandas as pd
import numpy as np

from services.file_parser import FileParser
from services.db_data_joiner import DBDataJoiner
from services.db_target_engine import DBTargetEngine
from services.db_scoring_engine import DBScoringEngine
from services.db_composite_engine import DBCompositeEngine
from services.db_incentive_engine import DBIncentiveEngine
from services.db_guardrail_engine import DBGuardrailEngine


class DBDashboardBuilder:
    """
    Orchestrates specialized DB calculations, filtering pipeline,
    targets, scoring, weights, composite bell curve, guardrails,
    and formats JSON payload for the frontend.
    Handles both DB_FULL and DB_REF_ONLY schema modes.
    """

    @classmethod
    def build_db_dashboard(cls, filepath: str, schema_type: str = 'DB_FULL', selected_lobs: list = None, selected_sites: list = None, selected_tenures: list = None, prod_target_overrides: dict = None, qa_target_overrides: dict = None, prod_weight: float = 65.0, qa_weight: float = 35.0) -> dict:
        filename = os.path.basename(filepath)

        if schema_type == 'DB_REF_ONLY':
            return cls._build_db_ref_dashboard(
                filepath=filepath,
                filename=filename,
                selected_lobs=selected_lobs,
                selected_sites=selected_sites,
                selected_tenures=selected_tenures,
                qa_target_overrides=qa_target_overrides
            )

        # 1. Prepare raw joined employee-month dataset (DB_FULL mode)
        prepared = DBDataJoiner.prepare_employee_month_dataset(filepath)
        df_raw = prepared['data']
        warnings = prepared['warnings']

        # 2. Extract filter options from raw dataset
        all_lobs = sorted([str(x) for x in df_raw['LOB'].dropna().unique() if str(x).strip()])
        all_sites = sorted([str(x) for x in df_raw['Site'].dropna().unique() if str(x).strip()])
        
        tenure_order = ['0 to 30 Days', '31 to 60 Days', '61 Days and above']
        raw_tenures = df_raw['Tenure'].dropna().unique()
        all_tenures = [t for t in tenure_order if t in raw_tenures] + sorted([t for t in raw_tenures if t not in tenure_order])

        active_lobs = selected_lobs if selected_lobs is not None and len(selected_lobs) > 0 else all_lobs
        active_sites = selected_sites if selected_sites is not None and len(selected_sites) > 0 else all_sites
        active_tenures = selected_tenures if selected_tenures is not None and len(selected_tenures) > 0 else all_tenures

        # 3. Apply Global Filters
        df_filtered = df_raw[
            (df_raw['LOB'].isin(active_lobs)) &
            (df_raw['Site'].isin(active_sites)) &
            (df_raw['Tenure'].isin(active_tenures))
        ].copy()

        # 4. Target Engine Calibration & Resolution
        calibration_data = DBTargetEngine.calibrate_all_targets(df_raw)
        active_prod_targets = DBTargetEngine.resolve_active_targets(
            calibration_data, active_lobs, active_tenures, target_overrides=prod_target_overrides
        )

        qa_targets = DBTargetEngine.DEFAULT_QA_TARGETS.copy()
        if qa_target_overrides:
            for k in ['band_2_min', 'band_3_min', 'band_4_min', 'band_5_min']:
                if k in qa_target_overrides:
                    qa_targets[k] = float(qa_target_overrides[k])

        # 5. Row-Level Scoring (Productivity & QA)
        df_scored = DBScoringEngine.score_dataset(
            df_filtered, calibration_data, qa_targets, prod_overrides=prod_target_overrides
        )

        # 6. Composite Total Score
        df_composite = DBCompositeEngine.calculate_composite_scores(
            df_scored, prod_weight=prod_weight, qa_weight=qa_weight
        )

        # 7. Incentive & KPI Floor Evaluation
        df_eval = DBIncentiveEngine.evaluate_incentive_and_floor(df_composite)

        # 8. Summary KPIs
        summary_kpis = DBIncentiveEngine.compute_summary_kpis(df_eval)

        # 9. Guardrail Check
        guardrail_result = DBGuardrailEngine.evaluate_guardrail(df_eval)

        # 10. Generate 3 Specialized Charts
        charts = cls._generate_db_charts(df_eval, prod_weight=prod_weight, qa_weight=qa_weight)

        # 11. Format KPI Cards for Frontend
        kpi_cards = [
            {
                'id': 'kpi_headcount',
                'title': 'Headcount Included',
                'value': f"{summary_kpis['headcount']:,}",
                'subtitle': f"Distinct Employees ({summary_kpis['total_records']} record-months)",
                'icon': 'fa-users',
                'color': 'primary'
            },
            {
                'id': 'kpi_avg_composite',
                'title': 'Avg Composite Score',
                'value': f"{summary_kpis['avg_composite_score']:.2f}",
                'subtitle': f"Weighted ({int(prod_weight)}% Prod / {int(qa_weight)}% QA)",
                'icon': 'fa-star',
                'color': 'info'
            },
            {
                'id': 'kpi_incentive_eligible',
                'title': '% Incentive Eligible',
                'value': f"{summary_kpis['pct_incentive_eligible']:.1f}%",
                'subtitle': 'Score >= 4.2 & Prod >= 3 & QA >= 3',
                'icon': 'fa-award',
                'color': 'success'
            },
            {
                'id': 'kpi_floor_failed',
                'title': '% Failing KPI Floor',
                'value': f"{summary_kpis['pct_failing_kpi_floor']:.1f}%",
                'subtitle': 'Prod Score < 3 OR QA Score < 3',
                'icon': 'fa-triangle-exclamation',
                'color': 'warning'
            },
            {
                'id': 'kpi_guardrail_status',
                'title': 'Guardrail Status',
                'value': guardrail_result['status'],
                'subtitle': 'Bands 1+2 < 10%, Band 3 majority, 4+5 <= 15%',
                'icon': 'fa-shield-halved',
                'color': 'success' if guardrail_result['is_healthy'] else 'danger'
            },
            {
                'id': 'kpi_target_confidence',
                'title': 'Target Confidence',
                'value': active_prod_targets['confidence']['tier'],
                'subtitle': active_prod_targets['confidence']['label'],
                'icon': 'fa-chart-line',
                'color': active_prod_targets['confidence']['color']
            }
        ]

        # Format table records for DataTables
        records_df = df_eval.head(1000).copy()
        for col in records_df.columns:
            if pd.api.types.is_float_dtype(records_df[col]):
                records_df[col] = records_df[col].round(2)
            records_df[col] = records_df[col].astype(str).replace({'nan': None, 'None': None})

        records = records_df.to_dict(orient='records')
        table_columns = [{'data': col, 'title': col} for col in df_eval.columns]

        sheet_names = FileParser.get_sheet_names(filepath)
        
        return {
            'status': 'success',
            'is_db_dashboard': True,
            'is_ref_only': False,
            'schema_type': 'DB_FULL',
            'file_name': filename,
            'selected_sheet': sheet_names[0] if sheet_names else 'OPH Prod',
            'available_sheets': sheet_names,
            'classifications': {},
            'summary': {
                'total_rows': summary_kpis['total_records'],
                'total_cols': len(df_eval.columns)
            },
            'warnings': warnings,
            'filters': {
                'lobs': {'all': all_lobs, 'selected': active_lobs},
                'sites': {'all': all_sites, 'selected': active_sites},
                'tenures': {'all': all_tenures, 'selected': active_tenures}
            },
            'targets': {
                'productivity': active_prod_targets,
                'qa': qa_targets
            },
            'weights': {
                'productivity_pct': float(prod_weight),
                'qa_pct': float(qa_weight)
            },
            'kpis': kpi_cards,
            'summary_kpis': summary_kpis,
            'guardrail': guardrail_result,
            'charts': charts,
            'table': {
                'columns': table_columns,
                'records': records
            }
        }

    @classmethod
    def _build_db_ref_dashboard(cls, filepath: str, filename: str, selected_lobs: list = None, selected_sites: list = None, selected_tenures: list = None, qa_target_overrides: dict = None) -> dict:
        """
        Builds the DB Reference Adapter payload for files like RP_emp_Sample.xlsx.
        Preserves raw uploaded QA % Ave values without modification.
        Scores derived QA_Score (1-5) against simulation QA target controls.
        """
        sheet_names = FileParser.get_sheet_names(filepath)
        df_raw = FileParser.parse_file(filepath, sheet_name=sheet_names[0] if sheet_names else None)

        # Standardize column mappings for filtering while preserving raw values
        col_map = {}
        for c in df_raw.columns:
            clow = str(c).strip().lower()
            if clow in ['scorecard group', 'lob', 'match']: col_map[c] = 'LOB'
            elif clow in ['location', 'site']: col_map[c] = 'Site'
            elif clow in ['tenure']: col_map[c] = 'Tenure'
            elif clow in ['omnis id', 'omnisid']: col_map[c] = 'OmnisID'
            elif clow in ['qa % ave', 'qa %', 'qa_pct']: col_map[c] = 'QA % Ave'

        df_proc = df_raw.rename(columns=col_map).copy()

        # Extract filter dimensions
        all_lobs = sorted([str(x) for x in df_proc['LOB'].dropna().unique() if str(x).strip()]) if 'LOB' in df_proc.columns else []
        all_sites = sorted([str(x) for x in df_proc['Site'].dropna().unique() if str(x).strip()]) if 'Site' in df_proc.columns else []
        
        tenure_order = ['0 to 30 Days', '31 to 60 Days', '61 Days and above']
        raw_tenures = df_proc['Tenure'].dropna().unique() if 'Tenure' in df_proc.columns else []
        all_tenures = [t for t in tenure_order if t in raw_tenures] + sorted([t for t in raw_tenures if t not in tenure_order])

        active_lobs = selected_lobs if selected_lobs is not None and len(selected_lobs) > 0 else all_lobs
        active_sites = selected_sites if selected_sites is not None and len(selected_sites) > 0 else all_sites
        active_tenures = selected_tenures if selected_tenures is not None and len(selected_tenures) > 0 else all_tenures

        # Apply Global Filters
        filter_mask = pd.Series(True, index=df_proc.index)
        if 'LOB' in df_proc.columns and active_lobs: filter_mask &= df_proc['LOB'].isin(active_lobs)
        if 'Site' in df_proc.columns and active_sites: filter_mask &= df_proc['Site'].isin(active_sites)
        if 'Tenure' in df_proc.columns and active_tenures: filter_mask &= df_proc['Tenure'].isin(active_tenures)

        df_filtered = df_proc[filter_mask].copy()

        # QA Target Controls
        qa_targets = DBTargetEngine.DEFAULT_QA_TARGETS.copy()
        if qa_target_overrides:
            for k in ['band_2_min', 'band_3_min', 'band_4_min', 'band_5_min']:
                if k in qa_target_overrides:
                    qa_targets[k] = float(qa_target_overrides[k])

        q2 = float(qa_targets['band_2_min']) / 100.0 if float(qa_targets['band_2_min']) > 1.0 else float(qa_targets['band_2_min'])
        q3 = float(qa_targets['band_3_min']) / 100.0 if float(qa_targets['band_3_min']) > 1.0 else float(qa_targets['band_3_min'])
        q4 = float(qa_targets['band_4_min']) / 100.0 if float(qa_targets['band_4_min']) > 1.0 else float(qa_targets['band_4_min'])
        q5 = float(qa_targets['band_5_min']) / 100.0 if float(qa_targets['band_5_min']) > 1.0 else float(qa_targets['band_5_min'])

        # Calculate DERIVED QA_Score (does NOT modify raw QA % Ave)
        qa_scores = []
        for _, row in df_filtered.iterrows():
            val = row.get('QA % Ave')
            score = DBScoringEngine._assign_score_band(val, q2, q3, q4, q5)
            qa_scores.append(score)

        df_filtered['QA_Score'] = qa_scores

        # Calculate Headcount & Summary Metrics
        headcount = df_filtered['OmnisID'].nunique() if 'OmnisID' in df_filtered.columns else len(df_filtered)
        total_records = len(df_filtered)
        avg_qa_pct = float(df_filtered['QA % Ave'].mean() * 100.0) if 'QA % Ave' in df_filtered.columns and not df_filtered['QA % Ave'].dropna().empty else 0.0
        avg_qa_score = float(df_filtered['QA_Score'].mean()) if not df_filtered['QA_Score'].dropna().empty else 0.0

        # Generate the 3 standard image graphs for DB_REF_ONLY mode
        qa_counts = [int((df_filtered['QA_Score'] == b).sum()) for b in range(1, 6)]
        total_n = len(df_filtered)
        
        qa_scores = df_filtered['QA_Score'].dropna()
        mu_q = float(qa_scores.mean()) if not qa_scores.empty else 3.0
        std_q = float(qa_scores.std()) if len(qa_scores) > 1 else 0.0
        
        if std_q > 0:
            x_pts = np.array([1, 2, 3, 4, 5])
            pdf_vals = (1.0 / (std_q * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((x_pts - mu_q) / std_q)**2)
            qa_bell = [round(float(v * total_n), 1) for v in pdf_vals]
        else:
            qa_bell = [round(float(total_n), 1) if int(mu_q) == b else 0.0 for b in range(1, 6)]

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
                    'data': qa_counts,
                    'itemStyle': {'color': '#38bdf8'}
                },
                {
                    'name': 'Normal (bell) curve fit',
                    'type': 'line',
                    'data': qa_bell,
                    'smooth': True,
                    'lineStyle': {'type': 'dashed', 'color': '#ef4444', 'width': 3},
                    'itemStyle': {'color': '#ef4444'}
                }
            ]
        }

        bucket_labels = ['1.0-1.49', '1.5-1.99', '2.0-2.49', '2.5-2.99', '3.0-3.49', '3.5-3.99', '4.0-4.49', '4.5-5.0']
        bucket_midpoints = np.array([1.25, 1.75, 2.25, 2.75, 3.25, 3.75, 4.25, 4.75])
        hist_counts, _ = np.histogram(qa_scores, bins=[1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.01])
        comp_counts = [int(c) for c in hist_counts]
        if std_q > 0:
            pdf_c = (0.5 / (std_q * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((bucket_midpoints - mu_q) / std_q)**2)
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
                    'data': qa_counts,
                    'itemStyle': {'color': '#64748b'}
                },
                {
                    'name': 'Normal (bell) curve fit',
                    'type': 'line',
                    'data': qa_bell,
                    'smooth': True,
                    'lineStyle': {'type': 'dashed', 'color': '#ef4444', 'width': 3},
                    'itemStyle': {'color': '#ef4444'}
                }
            ]
        }

        charts = [chart_prod, chart_composite, chart_eph]

        # Format KPI Cards
        kpi_cards = [
            {
                'id': 'kpi_headcount',
                'title': 'Headcount Included',
                'value': f"{headcount:,}",
                'subtitle': f"Distinct Employees ({total_records} record-months)",
                'icon': 'fa-users',
                'color': 'primary'
            },
            {
                'id': 'kpi_avg_qa_pct',
                'title': 'Average QA %',
                'value': f"{avg_qa_pct:.1f}%",
                'subtitle': 'Raw uploaded QA average across filtered records',
                'icon': 'fa-check-double',
                'color': 'success'
            },
            {
                'id': 'kpi_avg_qa_score',
                'title': 'Avg QA Score Band',
                'value': f"{avg_qa_score:.2f} / 5.0",
                'subtitle': 'Derived score based on current QA targets',
                'icon': 'fa-star',
                'color': 'info'
            }
        ]

        # Format table records (preserve raw columns + include derived QA_Score)
        records_df = df_filtered.head(1000).copy()
        for col in records_df.columns:
            if pd.api.types.is_float_dtype(records_df[col]):
                records_df[col] = records_df[col].round(4 if 'QA' in col else 2)
            records_df[col] = records_df[col].astype(str).replace({'nan': None, 'None': None})

        records = records_df.to_dict(orient='records')
        table_columns = [{'data': col, 'title': col} for col in df_filtered.columns]

        # Dummy productivity targets for UI input rendering (disabled in frontend)
        dummy_prod_targets = {
            'band_2_min': 0, 'band_3_min': 0, 'band_4_min': 0, 'band_5_min': 0,
            'confidence': {'tier': 'N/A', 'label': 'No OPH Data', 'color': 'secondary'}
        }

        return {
            'status': 'success',
            'is_db_dashboard': True,
            'is_ref_only': True,
            'schema_type': 'DB_REF_ONLY',
            'file_name': filename,
            'selected_sheet': sheet_names[0] if sheet_names else 'sample data RP',
            'available_sheets': sheet_names,
            'classifications': {},
            'summary': {
                'total_rows': total_records,
                'total_cols': len(df_filtered.columns)
            },
            'notice_banner': {
                'title': 'Employee Reference Dataset Loaded (DB_REF_ONLY Mode)',
                'message': 'This dataset contains monthly reference records (OMNIS ID, Scorecard Group, Location, TENURE, QA % Ave) without daily OPH Prod data. Active Features: QA Score Distribution, Headcount, QA Target Simulation Controls, and LOB / Site / Tenure Filters. OPH Productivity rates, Total Composite scores, Incentive eligibility, and Bell curves are disabled because daily order data is missing.'
            },
            'disabled_controls': {
                'productivity_targets': True,
                'weight_slider': True
            },
            'warnings': ['Employee Reference dataset detected without daily OPH Prod table.'],
            'filters': {
                'lobs': {'all': all_lobs, 'selected': active_lobs},
                'sites': {'all': all_sites, 'selected': active_sites},
                'tenures': {'all': all_tenures, 'selected': active_tenures}
            },
            'targets': {
                'productivity': dummy_prod_targets,
                'qa': qa_targets
            },
            'weights': {
                'productivity_pct': 0.0,
                'qa_pct': 100.0
            },
            'kpis': kpi_cards,
            'summary_kpis': {
                'headcount': headcount,
                'total_records': total_records,
                'avg_qa_pct': avg_qa_pct,
                'avg_qa_score': avg_qa_score
            },
            'charts': charts,
            'table': {
                'columns': table_columns,
                'records': records
            }
        }

    @classmethod
    def _generate_db_charts(cls, df_eval: pd.DataFrame, prod_weight: float, qa_weight: float) -> list:
        total_n = len(df_eval)
        
        # 1. OPH Score Distribution Chart (moves with OPH targets only)
        prod_scores = df_eval['Productivity_Score'].dropna()
        prod_counts = [int((df_eval['Productivity_Score'] == b).sum()) for b in range(1, 6)]
        
        prod_bell = [0.0] * 5
        if not prod_scores.empty and total_n > 0:
            mu_p = float(prod_scores.mean())
            std_p = float(prod_scores.std())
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
        
        valid_comp_scores = df_eval['Total_Score'].dropna()
        comp_counts = [0] * 8
        comp_bell = [0.0] * 8

        if not valid_comp_scores.empty and total_n > 0:
            hist_counts, _ = np.histogram(valid_comp_scores, bins=[1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.01])
            comp_counts = [int(c) for c in hist_counts]

            mu_c = float(valid_comp_scores.mean())
            std_c = float(valid_comp_scores.std())
            if std_c > 0:
                pdf_c = (0.5 / (std_c * np.sqrt(2 * np.pi))) * np.exp(-0.5 * ((bucket_midpoints - mu_c) / std_c)**2)
                comp_bell = [round(float(v * total_n), 1) for v in pdf_c]

        chart_composite = {
            'id': 'chart_composite_bell_curve',
            'title': 'Total A Score (Moves with targets and weight)',
            'subtitle': f"Headcount distribution across Total A buckets driven by {int(prod_weight)}% Prod / {int(qa_weight)}% QA weight ratio",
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
        eph_scores = df_eval['EPH_Score'].dropna() if 'EPH_Score' in df_eval.columns else pd.Series([])
        eph_counts = [int((df_eval['EPH_Score'] == b).sum()) for b in range(1, 6)] if 'EPH_Score' in df_eval.columns else [0]*5

        eph_bell = [0.0] * 5
        if not eph_scores.empty and total_n > 0:
            mu_e = float(eph_scores.mean())
            std_e = float(eph_scores.std())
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
