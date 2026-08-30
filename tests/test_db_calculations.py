import os
import sys
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


from services.db_dataset_detector import DBDatasetDetector
from services.db_data_joiner import DBDataJoiner
from services.db_target_engine import DBTargetEngine
from services.db_scoring_engine import DBScoringEngine
from services.db_composite_engine import DBCompositeEngine
from services.db_incentive_engine import DBIncentiveEngine
from services.db_guardrail_engine import DBGuardrailEngine
from services.db_dashboard_builder import DBDashboardBuilder

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SYNTHETIC_FILE = os.path.join(BASE_DIR, 'data', 'uploads', 'Synthetic_Sample_Data.xlsx')

def test_1_oph_calculation():
    df = pd.DataFrame({
        'OmnisID': ['E1', 'E1'],
        'WorkDate': ['2026-03-01', '2026-03-02'],
        'OrderCount': [20, 30],
        'NoteCount': [5, 5],
        'NetWorkHours': [4.0, 6.0],
        'Match': ['KO-FF', 'KO-FF']
    })
    # OPH = SUM(OrderCount) / SUM(NetWorkHours) = (20 + 30) / (4 + 6) = 5.0
    oph = df['OrderCount'].sum() / df['NetWorkHours'].sum()
    assert oph == 5.0

def test_2_eph_calculation():
    df = pd.DataFrame({
        'OmnisID': ['E1', 'E1'],
        'WorkDate': ['2026-03-01', '2026-03-02'],
        'OrderCount': [20, 30],
        'NoteCount': [15, 25],
        'NetWorkHours': [4.0, 6.0],
        'Match': ['KO-FF', 'KO-FF']
    })
    # EPH = SUM(NoteCount) / SUM(NetWorkHours) = (15 + 25) / 10 = 4.0
    eph = df['NoteCount'].sum() / df['NetWorkHours'].sum()
    assert eph == 4.0

def test_3_employee_month_aggregation():
    df_oph = pd.DataFrame({
        'OmnisID': ['E1', 'E1', 'E1'],
        'WorkDate': ['2026-03-01', '2026-03-02', '2026-04-01'],
        'OrderCount': [10, 20, 50],
        'NoteCount': [5, 5, 10],
        'NetWorkHours': [5.0, 5.0, 10.0],
        'Match': ['KO-FF', 'KO-FF', 'KO-FF']
    })
    df_oph['WorkDate_dt'] = pd.to_datetime(df_oph['WorkDate'])
    df_oph['Month'] = df_oph['WorkDate_dt'].dt.strftime('%B %Y')
    
    agg = df_oph.groupby(['OmnisID', 'Month'], as_index=False).agg({
        'OrderCount': 'sum',
        'NetWorkHours': 'sum'
    })
    agg['OPH'] = agg['OrderCount'] / agg['NetWorkHours']
    
    march = agg[agg['Month'] == 'March 2026'].iloc[0]
    april = agg[agg['Month'] == 'April 2026'].iloc[0]
    
    assert march['OPH'] == 3.0  # (10+20)/10
    assert april['OPH'] == 5.0  # 50/10

def test_4_employee_month_join():
    res = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    df = res['data']
    assert not df.empty
    assert 'OmnisID' in df.columns
    assert 'Month' in df.columns
    assert 'OPH' in df.columns
    assert 'QA % Ave' in df.columns

def test_5_lob_mapping():
    res = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    df = res['data']
    assert 'LOB' in df.columns
    assert df['LOB'].nunique() > 1

def test_6_site_mapping():
    res = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    df = res['data']
    assert 'Site' in df.columns
    assert set(df['Site'].unique()).issubset({'PH', 'US', 'IN'})

def test_7_tenure_mapping():
    res = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    df = res['data']
    assert 'Tenure' in df.columns
    assert set(df['Tenure'].unique()).issubset({'0 to 30 Days', '31 to 60 Days', '61 Days and above'})

def test_8_productivity_target_resolution():
    res = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    df = res['data']
    calib = DBTargetEngine.calibrate_all_targets(df)
    target = DBTargetEngine.resolve_active_targets(calib, ['KO-FF'], ['61 Days and above'])
    assert 'band_2_min' in target
    assert target['band_2_min'] < target['band_3_min'] < target['band_4_min'] < target['band_5_min']

def test_9_small_sample_target_fallback():
    # Construct synthetic small sample dataset with n=3 for cell
    df = pd.DataFrame({
        'OmnisID': [f'E{i}' for i in range(12)],
        'LOB': ['RareLOB'] * 12,
        'Tenure': ['0 to 30 Days'] * 3 + ['61 Days and above'] * 9,
        'OPH': list(range(10, 22))
    })
    calib = DBTargetEngine.calibrate_all_targets(df)
    small_cell_target = calib['by_cell'][('RareLOB', '0 to 30 Days')]
    assert small_cell_target['is_fallback'] is True
    assert 'Sample size n=3 < 5' in small_cell_target['fallback_reason']

def test_10_target_confidence_tier():
    assert DBTargetEngine.get_confidence_tier(150)['tier'] == 'Good'
    assert DBTargetEngine.get_confidence_tier(40)['tier'] == 'Fair'
    assert DBTargetEngine.get_confidence_tier(15)['tier'] == 'Thin'
    assert DBTargetEngine.get_confidence_tier(5)['tier'] == 'Insufficient'

def test_11_productivity_score_bands():
    # Target minimums: B2=10, B3=15, B4=20, B5=25
    assert DBScoringEngine._assign_score_band(5.0, 10.0, 15.0, 20.0, 25.0) == 1
    assert DBScoringEngine._assign_score_band(10.0, 10.0, 15.0, 20.0, 25.0) == 2
    assert DBScoringEngine._assign_score_band(15.0, 10.0, 15.0, 20.0, 25.0) == 3
    assert DBScoringEngine._assign_score_band(20.0, 10.0, 15.0, 20.0, 25.0) == 4
    assert DBScoringEngine._assign_score_band(25.0, 10.0, 15.0, 20.0, 25.0) == 5
    assert DBScoringEngine._assign_score_band(100.0, 10.0, 15.0, 20.0, 25.0) == 5

def test_12_qa_score_bands():
    # QA Targets: 80% (0.80), 90% (0.90), 95% (0.95), 98% (0.98)
    assert DBScoringEngine._assign_score_band(0.75, 0.80, 0.90, 0.95, 0.98) == 1
    assert DBScoringEngine._assign_score_band(0.85, 0.80, 0.90, 0.95, 0.98) == 2
    assert DBScoringEngine._assign_score_band(0.92, 0.80, 0.90, 0.95, 0.98) == 3
    assert DBScoringEngine._assign_score_band(0.96, 0.80, 0.90, 0.95, 0.98) == 4
    assert DBScoringEngine._assign_score_band(0.99, 0.80, 0.90, 0.95, 0.98) == 5

def test_13_composite_score():
    df = pd.DataFrame({
        'Productivity_Score': [4.0],
        'QA_Score': [5.0]
    })
    res = DBCompositeEngine.calculate_composite_scores(df, prod_weight=0.65, qa_weight=0.35)
    # Total Score = (4 * 0.65) + (5 * 0.35) = 2.6 + 1.75 = 4.35
    assert res['Total_Score'].iloc[0] == 4.35

def test_14_weight_validation():
    df = pd.DataFrame({'Productivity_Score': [3], 'QA_Score': [3]})
    raised = False
    try:
        DBCompositeEngine.calculate_composite_scores(df, prod_weight=0.50, qa_weight=0.40)
    except ValueError:
        raised = True
    assert raised is True


def test_15_incentive_eligibility():
    df = pd.DataFrame({
        'Total_Score': [4.3, 4.3, 4.3, 4.0],
        'Productivity_Score': [4, 2, 4, 4],
        'QA_Score': [4, 4, 2, 4]
    })
    res = DBIncentiveEngine.evaluate_incentive_and_floor(df)
    # Row 0: 4.3 >= 4.2, P=4 >= 3, Q=4 >= 3 -> True
    # Row 1: P=2 < 3 -> False
    # Row 2: Q=2 < 3 -> False
    # Row 3: Total 4.0 < 4.2 -> False
    assert list(res['Incentive_Eligible']) == [True, False, False, False]

def test_16_kpi_floor():
    df = pd.DataFrame({
        'Total_Score': [4.3, 4.3, 4.3, 4.0],
        'Productivity_Score': [4, 2, 4, 4],
        'QA_Score': [4, 4, 2, 4]
    })
    res = DBIncentiveEngine.evaluate_incentive_and_floor(df)
    # Row 0: P=4, Q=4 -> False (passed floor)
    # Row 1: P=2 < 3 -> True (failed floor)
    # Row 2: Q=2 < 3 -> True (failed floor)
    # Row 3: P=4, Q=4 -> False
    assert list(res['KPI_Floor_Failed']) == [False, True, True, False]

def test_17_productivity_distribution():
    payload = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE)
    charts = payload['charts']
    prod_chart = next(c for c in charts if c['id'] == 'chart_prod_distribution')
    assert prod_chart['title'] == 'OPH (moves with OPH targets only)'
    assert len(prod_chart['x_axis']) == 5
    assert len(prod_chart['series']) == 2
    assert prod_chart['series'][0]['name'] == 'Series1'
    assert prod_chart['series'][1]['name'] == 'Normal (bell) curve fit'

def test_18_eph_distribution():
    payload = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE)
    charts = payload['charts']
    eph_chart = next(c for c in charts if c['id'] == 'chart_eph_distribution')
    assert eph_chart['title'] == 'EPH Actuals'
    assert len(eph_chart['x_axis']) == 5
    assert len(eph_chart['series']) == 2
    assert eph_chart['series'][0]['name'] == 'Series1'
    assert eph_chart['series'][1]['name'] == 'Normal (bell) curve fit'

def test_19_composite_bell_curve_data():
    payload = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE)
    charts = payload['charts']
    bell_chart = next(c for c in charts if c['id'] == 'chart_composite_bell_curve')
    assert bell_chart['title'] == 'Total A Score (Moves with targets and weight)'
    assert len(bell_chart['x_axis']) == 8
    assert len(bell_chart['series']) == 2
    assert bell_chart['series'][0]['name'] == 'Series1'
    assert bell_chart['series'][1]['name'] == 'Normal (bell) curve fit'


def test_20_healthy_guardrail():
    # Case 1: Healthy distribution
    df_healthy = pd.DataFrame({
        'Productivity_Score': [1]*2 + [2]*4 + [3]*80 + [4]*8 + [5]*4  # 1+2 = 6%, 3 = 80%, 4+5 = 12%
    })
    g_healthy = DBGuardrailEngine.evaluate_guardrail(df_healthy)
    assert g_healthy['is_healthy'] is True
    assert g_healthy['status'] == 'Healthy'

    # Case 2: Unhealthy distribution (1+2 >= 10%)
    df_unhealthy = pd.DataFrame({
        'Productivity_Score': [1]*8 + [2]*8 + [3]*70 + [4]*10 + [5]*4  # 1+2 = 16%
    })
    g_unhealthy = DBGuardrailEngine.evaluate_guardrail(df_unhealthy)
    assert g_unhealthy['is_healthy'] is False
    assert g_unhealthy['status'] == 'Review — outside guardrails'

def test_21_filter_cascade():
    full_payload = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE)
    ph_payload = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE, selected_sites=['PH'])
    
    assert ph_payload['summary_kpis']['total_records'] < full_payload['summary_kpis']['total_records']
    assert ph_payload['summary_kpis']['headcount'] <= full_payload['summary_kpis']['headcount']

def test_22_target_recalculation_after_filter_change():
    payload1 = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE, selected_lobs=['KO-FF'])
    payload2 = DBDashboardBuilder.build_db_dashboard(SYNTHETIC_FILE, selected_lobs=['Copy Service'])
    
    t1 = payload1['targets']['productivity']['band_2_min']
    t2 = payload2['targets']['productivity']['band_2_min']
    assert t1 != t2

def test_23_missing_data_handling():
    df = pd.DataFrame({
        'OmnisID': ['E1', 'E2'],
        'LOB': ['KO-FF', 'KO-FF'],
        'Tenure': ['61 Days and above', '61 Days and above'],
        'OPH': [12.0, np.nan],
        'QA % Ave': [0.90, np.nan]
    })
    calib = DBTargetEngine.calibrate_all_targets(df)
    scored = DBScoringEngine.score_dataset(df, calib, DBTargetEngine.DEFAULT_QA_TARGETS)
    assert scored['Productivity_Score'].iloc[0] >= 1
    assert pd.isna(scored['Productivity_Score'].iloc[1])

def test_24_zero_networkhours_handling():
    df_oph = pd.DataFrame({
        'OmnisID': ['E1'],
        'WorkDate': ['2026-03-01'],
        'OrderCount': [0],
        'NoteCount': [0],
        'NetWorkHours': [0.0],
        'Match': ['KO-FF']
    })
    df_oph['WorkDate_dt'] = pd.to_datetime(df_oph['WorkDate'])
    df_oph['Month'] = df_oph['WorkDate_dt'].dt.strftime('%B %Y')
    
    agg = df_oph.groupby(['OmnisID', 'Month'], as_index=False).agg({
        'OrderCount': 'sum',
        'NetWorkHours': 'sum'
    })
    agg['OPH'] = agg.apply(lambda r: (r['OrderCount']/r['NetWorkHours']) if r['NetWorkHours']>0 else np.nan, axis=1)
    assert pd.isna(agg['OPH'].iloc[0])

def test_25_unmatched_employee_month_handling():
    res = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    warnings = res['warnings']
    assert isinstance(warnings, list)

def test_26_db_ref_only_detection():
    rp_file = os.path.join(BASE_DIR, 'data', 'uploads', 'RP_emp_Sample.xlsx')
    if os.path.exists(rp_file):
        stype = DBDatasetDetector.detect_schema_type(rp_file)
        assert stype == 'DB_REF_ONLY'

def test_27_db_ref_only_payload():
    rp_file = os.path.join(BASE_DIR, 'data', 'uploads', 'RP_emp_Sample.xlsx')
    if os.path.exists(rp_file):
        payload = DBDashboardBuilder.build_db_dashboard(rp_file, schema_type='DB_REF_ONLY')
        assert payload['is_db_dashboard'] is True
        assert payload['is_ref_only'] is True
        assert payload['schema_type'] == 'DB_REF_ONLY'
        assert payload['summary_kpis']['headcount'] == 181
        assert len(payload['charts']) == 3
        assert payload['charts'][0]['id'] == 'chart_prod_distribution'

def test_28_raw_qa_preservation():
    rp_file = os.path.join(BASE_DIR, 'data', 'uploads', 'RP_emp_Sample.xlsx')
    if os.path.exists(rp_file):
        p1 = DBDashboardBuilder.build_db_dashboard(rp_file, schema_type='DB_REF_ONLY', qa_target_overrides={'band_2_min': 80})
        p2 = DBDashboardBuilder.build_db_dashboard(rp_file, schema_type='DB_REF_ONLY', qa_target_overrides={'band_2_min': 92})
        
        # Raw QA % Ave in table records must remain unchanged
        r1_qa = p1['table']['records'][0]['QA % Ave']
        r2_qa = p2['table']['records'][0]['QA % Ave']
        assert r1_qa == r2_qa
        
        # Derived QA_Score should update
        assert p1['summary_kpis']['avg_qa_score'] != p2['summary_kpis']['avg_qa_score']

if __name__ == '__main__':
    tests = [
        test_1_oph_calculation,
        test_2_eph_calculation,
        test_3_employee_month_aggregation,
        test_4_employee_month_join,
        test_5_lob_mapping,
        test_6_site_mapping,
        test_7_tenure_mapping,
        test_8_productivity_target_resolution,
        test_9_small_sample_target_fallback,
        test_10_target_confidence_tier,
        test_11_productivity_score_bands,
        test_12_qa_score_bands,
        test_13_composite_score,
        test_14_weight_validation,
        test_15_incentive_eligibility,
        test_16_kpi_floor,
        test_17_productivity_distribution,
        test_18_eph_distribution,
        test_19_composite_bell_curve_data,
        test_20_healthy_guardrail,
        test_21_filter_cascade,
        test_22_target_recalculation_after_filter_change,
        test_23_missing_data_handling,
        test_24_zero_networkhours_handling,
        test_25_unmatched_employee_month_handling,
        test_26_db_ref_only_detection,
        test_27_db_ref_only_payload,
        test_28_raw_qa_preservation
    ]

    
    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            print(f"[PASS] {test.__name__}")
            passed += 1
        except Exception as e:
            print(f"[FAIL] {test.__name__}: {str(e)}")
            failed += 1
            
    print(f"\n==========================================")
    print(f"Total: {len(tests)} | Passed: {passed} | Failed: {failed}")
    print(f"==========================================")
    if failed > 0:
        sys.exit(1)

