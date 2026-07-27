import pandas as pd
from parsers.memorial_hermann import parse_memorial_hermann
from parsers.houston_methodist import parse_houston_methodist
from parsers.texas_childrens import parse_texas_childrens
from parsers.hca_houston import parse_hca_houston

def compare_prices(hospitals, search_term):
    """Compare prices for a procedure across all hospitals."""
    
    print(f"\n{'='*65}")
    print(f"  PRICESCOPE — Price Comparison: {search_term}")
    print(f"{'='*65}\n")
    
    results = []
    
    for name, df in hospitals.items():
        matches = df[df['description'].str.contains(search_term, case=False, na=False)]
        cash = matches[matches['payer_name'].isna() & (matches['standard_charge|discounted_cash'] > 0)]
        cash_unique = cash.drop_duplicates(subset=['description'])
        
        for _, row in cash_unique.iterrows():
            results.append({
                'hospital': name,
                'procedure': row['description'],
                'list_price': row['standard_charge|gross'],
                'cash_price': row['standard_charge|discounted_cash']
            })
    
    if not results:
        print("  No results found.\n")
        return
    
    results_df = pd.DataFrame(results).sort_values('cash_price')
    
    print(f"  {'Hospital':<40} {'Procedure':<35} {'List':>10} {'Cash':>10}")
    print(f"  {'-'*40} {'-'*35} {'-'*10} {'-'*10}")
    
    for _, row in results_df.iterrows():
        print(f"  {row['hospital']:<40} {row['procedure'][:34]:<35} ${row['list_price']:>8,.0f} ${row['cash_price']:>8,.0f}")
    
    if len(results_df) > 1:
        cheapest = results_df['cash_price'].min()
        expensive = results_df['cash_price'].max()
        if cheapest > 0:
            print(f"\n  Cheapest: ${cheapest:,.0f}  |  Most expensive: ${expensive:,.0f}  |  Difference: {expensive/cheapest:.1f}x")
    
    print()

if __name__ == "__main__":
    print("Loading hospital data...\n")
    
    hospitals = {}
    
    hospitals['Memorial Hermann TMC'] = parse_memorial_hermann(
        "741152597_memorial-hermann-texas-medical-center_standardcharges.csv"
    )
    
    hospitals['Houston Methodist'] = parse_houston_methodist(
        "74110155_the-methodist-hospital_standardcharges.json"
    )

    hospitals['Houston Methodist Cypress'] = parse_houston_methodist(
        "760545192_houston-methodist-cypress-hospital_standardcharges.json"
    )

    hospitals["Texas Children's"] = parse_texas_childrens(
        "741100555_texas-childrens-hospital-the-woodlands_standardcharges.csv"
    )
    
    hospitals['HCA Houston Cypress'] = parse_hca_houston(
        "62-1619857_HCA-Houston-Healthcare-North-Cypress_standardcharges.json"
    )
    
    print(f"\nLoaded {len(hospitals)} hospital(s)\n")
    
    compare_prices(hospitals, "MRI.*CHEST.*WO")
    compare_prices(hospitals, "MRI.*BRAIN")
    compare_prices(hospitals, "CT.*ABDOMEN")
    compare_prices(hospitals, "X-RAY.*CHEST")