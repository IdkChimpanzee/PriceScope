import json
import pandas as pd

def parse_hca_houston(filepath):
    """Parse HCA Houston Healthcare JSON into standard PriceScope format."""
    
    print("Loading HCA Houston JSON (large file - this will take a few minutes)...")
    
    with open(filepath, 'r', encoding='utf-8-sig') as f:
        data = json.load(f)
    
    hospital_name = data.get('hospital_name', 'HCA Houston Healthcare')
    items = data.get('standard_charge_information', [])
    
    print(f"Found {len(items):,} procedures. Extracting pricing data...")
    
    rows = []
    
    for item in items:
        description = item.get('description', '')
        
        codes = item.get('code_information', [])
        code_1 = codes[0].get('code', '') if codes else ''
        code_1_type = codes[0].get('type', '') if codes else ''
        
        charges = item.get('standard_charges', [])
        
        for charge in charges:
            gross = charge.get('gross_charge')
            cash = charge.get('discounted_cash')
            setting = charge.get('setting', '')
            minimum = charge.get('minimum')
            maximum = charge.get('maximum')
            
            # Cash/self-pay row (no payer)
            if gross or cash:
                row = {
                    'description': description,
                    'code|1': code_1,
                    'code|1|type': code_1_type,
                    'standard_charge|gross': gross,
                    'standard_charge|discounted_cash': cash,
                    'standard_charge|negotiated_dollar': None,
                    'payer_name': None,
                    'plan_name': None,
                    'billing_class': charge.get('billing_class', ''),
                    'setting': setting,
                    'standard_charge|min': minimum,
                    'standard_charge|max': maximum,
                }
                rows.append(row)
            
            # Keep only top payers to save memory
            payers = charge.get('payers_information', [])
            for payer in payers[:3]:  # Limit to first 3 payers per charge
                row = {
                    'description': description,
                    'code|1': code_1,
                    'code|1|type': code_1_type,
                    'standard_charge|gross': gross,
                    'standard_charge|discounted_cash': cash,
                    'standard_charge|negotiated_dollar': payer.get('standard_charge_dollar'),
                    'payer_name': payer.get('payer_name'),
                    'plan_name': payer.get('plan_name'),
                    'billing_class': charge.get('billing_class', ''),
                    'setting': setting,
                    'standard_charge|min': minimum,
                    'standard_charge|max': maximum,
                }
                rows.append(row)
    
    df = pd.DataFrame(rows)
    
    price_cols = ['standard_charge|gross', 'standard_charge|discounted_cash',
                  'standard_charge|negotiated_dollar', 'standard_charge|min',
                  'standard_charge|max']
    for col in price_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    df['hospital_name'] = hospital_name
    df['hospital_source'] = 'hca_houston'
    
    print(f"Loaded {len(df):,} rows from {hospital_name}")
    print(f"Unique procedures: {df['description'].nunique():,}")
    
    return df

if __name__ == "__main__":
    import os
    json_files = [f for f in os.listdir("..") if 'hca' in f.lower() and f.endswith('.json')]
    if json_files:
        df = parse_hca_houston("../" + json_files[0])
        print(df[['description', 'standard_charge|gross', 'standard_charge|discounted_cash']].head(10))