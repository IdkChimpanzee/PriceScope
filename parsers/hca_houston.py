import json
import pandas as pd
import time
from parsers.base_parser import HospitalParser


class HCAHoustonParser(HospitalParser):
    """
    Parser for HCA Houston Healthcare JSON files.
    
    Key difference from Houston Methodist:
        HCA nests payer info INSIDE each standard_charge entry
        (payers_information), while Houston Methodist puts payer_name
        directly in each standard_charge. This requires a different
        flattening approach.
    
    Memory management:
        HCA files are very large (516 MB, 219K procedures). Full
        flattening produces 2.88M rows which causes MemoryError.
        This parser limits payer data to MAX_PAYERS_PER_CHARGE per
        charge to reduce memory while keeping all cash/self-pay prices.
    
    Call by Reference:
        _build_row() creates a new dictionary each time (call by value).
        The returned DataFrame is the original object (call by reference).
    """
    
    MAX_PAYERS_PER_CHARGE: int = 3
    
    def __init__(self) -> None:
        """Initialize with HCA Houston hospital info."""
        super().__init__(
            hospital_name="HCA Houston Healthcare",
            hospital_source="hca_houston"
        )
    
    def parse(self, filepath: str) -> pd.DataFrame:
        """
        Parse HCA Houston JSON into standard PriceScope format.
        
        Handles double-nested structure where payer info is inside
        payers_information within each standard_charge.
        
        Args:
            filepath: Path to the HCA Houston JSON file
            
        Returns:
            DataFrame with standardized pricing columns
        """
        print(f"Loading HCA Houston JSON (large file - this will take a few minutes)...")
        start_time: float = time.time()
        
        with open(filepath, 'r', encoding='utf-8-sig') as f:
            data: dict = json.load(f)
        
        file_hospital_name: str = data.get('hospital_name', self.hospital_name)
        self.hospital_name = file_hospital_name
        
        items: list = data.get('standard_charge_information', [])
        print(f"Found {len(items):,} procedures. Extracting pricing data...")
        
        rows: list = self._flatten_items(items)
        
        df: pd.DataFrame = pd.DataFrame(rows)
        df = self.clean_prices(df)
        df = self.add_hospital_info(df)
        
        self.load_time = time.time() - start_time
        self.report_stats(df)
        
        return df
    
    def _flatten_items(self, items: list) -> list:
        """
        Flatten double-nested JSON into a list of dictionaries.
        
        For each procedure:
            1. Extract cash/self-pay prices (always kept)
            2. Extract payer-specific prices (limited to
               MAX_PAYERS_PER_CHARGE to prevent MemoryError)
        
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
            
            for charge in charges:
                gross: float = charge.get('gross_charge')
                cash: float = charge.get('discounted_cash')
                setting: str = charge.get('setting', '')
                minimum: float = charge.get('minimum')
                maximum: float = charge.get('maximum')
                billing_class: str = charge.get('billing_class', '')
                
                if gross or cash:
                    row: dict = self._build_row(
                        description, code_1, code_1_type,
                        gross, cash, None, None, None,
                        billing_class, setting, minimum, maximum
                    )
                    rows.append(row)
                
                payers: list = charge.get('payers_information', [])
                for payer in payers[:self.MAX_PAYERS_PER_CHARGE]:
                    row: dict = self._build_row(
                        description, code_1, code_1_type,
                        gross, cash,
                        payer.get('standard_charge_dollar'),
                        payer.get('payer_name'),
                        payer.get('plan_name'),
                        billing_class, setting, minimum, maximum
                    )
                    rows.append(row)
        
        return rows
    
    def _build_row(
        self,
        description: str,
        code_1: str,
        code_1_type: str,
        gross: float,
        cash: float,
        negotiated: float,
        payer_name: str,
        plan_name: str,
        billing_class: str,
        setting: str,
        minimum: float,
        maximum: float
    ) -> dict:
        """
        Build a single standardized row dictionary.
        
        Creates a new dictionary each time (call by value behavior)
        to prevent reference issues where multiple rows point to
        the same dictionary object.
        
        Args:
            description: Procedure name
            code_1: Primary procedure code
            code_1_type: Code type (CPT, HCPCS, etc.)
            gross: Gross/list charge
            cash: Discounted cash price
            negotiated: Negotiated payer rate
            payer_name: Insurance company name
            plan_name: Insurance plan name
            billing_class: Professional or facility
            setting: Inpatient or outpatient
            minimum: Minimum charge
            maximum: Maximum charge
            
        Returns:
            New dictionary with standardized column names
        """
        return {
            'description': description,
            'code|1': code_1,
            'code|1|type': code_1_type,
            'standard_charge|gross': gross,
            'standard_charge|discounted_cash': cash,
            'standard_charge|negotiated_dollar': negotiated,
            'payer_name': payer_name,
            'plan_name': plan_name,
            'billing_class': billing_class,
            'setting': setting,
            'standard_charge|min': minimum,
            'standard_charge|max': maximum,
        }


def parse_hca_houston(filepath: str) -> pd.DataFrame:
    """
    Convenience function for backward compatibility with compare.py.
    
    Args:
        filepath: Path to the HCA Houston JSON file
        
    Returns:
        DataFrame with standardized pricing columns
    """
    parser: HCAHoustonParser = HCAHoustonParser()
    return parser.parse(filepath)


if __name__ == "__main__":
    import os
    json_files = [f for f in os.listdir("..") if 'hca' in f.lower() and f.endswith('.json')]
    if json_files:
        df = parse_hca_houston("../" + json_files[0])
        print("Sample data:")
        print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))