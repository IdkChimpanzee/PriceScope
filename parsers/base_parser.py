import pandas as pd
import time
import sys

class HospitalParser:
    """
    Base class for all hospital parsers.
    
    All hospital-specific parsers inherit from this class
    and override the parse() method.
    
    Note on call by reference:
        DataFrames in Python are passed by reference (call by reference).
        This means if you modify a DataFrame inside a function,
        the original DataFrame is also modified. Use .copy() if you
        need to preserve the original.
    """
    
    def __init__(self, hospital_name: str, hospital_source: str):
        """
        Initialize the parser.
        
        Args:
            hospital_name: Display name (e.g., "Memorial Hermann TMC")
            hospital_source: Short identifier (e.g., "memorial_hermann")
        """
        self.hospital_name: str = hospital_name
        self.hospital_source: str = hospital_source
        self.load_time: float = 0.0
        self.memory_mb: float = 0.0
        self.row_count: int = 0
        self.procedure_count: int = 0
    
    def parse(self, filepath: str) -> pd.DataFrame:
        """
        Parse a hospital pricing file into standard PriceScope format.
        Must be overridden by each hospital-specific parser.
        
        Args:
            filepath: Path to the hospital's pricing file
            
        Returns:
            DataFrame with standardized columns
        """
        raise NotImplementedError("Each hospital parser must implement parse()")
    
    def clean_prices(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Convert price columns from strings to numbers.
        
        Args:
            df: DataFrame with price columns as strings
            
        Returns:
            Same DataFrame with price columns converted to float
            (modified in place — call by reference)
        """
        price_cols: list[str] = [
            'standard_charge|gross', 
            'standard_charge|discounted_cash',
            'standard_charge|negotiated_dollar', 
            'standard_charge|min',
            'standard_charge|max'
        ]
        for col in price_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        return df
    
    def add_hospital_info(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Add hospital name and source columns.
        
        Args:
            df: DataFrame to label
            
        Returns:
            Same DataFrame with hospital_name and hospital_source added
            (modified in place — call by reference)
        """
        df['hospital_name'] = self.hospital_name
        df['hospital_source'] = self.hospital_source
        return df
    
    def report_stats(self, df: pd.DataFrame) -> None:
        """
        Print loading stats including time and memory.
        
        Args:
            df: The loaded DataFrame
        """
        self.row_count = len(df)
        self.procedure_count = df['description'].nunique()
        self.memory_mb = df.memory_usage(deep=True).sum() / (1024 * 1024)
        
        print(f"  Hospital:    {self.hospital_name}")
        print(f"  Rows:        {self.row_count:,}")
        print(f"  Procedures:  {self.procedure_count:,}")
        print(f"  Memory:      {self.memory_mb:.1f} MB")
        print(f"  Load time:   {self.load_time:.2f} seconds")
        print()