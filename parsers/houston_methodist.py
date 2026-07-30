import json
import pandas as pd
import time
from parsers.base_parser import HospitalParser


class HoustonMethodistParser(HospitalParser):
    """
    Parser for Houston Methodist JSON files.
    
    File structure (nested JSON):
        Each procedure contains a list of standard_charges with
        gross_charge, discounted_cash, and payer_name at the same level.
    
    The parser flattens this nested structure into one row per
    procedure-charge combination.
    
    Reusability:
        Works for ANY Houston Methodist campus (Main, Cypress, Sugar Land)
        because all campuses use the same JSON schema.
    
    Call by Reference:
        The rows list is built fresh each time (new dicts = call by value).
        The returned DataFrame is the original object (call by reference).
    """
    
    def __init__(self, hospital_name: str = "Houston Methodist", hospital_source: str = "houston_methodist") -> None:
        """
        Initialize with hospital info.
        
        Args:
            hospital_name: Display name (varies by campus)
            hospital_source: Unique identifier (varies by campus)
        """
        super().__init__(
            hospital_name=hospital_name,
            hospital_source=hospital_source
        )
        
    def parse(self, filepath: str) -> pd.DataFrame:
        """
        Parse Houston Methodist JSON into standard PriceScope format.
        
        Args:
            filepath: Path to the Houston Methodist JSON file
            
        Returns:
            DataFrame with standardized pricing columns
        """
        print(f"Loading {self.hospital_name} JSON (this may take a minute)...")
        start_time: float = time.time()
        
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            data: dict = json.load(f)
        
        file_hospital_name: str = data.get('hospital_name', self.hospital_name)
        self.hospital_name = file_hospital_name
        
        items: list = data.get('standard_charge_information', [])
        print(f"Found {len(items):,} procedures. Flattening nested data...")
        
        rows: list = self._flatten_items(items)
        
        df: pd.DataFrame = pd.DataFrame(rows)
        df = self.clean_prices(df)
        df = self.add_hospital_info(df)
        
        self.load_time = time.time() - start_time
        self.report_stats(df)
        
        return df
    
    def _flatten_items(self, items: list) -> list:
        """
        Flatten nested JSON procedures into a list of dictionaries.
        
        Each procedure contains a list of charges. Creates one
        dictionary per charge (call by value — new dict each time).
        
        Args:
            items: List of procedure dictionaries from the JSON
            
        Returns:
            List of flat dictionaries ready for pd.DataFrame()
        """
        rows: list = []
        
        for item in items:
            description: str = item.get('description', '')
            
            codes: list = item.get('code_information', [])
            code_1: str = codes[0].get('code', '') if codes else ''
            code_1_type: str = codes[0].get('type', '') if codes else ''
            
            charges: list = item.get('standard_charges', [])
            
            if not charges:
                continue
            
            for charge in charges:
                row: dict = {
                    'description': description,
                    'code|1': code_1,
                    'code|1|type': code_1_type,
                    'standard_charge|gross': charge.get('gross_charge'),
                    'standard_charge|discounted_cash': charge.get('discounted_cash'),
                    'standard_charge|negotiated_dollar': charge.get('negotiated_rate'),
                    'payer_name': charge.get('payer_name'),
                    'plan_name': charge.get('plan_name'),
                    'billing_class': charge.get('billing_class', ''),
                    'setting': charge.get('setting', ''),
                    'standard_charge|min': charge.get('minimum'),
                    'standard_charge|max': charge.get('maximum'),
                }
                rows.append(row)
        
        return rows


def parse_houston_methodist(filepath: str) -> pd.DataFrame:
    """
    Convenience function for backward compatibility with compare.py.
    
    Args:
        filepath: Path to the Houston Methodist JSON file
        
    Returns:
        DataFrame with standardized pricing columns
    """
    parser: HoustonMethodistParser = HoustonMethodistParser()
    return parser.parse(filepath)


if __name__ == "__main__":
    df = parse_houston_methodist(
        "74110155_the-methodist-hospital_standardcharges.json"
    )
    print("Sample data:")
    print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))