import pandas as pd
import numpy as np

class DBCompositeEngine:
    """
    Composite Score Engine.
    Calculates weighted Total Score = (Productivity Score * Prod Weight) + (QA Score * QA Weight).
    Validates weight inputs (must sum to 100%).
    """

    DEFAULT_PROD_WEIGHT = 0.65
    DEFAULT_QA_WEIGHT = 0.35

    @classmethod
    def calculate_composite_scores(cls, df: pd.DataFrame, prod_weight: float = 0.65, qa_weight: float = 0.35) -> pd.DataFrame:
        """
        Computes Total Score for every row using specified weights.
        """
        df_comp = df.copy()

        # Normalize weights to ratios (e.g. 65 -> 0.65)
        pw = float(prod_weight) / 100.0 if prod_weight > 1.0 else float(prod_weight)
        qw = float(qa_weight) / 100.0 if qa_weight > 1.0 else float(qa_weight)

        # Validate sum equals 1.0 (with slight float tolerance)
        total_w = round(pw + qw, 4)
        if abs(total_w - 1.0) > 0.001:
            raise ValueError(f"Productivity weight ({pw*100:.1f}%) and QA weight ({qw*100:.1f}%) must sum to 100%.")

        total_scores = []
        for idx, row in df_comp.iterrows():
            ps = row.get('Productivity_Score')
            qs = row.get('QA_Score')

            if pd.isna(ps) or pd.isna(qs):
                total_scores.append(np.nan)
            else:
                total_score = (float(ps) * pw) + (float(qs) * qw)
                total_scores.append(round(total_score, 2))

        df_comp['Total_Score'] = total_scores
        return df_comp
