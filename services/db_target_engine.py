import pandas as pd
import numpy as np

class DBTargetEngine:
    """
    Productivity Target Engine & Calibration Service.
    Calculates LOB + Tenure percentile cutpoints, handles small-sample fallbacks,
    confidence tiers, target resolution, and row-level target matching.
    """

    DEFAULT_QA_TARGETS = {
        'band_2_min': 80.0,  # 80%
        'band_3_min': 90.0,  # 90%
        'band_4_min': 95.0,  # 95%
        'band_5_min': 98.0   # 98%
    }

    @classmethod
    def calibrate_all_targets(cls, df: pd.DataFrame) -> dict:
        """
        Calibrates baseline productivity targets for every LOB + Tenure cell in the dataset.
        Returns a dictionary mapping (LOB, Tenure) to target dictionary and confidence tier.
        """
        calibrated_targets = {}
        lob_blended_targets = {}

        if df.empty or 'LOB' not in df.columns or 'Tenure' not in df.columns or 'OPH' not in df.columns:
            return calibrated_targets

        # 1. Compute LOB all-tenure blended targets first (for fallbacks)
        for lob, lob_group in df.groupby('LOB'):
            oph_vals = lob_group['OPH'].dropna().values
            n_lob = len(oph_vals)
            lob_blended_targets[lob] = cls._compute_percentiles(oph_vals, n_lob)

        # 2. Compute cell-specific LOB + Tenure targets
        for (lob, tenure), cell_group in df.groupby(['LOB', 'Tenure']):
            oph_vals = cell_group['OPH'].dropna().values
            n_cell = len(oph_vals)

            if n_cell >= 5:
                target_dict = cls._compute_percentiles(oph_vals, n_cell)
            else:
                # Fallback to LOB all-tenure blended target
                target_dict = lob_blended_targets.get(lob, cls._fallback_default_targets())
                target_dict['is_fallback'] = True
                target_dict['fallback_reason'] = f"Sample size n={n_cell} < 5. Used LOB all-tenure blended target."

            calibrated_targets[(lob, tenure)] = target_dict

        return {
            'by_cell': calibrated_targets,
            'by_lob_blended': lob_blended_targets
        }

    @classmethod
    def get_confidence_tier(cls, sample_size: int) -> dict:
        """
        Determines target confidence tier based on sample size n.
        """
        if sample_size >= 100:
            return {'tier': 'Good', 'label': 'Solid basis for a real target', 'color': 'success'}
        elif sample_size >= 30:
            return {'tier': 'Fair', 'label': 'Usable, keep an eye on it', 'color': 'info'}
        elif sample_size >= 10:
            return {'tier': 'Thin', 'label': 'Directional only', 'color': 'warning'}
        else:
            return {'tier': 'Insufficient', 'label': "Don't publish without more data", 'color': 'danger'}

    @classmethod
    def _compute_percentiles(cls, oph_vals: np.ndarray, n: int) -> dict:
        """
        Computes exact 2nd, 8th, 88th, 96th percentile cutpoints for Band 2-5 minimums.
        """
        if len(oph_vals) == 0:
            return cls._fallback_default_targets()

        p2 = float(np.percentile(oph_vals, 2))
        p8 = float(np.percentile(oph_vals, 8))
        p88 = float(np.percentile(oph_vals, 88))
        p96 = float(np.percentile(oph_vals, 96))

        # Enforce monotonic separation (T2 < T3 < T4 < T5)
        p2 = round(p2, 2)
        p8 = round(max(p8, p2 + 0.01), 2)
        p88 = round(max(p88, p8 + 0.01), 2)
        p96 = round(max(p96, p88 + 0.01), 2)

        conf = cls.get_confidence_tier(n)

        return {
            'band_2_min': p2,
            'band_3_min': p8,
            'band_4_min': p88,
            'band_5_min': p96,
            'sample_size': n,
            'confidence': conf,
            'is_fallback': False
        }

    @staticmethod
    def _fallback_default_targets() -> dict:
        return {
            'band_2_min': 8.0,
            'band_3_min': 10.0,
            'band_4_min': 15.0,
            'band_5_min': 18.0,
            'sample_size': 0,
            'confidence': {'tier': 'Insufficient', 'label': 'No data available', 'color': 'danger'},
            'is_fallback': True
        }

    @classmethod
    def resolve_active_targets(cls, calibration_data: dict, selected_lobs: list, selected_tenures: list, target_overrides: dict = None) -> dict:
        """
        Resolves active target UI numbers for current filter selection.
        If custom target_overrides are provided (from user edit), applies overrides.
        """
        by_cell = calibration_data.get('by_cell', {})
        by_lob_blended = calibration_data.get('by_lob_blended', {})

        # Default resolution: find matching cell if single LOB + Tenure selected, or blended
        resolved = None

        if len(selected_lobs) == 1 and len(selected_tenures) == 1:
            key = (selected_lobs[0], selected_tenures[0])
            resolved = by_cell.get(key)

        if not resolved and len(selected_lobs) == 1:
            resolved = by_lob_blended.get(selected_lobs[0])

        if not resolved:
            # Aggregate across all matching cells
            matching_targets = [target for (lob, ten), target in by_cell.items()
                                if (not selected_lobs or lob in selected_lobs) and
                                   (not selected_tenures or ten in selected_tenures)]
            if matching_targets:
                avg_b2 = round(float(np.mean([t['band_2_min'] for t in matching_targets])), 2)
                avg_b3 = round(float(np.mean([t['band_3_min'] for t in matching_targets])), 2)
                avg_b4 = round(float(np.mean([t['band_4_min'] for t in matching_targets])), 2)
                avg_b5 = round(float(np.mean([t['band_5_min'] for t in matching_targets])), 2)
                total_n = sum(t['sample_size'] for t in matching_targets)
                resolved = {
                    'band_2_min': avg_b2,
                    'band_3_min': avg_b3,
                    'band_4_min': avg_b4,
                    'band_5_min': avg_b5,
                    'sample_size': total_n,
                    'confidence': cls.get_confidence_tier(total_n),
                    'is_fallback': False
                }

        if not resolved:
            resolved = cls._fallback_default_targets()

        # Apply target overrides if user manually edited targets
        if target_overrides:
            for k in ['band_2_min', 'band_3_min', 'band_4_min', 'band_5_min']:
                if k in target_overrides:
                    resolved[k] = float(target_overrides[k])

        return resolved
