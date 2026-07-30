import pandas as pd
import time
from parsers.base_parser import HospitalParser


class TexasChildrensParser(HospitalParser):
    """
    Parser for Texas Children's Hospital CSV files.
    
    File structure:
        Same CMS format as Memorial Hermann:
        - Rows 0-1: Metadata header (9 columns)
        - Rows 2+: Pricing data (29 columns)
    
    Note:
        Texas Children's files are very large (1.4M+ rows, 341 MB).
        Procedure names use pediatric-specific terminology that may
        not match adult hospital naming conventions. Fuzzy matching
        will be needed to include these in cross-hospital comparisons.
    
    Call by Reference:
        Same behavior as MemorialHermannParser — returned DataFrame
        is the original object.
    """
    
    def __init__(self) -> None:
        """Initialize with Texas Children's hospital info."""
        super().__init__(
            hospital_name="Texas Children's Hospital",
            hospital_source="texas_childrens"
        )
    
    def parse(self, filepath: str) -> pd.DataFrame:
        """
        Parse Texas Children's CSV into standard PriceScope format.
        
        Uses same approach as Memorial Hermann (skiprows=2) since
        both follow the same CMS CSV structure.
        
        Args:
            filepath: Path to the Texas Children's CSV file
            
        Returns:
            DataFrame with standardized pricing columns
        """
        print(f"Loading {self.hospital_name} CSV (this is a large file, please wait)...")
        start_time: float = time.time()
        
        df: pd.DataFrame = pd.read_csv(
            filepath,
            skiprows=2,
            on_bad_lines='skip',
            low_memory=False
        )
        
        df = self.clean_prices(df)
        df = self.add_hospital_info(df)
        
        self.load_time = time.time() - start_time
        self.report_stats(df)
        
        return df


def parse_texas_childrens(filepath: str) -> pd.DataFrame:
    """
    Convenience function for backward compatibility with compare.py.
    
    Args:
        filepath: Path to the Texas Children's CSV file
        
    Returns:
        DataFrame with standardized pricing columns
    """
    parser: TexasChildrensParser = TexasChildrensParser()
    return parser.parse(filepath)


if __name__ == "__main__":
    import os
    csv_files = [f for f in os.listdir("..") if 'texas' in f.lower() and f.endswith('.csv')]
    if csv_files:
        df = parse_texas_childrens("../" + csv_files[0])
        print("Sample data:")
        print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))