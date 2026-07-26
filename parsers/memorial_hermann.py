import pandas as pd

def parse_memorial_hermann(filepath):
    """Parse Memorial Hermann CSV into standard PriceScope format."""
    
    df = pd.read_csv(filepath, skiprows=2, on_bad_lines='skip', low_memory=False)
    
    price_cols = ['standard_charge|gross', 'standard_charge|discounted_cash',
                  'standard_charge|negotiated_dollar', 'standard_charge|min', 
                  'standard_charge|max']
    for col in price_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    df['hospital_name'] = 'Memorial Hermann Texas Medical Center'
    df['hospital_source'] = 'memorial_hermann'
    
    print(f"Loaded {len(df):,} rows from Memorial Hermann")
    print(f"Unique procedures: {df['description'].nunique():,}")
    
    return df

if __name__ == "__main__":
    df = parse_memorial_hermann("741152597_memorial-hermann-texas-medical-center_standardcharges.csv")
    print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))