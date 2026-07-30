"""
PriceScope — Database-Powered Comparison Engine

Queries the SQLite database instead of parsing raw files.
Run load_database.py first to populate the database.

Usage:
    python compare_db.py
"""

import time
from database.db import PriceScopeDB


def compare_prices(db: PriceScopeDB, search_term: str) -> None:
    """
    Compare prices for a procedure across all hospitals using SQLite.
    
    Queries the database instead of loading files into memory.
    Much faster than the old compare.py approach.
    
    Args:
        db: PriceScopeDB instance (call by reference — shared connection)
        search_term: Procedure to search for (supports wildcards)
    """
    print(f"\n{'='*65}")
    print(f"  PRICESCOPE — Price Comparison: {search_term}")
    print(f"{'='*65}\n")
    
    start_time: float = time.time()
    
    results = db.search_procedures(search_term)
    
    query_time: float = time.time() - start_time
    
    if len(results) == 0:
        print("  No results found.\n")
        return
    
    print(f"  {'Hospital':<40} {'Procedure':<35} {'List':>10} {'Cash':>10}")
    print(f"  {'-'*40} {'-'*35} {'-'*10} {'-'*10}")
    
    for _, row in results.iterrows():
        hospital: str = str(row['hospital'])[:39]
        procedure: str = str(row['procedure'])[:34]
        list_price: float = row['list_price'] if row['list_price'] else 0
        cash_price: float = row['cash_price'] if row['cash_price'] else 0
        print(f"  {hospital:<40} {procedure:<35} ${list_price:>8,.0f} ${cash_price:>8,.0f}")
    
    if len(results) > 1:
        cheapest: float = results['cash_price'].min()
        expensive: float = results['cash_price'].max()
        if cheapest > 0:
            print(f"\n  Cheapest: ${cheapest:,.0f}  |  Most expensive: ${expensive:,.0f}  |  Difference: {expensive/cheapest:.1f}x")
    
    print(f"  Query time: {query_time*1000:.0f}ms")
    print()


def main() -> None:
    """Run price comparisons using the database."""
    
    db: PriceScopeDB = PriceScopeDB("pricescope.db")
    
    # Show database stats
    hospital_count: int = db.get_hospital_count()
    total_rows: int = db.get_total_rows()
    
    if hospital_count == 0:
        print("Database is empty! Run load_database.py first.")
        return
    
    print(f"PriceScope Database: {hospital_count} hospitals, {total_rows:,} rows, {db.db_size_mb():.1f} MB")
    print()
    
    # Show hospital details
    stats = db.get_stats()
    for _, row in stats.iterrows():
        print(f"  {row['name']:<45} {row['row_count']:>10,} rows")
    
    # Run comparisons
    compare_prices(db, "MRI.*CHEST.*WO")
    compare_prices(db, "MRI.*BRAIN")
    compare_prices(db, "CT.*ABDOMEN")
    compare_prices(db, "X-RAY.*CHEST")
    
    db.close()


if __name__ == "__main__":
    main()