import pandas as pd
import numpy as np
from services.file_parser import FileParser
from services.db_dataset_detector import DBDatasetDetector

class DBDataJoiner:
    """
    Handles data extraction, sanitization, aggregation to employee-month level,
    and joining OPH Prod with Employee Reference.
    """

    @classmethod
    def prepare_employee_month_dataset(cls, filepath: str) -> dict:
        """
        Parses workbook, aggregates OPH Prod to employee-month, joins with Employee Reference,
        and returns clean DataFrame plus validation warnings.
        """
        sheets = DBDatasetDetector.get_db_sheets(filepath)
        oph_sheet = sheets.get('oph_sheet')
        ref_sheet = sheets.get('ref_sheet')

        warnings = []

        if not oph_sheet or not ref_sheet:
            # Attempt to find single-sheet or best matches
            sheet_names = FileParser.get_sheet_names(filepath)
            if len(sheet_names) == 1:
                df_single = FileParser.parse_file(filepath, sheet_name=sheet_names[0])
                return cls._process_single_table_dataset(df_single)
            raise ValueError(f"Could not identify both 'OPH Prod' and 'Employee Reference' sheets in workbook. Found sheets: {sheet_names}")

        df_oph_raw = FileParser.parse_file(filepath, sheet_name=oph_sheet)
        df_ref_raw = FileParser.parse_file(filepath, sheet_name=ref_sheet)

        # 1. Normalize Column Names
        oph_col_map = {c: cls._find_canonical_oph_name(c) for c in df_oph_raw.columns}
        df_oph = df_oph_raw.rename(columns=oph_col_map)

        ref_col_map = {c: cls._find_canonical_ref_name(c) for c in df_ref_raw.columns}
        df_ref = df_ref_raw.rename(columns=ref_col_map)

        # 2. Validate essential columns
        req_oph = ['OmnisID', 'WorkDate', 'NetWorkHours', 'OrderCount', 'NoteCount', 'Match']
        for col in req_oph:
            if col not in df_oph.columns:
                raise ValueError(f"Missing required OPH Prod column: {col}")

        req_ref = ['OmnisID', 'Month', 'Location', 'TENURE', 'QA % Ave']
        for col in req_ref:
            if col not in df_ref.columns:
                raise ValueError(f"Missing required Employee Reference column: {col}")

        # 3. Clean and sanitize OPH Prod
        df_oph = df_oph.dropna(subset=['OmnisID', 'WorkDate']).copy()
        df_oph['OmnisID'] = df_oph['OmnisID'].astype(str).str.strip().str.upper()
        df_oph['Match'] = df_oph['Match'].astype(str).str.strip()

        # Parse WorkDate and derive Month string
        df_oph['WorkDate_dt'] = pd.to_datetime(df_oph['WorkDate'], errors='coerce')
        invalid_dates = df_oph['WorkDate_dt'].isna().sum()
        if invalid_dates > 0:
            warnings.append(f"Ignored {invalid_dates} OPH Prod rows with invalid WorkDate values.")
            df_oph = df_oph.dropna(subset=['WorkDate_dt']).copy()

        df_oph['Month'] = df_oph['WorkDate_dt'].dt.strftime('%B %Y')

        # Convert numeric columns
        for num_col in ['NetWorkHours', 'OrderCount', 'NoteCount']:
            df_oph[num_col] = pd.to_numeric(df_oph[num_col], errors='coerce').fillna(0.0)

        # 4. Clean and sanitize Employee Reference
        df_ref['OmnisID'] = df_ref['OmnisID'].astype(str).str.strip().str.upper()
        df_ref['Month'] = df_ref['Month'].astype(str).str.strip()
        df_ref['Location'] = df_ref['Location'].astype(str).str.strip()
        df_ref['TENURE'] = df_ref['TENURE'].astype(str).str.strip()
        
        # QA % Ave sanitization (handle 0-100 vs 0-1 float)
        qa_series = pd.to_numeric(df_ref['QA % Ave'], errors='coerce')
        if (qa_series.dropna() > 1.0).any():
            qa_series = qa_series / 100.0
        df_ref['QA % Ave'] = qa_series.clip(0.0, 1.0)

        # Check for duplicate Employee Reference rows
        dup_ref = df_ref.duplicated(subset=['OmnisID', 'Month'], keep='first')
        if dup_ref.any():
            warnings.append(f"Found {dup_ref.sum()} duplicate (OmnisID, Month) rows in Employee Reference. Kept first instance.")
            df_ref = df_ref.drop_duplicates(subset=['OmnisID', 'Month'], keep='first').copy()

        # 5. Aggregate OPH Prod to Employee-Month level
        emp_month_agg = df_oph.groupby(['OmnisID', 'Month'], as_index=False).agg({
            'OrderCount': 'sum',
            'NoteCount': 'sum',
            'NetWorkHours': 'sum',
            'Match': 'first'
        })

        # Calculate exact OPH and EPH rates without zero division
        def calc_oph(row):
            hours = row['NetWorkHours']
            return (row['OrderCount'] / hours) if hours > 0 else np.nan

        def calc_eph(row):
            hours = row['NetWorkHours']
            return (row['NoteCount'] / hours) if hours > 0 else np.nan

        emp_month_agg['OPH'] = emp_month_agg.apply(calc_oph, axis=1)
        emp_month_agg['EPH'] = emp_month_agg.apply(calc_eph, axis=1)

        zero_hours_cnt = (emp_month_agg['NetWorkHours'] <= 0).sum()
        if zero_hours_cnt > 0:
            warnings.append(f"{zero_hours_cnt} employee-month records had 0 NetWorkHours. Marked OPH/EPH as unavailable.")

        # 6. Join Employee-Month aggregated OPH Prod with Employee Reference on (OmnisID, Month)
        merged = pd.merge(
            emp_month_agg,
            df_ref[['OmnisID', 'Month', 'Location', 'TENURE', 'QA % Ave', 'Scorecard Group']],
            on=['OmnisID', 'Month'],
            how='inner'
        )

        unmatched_oph = len(emp_month_agg) - len(merged)
        if unmatched_oph > 0:
            warnings.append(f"{unmatched_oph} OPH Prod employee-month records could not be matched with Employee Reference data.")

        # Assign LOB, Site, Tenure standard fields
        merged['LOB'] = merged['Match']
        merged['Site'] = merged['Location']
        merged['Tenure'] = merged['TENURE']

        return {
            'status': 'success',
            'data': merged,
            'warnings': warnings,
            'total_employee_months': len(merged),
            'distinct_employees': merged['OmnisID'].nunique()
        }

    @classmethod
    def _process_single_table_dataset(cls, df: pd.DataFrame) -> dict:
        """Fallback for single flat pre-joined tables."""
        warnings = []
        df_clean = df.copy()
        
        # Standardize column headers
        mapping = {}
        for c in df_clean.columns:
            lower = cls._clean_str(c)
            if 'omnis' in lower or 'emp' in lower:
                mapping[c] = 'OmnisID'
            elif 'date' in lower or 'month' in lower:
                mapping[c] = 'Month'
            elif 'order' in lower or 'oph' in lower:
                mapping[c] = 'OrderCount' if 'count' in lower else 'OPH'
            elif 'networkhours' in lower or 'hours' in lower:
                mapping[c] = 'NetWorkHours'
            elif 'match' in lower or 'lob' in lower or 'scorecard' in lower:
                mapping[c] = 'LOB'
            elif 'location' in lower or 'site' in lower:
                mapping[c] = 'Site'
            elif 'tenure' in lower:
                mapping[c] = 'Tenure'
            elif 'qa' in lower:
                mapping[c] = 'QA % Ave'

        df_clean = df_clean.rename(columns=mapping)
        return {
            'status': 'success',
            'data': df_clean,
            'warnings': warnings,
            'total_employee_months': len(df_clean),
            'distinct_employees': df_clean['OmnisID'].nunique() if 'OmnisID' in df_clean.columns else len(df_clean)
        }

    @staticmethod
    def _find_canonical_oph_name(name: str) -> str:
        s = name.strip().lower().replace(' ', '').replace('_', '')
        if 'omnis' in s:
            return 'OmnisID'
        if 'workdate' in s or 'date' in s:
            return 'WorkDate'
        if 'networkhours' in s or 'nethours' in s:
            return 'NetWorkHours'
        if 'totalloginhours' in s or 'loginhours' in s:
            return 'TotalLoginHours'
        if 'totalbreakhours' in s or 'breakhours' in s:
            return 'TotalBreakHours'
        if 'ordercount' in s or 'orders' in s:
            return 'OrderCount'
        if 'notecount' in s or 'notes' in s:
            return 'NoteCount'
        if 'match' in s:
            return 'Match'
        if 'designation' in s:
            return 'Designation'
        if 'pmu' in s:
            return 'PMU'
        return name.strip()

    @staticmethod
    def _find_canonical_ref_name(name: str) -> str:
        s = name.strip().lower().replace(' ', '').replace('_', '').replace('%', '')
        if 'omnis' in s:
            return 'OmnisID'
        if 'month' in s:
            return 'Month'
        if 'quarter' in s:
            return 'Quarter'
        if 'location' in s or 'site' in s:
            return 'Location'
        if 'scorecard' in s:
            return 'Scorecard Group'
        if 'tenure' in s:
            return 'TENURE'
        if 'qa' in s:
            return 'QA % Ave'
        return name.strip()

    @staticmethod
    def _clean_str(s: str) -> str:
        return str(s).strip().lower().replace(' ', '').replace('_', '')
