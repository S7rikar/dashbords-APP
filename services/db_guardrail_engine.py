import pandas as pd
import numpy as np

class DBGuardrailEngine:
    """
    Healthy Bell-Curve Guardrail Engine.
    Evaluates productivity score distribution against the 3 health conditions.
    """

    @classmethod
    def evaluate_guardrail(cls, df: pd.DataFrame) -> dict:
        """
        Evaluates the productivity score distribution of the filtered dataset.
        Returns status ('Healthy' vs 'Review — outside guardrails') and breakdown percentages.
        """
        if df.empty or 'Productivity_Score' not in df.columns:
            return {
                'status': 'Review — outside guardrails',
                'is_healthy': False,
                'reasons': ['No population data available'],
                'breakdown': {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0}
            }

        scores = df['Productivity_Score'].dropna()
        total_n = len(scores)

        if total_n == 0:
            return {
                'status': 'Review — outside guardrails',
                'is_healthy': False,
                'reasons': ['Empty score distribution'],
                'breakdown': {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0}
            }

        counts = {b: int((scores == b).sum()) for b in [1, 2, 3, 4, 5]}
        pcts = {b: round((counts[b] / total_n) * 100.0, 2) for b in [1, 2, 3, 4, 5]}

        b1_2_pct = pcts[1] + pcts[2]
        b3_pct = pcts[3]
        b4_5_pct = pcts[4] + pcts[5]

        reasons = []

        # Condition 1: Bands 1 + 2 combined < 10%
        cond1 = b1_2_pct < 10.0
        if not cond1:
            reasons.append(f"Bands 1 + 2 combined ({b1_2_pct:.1f}%) is >= 10%")

        # Condition 2: Band 3 is clear majority AND > (B1+B2) AND > (B4+B5)
        cond2 = (b3_pct > b1_2_pct) and (b3_pct > b4_5_pct)
        if not cond2:
            reasons.append(f"Band 3 ({b3_pct:.1f}%) is not greater than both Bands 1+2 ({b1_2_pct:.1f}%) and Bands 4+5 ({b4_5_pct:.1f}%)")

        # Condition 3: Bands 4 + 5 combined <= 15%
        cond3 = b4_5_pct <= 15.0
        if not cond3:
            reasons.append(f"Bands 4 + 5 combined ({b4_5_pct:.1f}%) is > 15%")

        is_healthy = cond1 and cond2 and cond3
        status_text = "Healthy" if is_healthy else "Review — outside guardrails"

        return {
            'status': status_text,
            'is_healthy': is_healthy,
            'reasons': reasons if not is_healthy else ["All 3 healthy distribution conditions met"],
            'breakdown': pcts,
            'counts': counts,
            'aggregates': {
                'bands_1_2_pct': round(b1_2_pct, 1),
                'band_3_pct': round(b3_pct, 1),
                'bands_4_5_pct': round(b4_5_pct, 1)
            }
        }
