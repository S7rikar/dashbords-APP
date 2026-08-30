import pandas as pd
import numpy as np

class DBScoringEngine:
    """
    Scoring Engine for Productivity (OPH), EPH Actuals, and QA (% Ave).
    Scores each employee-month record (1 to 5) using individual row-level LOB + Tenure targets
    or company-wide QA targets.
    """

    @classmethod
    def score_dataset(cls, df: pd.DataFrame, calibration_data: dict, qa_targets: dict, prod_overrides: dict = None) -> pd.DataFrame:
        """
        Calculates row-level Productivity Scores, EPH Scores, and QA Scores for the dataset.
        Enforces Multi-Select LOB+Tenure row-level target matching.
        """
        df_scored = df.copy()

        by_cell = calibration_data.get('by_cell', {})
        by_lob_blended = calibration_data.get('by_lob_blended', {})

        # Default QA targets in ratio form (0-1)
        q2 = float(qa_targets.get('band_2_min', 80.0)) / 100.0 if qa_targets.get('band_2_min', 80.0) > 1.0 else float(qa_targets.get('band_2_min', 0.80))
        q3 = float(qa_targets.get('band_3_min', 90.0)) / 100.0 if qa_targets.get('band_3_min', 90.0) > 1.0 else float(qa_targets.get('band_3_min', 0.90))
        q4 = float(qa_targets.get('band_4_min', 95.0)) / 100.0 if qa_targets.get('band_4_min', 95.0) > 1.0 else float(qa_targets.get('band_4_min', 0.95))
        q5 = float(qa_targets.get('band_5_min', 98.0)) / 100.0 if qa_targets.get('band_5_min', 98.0) > 1.0 else float(qa_targets.get('band_5_min', 0.98))

        prod_scores = []
        eph_scores = []
        qa_scores = []

        for idx, row in df_scored.iterrows():
            lob = row.get('LOB')
            tenure = row.get('Tenure')
            oph = row.get('OPH')
            eph = row.get('EPH')
            qa_val = row.get('QA % Ave')

            # 1. Resolve row-specific productivity targets
            if prod_overrides:
                t2 = float(prod_overrides['band_2_min'])
                t3 = float(prod_overrides['band_3_min'])
                t4 = float(prod_overrides['band_4_min'])
                t5 = float(prod_overrides['band_5_min'])
            else:
                target_dict = by_cell.get((lob, tenure))
                if not target_dict:
                    target_dict = by_lob_blended.get(lob)
                if not target_dict:
                    t2, t3, t4, t5 = 8.0, 10.0, 15.0, 18.0
                else:
                    t2 = float(target_dict['band_2_min'])
                    t3 = float(target_dict['band_3_min'])
                    t4 = float(target_dict['band_4_min'])
                    t5 = float(target_dict['band_5_min'])

            # Score Productivity (OPH)
            prod_score = cls._assign_score_band(oph, t2, t3, t4, t5)
            prod_scores.append(prod_score)

            # Score EPH Actuals against active productivity targets
            eph_score = cls._assign_score_band(eph, t2, t3, t4, t5)
            eph_scores.append(eph_score)

            # Score QA (% Ave)
            qa_score = cls._assign_score_band(qa_val, q2, q3, q4, q5)
            qa_scores.append(qa_score)

        df_scored['Productivity_Score'] = prod_scores
        df_scored['EPH_Score'] = eph_scores
        df_scored['QA_Score'] = qa_scores

        return df_scored

    @staticmethod
    def _assign_score_band(val, min2, min3, min4, min5):
        if val is None or pd.isna(val):
            return np.nan

        val = float(val)
        if val < min2:
            return 1
        elif val < min3:
            return 2
        elif val < min4:
            return 3
        elif val < min5:
            return 4
        else:
            return 5
