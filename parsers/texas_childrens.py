import pandas as pd

def parse_texas_childrens(filepath):
    """Parse Texas Children's Hospital CSV into standard PriceScope format."""
    
    print("Loading Texas Children's CSV (this is a large file, please wait)...")
    
    df = pd.read_csv(filepath, skiprows=2, on_bad_lines='skip', low_memory=False)
    
    price_cols = ['standard_charge|gross', 'standard_charge|discounted_cash',
                  'standard_charge|negotiated_dollar', 'standard_charge|min',
                  'standard_charge|max']
    for col in price_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    df['hospital_name'] = "Texas Children's Hospital"
    df['hospital_source'] = 'texas_childrens'
    
    print(f"Loaded {len(df):,} rows from Texas Children's")
    print(f"Unique procedures: {df['description'].nunique():,}")
    
    return df

if __name__ == "__main__":
    import os
    csv_files = [f for f in os.listdir("..") if 'texas' in f.lower() and f.endswith('.csv')]
    if csv_files:
        df = parse_texas_childrens("../" + csv_files[0])
        print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))