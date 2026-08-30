import os
import pandas as pd
from services.file_parser import FileParser

class DBDatasetDetector:
    """
    Detector service that determines if an uploaded file matches the DB Performance structure:
    - DB_FULL: Contains both daily OPH Prod data and monthly Employee Reference data.
    - DB_REF_ONLY: Contains monthly Employee Reference data only (e.g. RP_emp_Sample.xlsx).
    - GENERIC: Standard generic spreadsheet dataset.
    """

    @classmethod
    def detect_schema_type(cls, filepath: str) -> str:
        """
        Inspects sheets and column headers in an uploaded file to classify its schema.
        Returns: 'DB_FULL', 'DB_REF_ONLY', or 'GENERIC'.
        """
        sheets = cls.get_db_sheets(filepath)
        has_oph = sheets['oph_sheet'] is not None
        has_ref = sheets['ref_sheet'] is not None

        if has_oph and has_ref:
            return 'DB_FULL'
        elif has_ref:
            return 'DB_REF_ONLY'
        else:
            return 'GENERIC'

    @classmethod
    def get_db_sheets(cls, filepath: str) -> dict:
        """
        Identifies and returns sheet names for OPH Prod and Employee Reference tables.
        """
        sheet_names = FileParser.get_sheet_names(filepath)
        oph_sheet = None
        ref_sheet = None

        for s in sheet_names:
            try:
                df = FileParser.parse_file(filepath, sheet_name=s)
                cols_lower = [str(c).strip().lower() for c in df.columns]

                if any(k in cols_lower for k in ['ordercount', 'networkhours', 'workdate', 'oph prod']):
                    oph_sheet = s
                if any(k in cols_lower for k in ['scorecard group', 'omnis id', 'omnisid', 'tenure', 'qa % ave']):
                    ref_sheet = s
            except Exception:
                continue

        return {
            'oph_sheet': oph_sheet,
            'ref_sheet': ref_sheet
        }

    @classmethod
    def is_db_dataset(cls, filepath: str) -> bool:
        """
        Returns True if the dataset is either DB_FULL or DB_REF_ONLY.
        """
        schema_type = cls.detect_schema_type(filepath)
        return schema_type in ['DB_FULL', 'DB_REF_ONLY']
