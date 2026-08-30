import os
import sys
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.db_data_joiner import DBDataJoiner
from services.db_target_engine import DBTargetEngine
from services.db_scoring_engine import DBScoringEngine
from services.db_composite_engine import DBCompositeEngine
from services.db_incentive_engine import DBIncentiveEngine

SYNTHETIC_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'uploads', 'Synthetic_Sample_Data.xlsx')

def test_numerical_accuracy():
    # 1. Read raw spreadsheets directly with pandas
    oph_df = pd.read_excel(SYNTHETIC_FILE, sheet_name='OPH Prod (Sample)')
    ref_df = pd.read_excel(SYNTHETIC_FILE, sheet_name='Employee Reference (Sample)')

    # Pick employee EMP0001 in March 2026
    emp_id = 'EMP0001'
    month_str = 'March 2026'

    # Filter raw OPH Prod rows
    emp_oph_rows = oph_df[(oph_df['OmnisID'] == emp_id) & (pd.to_datetime(oph_df['WorkDate']).dt.strftime('%B %Y') == month_str)]
    raw_orders = emp_oph_rows['OrderCount'].sum()
    raw_hours = emp_oph_rows['NetWorkHours'].sum()
    expected_oph = raw_orders / raw_hours

    # Filter raw Employee Reference row
    emp_ref_row = ref_df[(ref_df['OMNIS ID'] == emp_id) & (ref_df['Month'] == month_str)].iloc[0]
    expected_qa = float(emp_ref_row['QA % Ave'])
    lob = emp_ref_row['Scorecard Group']
    tenure = emp_ref_row['TENURE']

    # 2. Run backend engine pipeline
    prepared = DBDataJoiner.prepare_employee_month_dataset(SYNTHETIC_FILE)
    df_joined = prepared['data']
    calib = DBTargetEngine.calibrate_all_targets(df_joined)

    # Get target minimums for (lob, tenure)
    cell_target = calib['by_cell'][(lob, tenure)]
    t2, t3, t4, t5 = cell_target['band_2_min'], cell_target['band_3_min'], cell_target['band_4_min'], cell_target['band_5_min']

    # Expected Productivity Score
    if expected_oph < t2: expected_p_score = 1
    elif expected_oph < t3: expected_p_score = 2
    elif expected_oph < t4: expected_p_score = 3
    elif expected_oph < t5: expected_p_score = 4
    else: expected_p_score = 5

    # Expected QA Score
    if expected_qa < 0.80: expected_q_score = 1
    elif expected_qa < 0.90: expected_q_score = 2
    elif expected_qa < 0.95: expected_q_score = 3
    elif expected_qa < 0.98: expected_q_score = 4
    else: expected_q_score = 5

    # Expected Composite Score (65% / 35%)
    expected_comp = round((expected_p_score * 0.65) + (expected_q_score * 0.35), 2)
    expected_eligible = (expected_comp >= 4.2) and (expected_p_score >= 3) and (expected_q_score >= 3)

    # 3. Fetch backend calculated row for EMP0001, March 2026
    df_scored = DBScoringEngine.score_dataset(df_joined, calib, DBTargetEngine.DEFAULT_QA_TARGETS)
    df_comp = DBCompositeEngine.calculate_composite_scores(df_scored, 0.65, 0.35)
    df_eval = DBIncentiveEngine.evaluate_incentive_and_floor(df_comp)

    backend_row = df_eval[(df_eval['OmnisID'] == emp_id) & (df_eval['Month'] == month_str)].iloc[0]

    print(f"\n==========================================")
    print(f"NUMERICAL VALIDATION FOR {emp_id} ({month_str}):")
    print(f"  Raw Orders: {raw_orders} | Raw NetWorkHours: {raw_hours}")
    print(f"  Expected OPH: {expected_oph:.6f} | Backend OPH: {backend_row['OPH']:.6f}")
    print(f"  Expected QA: {expected_qa:.4f} | Backend QA: {backend_row['QA % Ave']:.4f}")
    print(f"  Targets for ({lob}, {tenure}): B2={t2}, B3={t3}, B4={t4}, B5={t5}")
    print(f"  Expected Prod Score: {expected_p_score} | Backend Prod Score: {backend_row['Productivity_Score']}")
    print(f"  Expected QA Score: {expected_q_score} | Backend QA Score: {backend_row['QA_Score']}")
    print(f"  Expected Total Score: {expected_comp} | Backend Total Score: {backend_row['Total_Score']}")
    print(f"  Expected Incentive Eligible: {expected_eligible} | Backend Eligible: {backend_row['Incentive_Eligible']}")
    print(f"==========================================\n")

    assert abs(backend_row['OPH'] - expected_oph) < 1e-5
    assert abs(backend_row['QA % Ave'] - expected_qa) < 1e-5
    assert backend_row['Productivity_Score'] == expected_p_score
    assert backend_row['QA_Score'] == expected_q_score
    assert backend_row['Total_Score'] == expected_comp
    assert backend_row['Incentive_Eligible'] == expected_eligible

    print("[SUCCESS] Manual numerical validation matches backend calculations perfectly!")

if __name__ == '__main__':
    test_numerical_accuracy()
