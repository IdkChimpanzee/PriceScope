import pandas as pd

filename = "741152597_memorial-hermann-texas-medical-center_standardcharges.csv"
df = pd.read_csv(filename, skiprows=2, on_bad_lines='skip', low_memory=False)

print("=" * 60)
print("  PRICESCOPE - Memorial Hermann Data Analysis")
print("=" * 60)

# 1. How many unique procedures?
unique_procedures = df['description'].nunique()
print(f"\nTotal unique procedures: {unique_procedures}")

# 2. Find the most expensive procedures (cash price)
print("\n\n=== TOP 10 MOST EXPENSIVE PROCEDURES (Cash Price) ===\n")
df['standard_charge|discounted_cash'] = pd.to_numeric(df['standard_charge|discounted_cash'], errors='coerce')
df['standard_charge|gross'] = pd.to_numeric(df['standard_charge|gross'], errors='coerce')

cash_prices = df[df['standard_charge|discounted_cash'] > 0].copy()
cash_prices = cash_prices.drop_duplicates(subset=['description'])
top_expensive = cash_prices.nlargest(10, 'standard_charge|discounted_cash')

for _, row in top_expensive.iterrows():
    desc = row['description'][:60]
    gross = row['standard_charge|gross']
    cash = row['standard_charge|discounted_cash']
    print(f"  {desc}")
    print(f"    List price: ${gross:,.2f}  |  Cash price: ${cash:,.2f}")
    print()

# 3. Find the cheapest procedures
print("\n=== TOP 10 CHEAPEST PROCEDURES (Cash Price) ===\n")
cheapest = cash_prices[cash_prices['standard_charge|discounted_cash'] > 1].nsmallest(10, 'standard_charge|discounted_cash')

for _, row in cheapest.iterrows():
    desc = row['description'][:60]
    cash = row['standard_charge|discounted_cash']
    print(f"  {desc}: ${cash:,.2f}")

# 4. Compare what different insurers pay for the same MRI
print("\n\n=== WHAT DIFFERENT INSURERS PAY FOR A CHEST MRI ===\n")
df['standard_charge|negotiated_dollar'] = pd.to_numeric(df['standard_charge|negotiated_dollar'], errors='coerce')

chest_mri = df[df['description'].str.contains('MRI.*CHEST.*WO', case=False, na=False)]
chest_mri_with_payer = chest_mri[chest_mri['payer_name'].notna() & (chest_mri['standard_charge|negotiated_dollar'] > 0)]

if len(chest_mri_with_payer) > 0:
    for _, row in chest_mri_with_payer.iterrows():
        payer = row['payer_name']
        plan = row['plan_name']
        negotiated = row['standard_charge|negotiated_dollar']
        print(f"  {payer} ({plan}): ${negotiated:,.2f}")
else:
    # Try broader search
    chest_mri_all = df[df['description'].str.contains('CHEST.*MRI|MRI.*CHEST', case=False, na=False)]
    chest_mri_payers = chest_mri_all[chest_mri_all['payer_name'].notna()]
    print(f"  Found {len(chest_mri_payers)} rows with payer data for chest MRI")
    for _, row in chest_mri_payers.head(15).iterrows():
        payer = row['payer_name']
        negotiated = row['standard_charge|negotiated_dollar']
        gross = row['standard_charge|gross']
        print(f"  {payer}: negotiated ${negotiated} vs list ${gross}")

# 5. Summary stats
print("\n\n=== OVERALL PRICE STATISTICS ===\n")
print(f"  Total rows in dataset: {len(df):,}")
print(f"  Unique procedures: {unique_procedures:,}")
print(f"  Unique insurance payers: {df['payer_name'].nunique()}")
print(f"  Average gross charge: ${df['standard_charge|gross'].mean():,.2f}")
print(f"  Average cash price: ${df['standard_charge|discounted_cash'].mean():,.2f}")
print(f"  Average discount from list: {(1 - df['standard_charge|discounted_cash'].mean() / df['standard_charge|gross'].mean()) * 100:.1f}%")

print("\n" + "=" * 60)
print("  This is ONE hospital. PriceScope will compare DOZENS.")
print("=" * 60)