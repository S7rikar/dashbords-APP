import os
import pandas as pd
import numpy as np

class FileParser:
    """
    Service to parse CSV and Excel (.xlsx, .xls) files.
    Supports multi-sheet extraction and data sanitization.
    """

    @staticmethod
    def get_sheet_names(filepath: str) -> list[str]:
        ext = os.path.splitext(filepath)[1].lower()
        if ext in ['.xlsx', '.xls']:
            try:
                excel_file = pd.ExcelFile(filepath)
                return excel_file.sheet_names
            except Exception as e:
                raise ValueError(f"Failed to read sheets from Excel file: {str(e)}")
        elif ext == '.csv':
            return ['Sheet1']
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    @staticmethod
    def parse_file(filepath: str, sheet_name: str = None) -> pd.DataFrame:
        ext = os.path.splitext(filepath)[1].lower()
        
        try:
            if ext == '.csv':
                # Try UTF-8 first, fallback to latin-1
                try:
                    df = pd.read_csv(filepath)
                except UnicodeDecodeError:
                    df = pd.read_csv(filepath, encoding='latin-1')
            elif ext in ['.xlsx', '.xls']:
                excel_file = pd.ExcelFile(filepath)
                sheets = excel_file.sheet_names
                target_sheet = sheet_name if (sheet_name and sheet_name in sheets) else sheets[0]
                df = pd.read_excel(filepath, sheet_name=target_sheet)
            else:
                raise ValueError(f"Unsupported file extension: {ext}")
            
            # Clean column names
            df.columns = [str(col).strip() for col in df.columns]
            
            # Remove entirely empty rows and columns
            df = df.dropna(how='all')
            df = df.dropna(how='all', axis=1)

            # Replace NaN/Inf values with None for JSON compatibility
            df = df.replace([np.inf, -np.inf], np.nan)
            
            return df
        except Exception as e:
            raise ValueError(f"Data parsing error: {str(e)}")
