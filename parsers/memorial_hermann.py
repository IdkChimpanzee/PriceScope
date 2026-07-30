import pandas as pd
import time
from parsers.base_parser import HospitalParser

class MemorialHermannParser(HospitalParser):
    """
    Parser for Memorial Hermann CSV files.
    
    File structure:
        - Row 0-1: Metadata header (9 columns) — hospital name, address, attestation
        - Row 2+: Pricing data (27 columns) — procedures, prices, payer info
        
    Call by reference note:
        The returned DataFrame is the original object, not a copy.
        Modifying it outside this parser will affect the data.
    """
    
    def __init__(self):
        """Initialize with Memorial Hermann hospital info."""
        super().__init__(
            hospital_name="Memorial Hermann Texas Medical Center",
            hospital_source="memorial_hermann"
        )
    
    def parse(self, filepath: str) -> pd.DataFrame:
        """
        Parse Memorial Hermann CSV into standard PriceScope format.
        
        Args:
            filepath: Path to the Memorial Hermann CSV file
            
        Returns:
            DataFrame with standardized pricing columns
        """
        print(f"Loading {self.hospital_name}...")
        start_time: float = time.time()
        
        # Skip 2-row metadata header
        df: pd.DataFrame = pd.read_csv(
            filepath, 
            skiprows=2, 
            on_bad_lines='skip', 
            low_memory=False
        )
        
        # Clean and label — both modify df in place (call by reference)
        df = self.clean_prices(df)
        df = self.add_hospital_info(df)
        
        self.load_time = time.time() - start_time
        self.report_stats(df)
        
        return df


# Convenience function for backward compatibility
def parse_memorial_hermann(filepath: str) -> pd.DataFrame:
    """
    Convenience wrapper for MemorialHermannParser.
    
    Args:
        filepath: Path to the Memorial Hermann CSV file
        
    Returns:
        DataFrame with standardized pricing columns
    """
    parser: MemorialHermannParser = MemorialHermannParser()
    return parser.parse(filepath)


if __name__ == "__main__":
    df = parse_memorial_hermann(
        "741152597_memorial-hermann-texas-medical-center_standardcharges.csv"
    )
    print("Sample data:")
    print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))