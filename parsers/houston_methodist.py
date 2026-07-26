import json
import pandas as pd

def parse_houston_methodist(filepath):
    """Parse Houston Methodist JSON into standard PriceScope format."""
    
    print("Loading Houston Methodist JSON (this may take a minute)...")
    
    with open(filepath, 'r', encoding='utf-8-sig') as f:
        data = json.load(f)
    
    hospital_name = data.get('hospital_name', 'Houston Methodist')
    items = data.get('standard_charge_information', [])
    
    print(f"Found {len(items):,} procedures. Flattening nested data...")
    
    rows = []
    
    for item in items:
        description = item.get('description', '')
        
        # Get procedure codes
        codes = item.get('code_information', [])
        code_1 = codes[0].get('code', '') if codes else ''
        code_1_type = codes[0].get('type', '') if codes else ''
        
        # Each procedure has a list of charges (cash, different insurers, etc.)
        charges = item.get('standard_charges', [])
        
        if not charges:
            continue
        
        for charge in charges:
            row = {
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
    
    df = pd.DataFrame(rows)
    
    # Convert price columns to numbers
    price_cols = ['standard_charge|gross', 'standard_charge|discounted_cash',
                  'standard_charge|negotiated_dollar', 'standard_charge|min',
                  'standard_charge|max']
    for col in price_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    df['hospital_name'] = hospital_name
    df['hospital_source'] = 'houston_methodist'
    
    print(f"Loaded {len(df):,} rows from Houston Methodist")
    print(f"Unique procedures: {df['description'].nunique():,}")
    
    return df

if __name__ == "__main__":
    df = parse_houston_methodist("74110155_the-methodist-hospital_standardcharges.json")
    print(f"\nSample data:")
    print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))