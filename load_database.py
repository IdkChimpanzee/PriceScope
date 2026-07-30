"""
PriceScope — Database Loader

Run this script ONCE to parse all hospital files and store them
in SQLite. After this, compare_db.py queries the database instantly
instead of reloading 2.3 GB of files every time.

Usage:
    python load_database.py

This creates pricescope.db in the current folder.
"""

import time
from database.db import PriceScopeDB
from parsers.memorial_hermann import MemorialHermannParser
from parsers.houston_methodist import HoustonMethodistParser
from parsers.texas_childrens import TexasChildrensParser
from parsers.hca_houston import HCAHoustonParser


def main() -> None:
    """Parse all hospital files and load into SQLite database."""
    
    print("=" * 65)
    print("  PRICESCOPE — Loading Hospital Data into Database")
    print("=" * 65)
    
    total_start: float = time.time()
    
    # Initialize database
    db: PriceScopeDB = PriceScopeDB("pricescope.db")
    db.create_tables()
    
    # Define all hospitals to load
    hospitals: list = [
        {
            "parser": MemorialHermannParser(),
            "filepath": "741152597_memorial-hermann-texas-medical-center_standardcharges.csv"
        },
        {
            "parser": HoustonMethodistParser(
                hospital_name="Houston Methodist Main",
                hospital_source="houston_methodist_main"
            ),
            "filepath": "74110155_the-methodist-hospital_standardcharges.json"
        },
        {
            "parser": HoustonMethodistParser(
                hospital_name="Houston Methodist Cypress",
                hospital_source="houston_methodist_cypress"
            ),
            "filepath": "760545192_houston-methodist-cypress-hospital_standardcharges.json"
        },
        {
            "parser": TexasChildrensParser(),
            "filepath": "741100555_texas-childrens-hospital-the-woodlands_standardcharges.csv"
        },
        {
            "parser": HCAHoustonParser(),
            "filepath": "62-1619857_HCA-Houston-Healthcare-North-Cypress_standardcharges.json"
        },
    ]
    
    # Parse and load each hospital
    loaded_count: int = 0
    
    for hospital in hospitals:
        parser = hospital["parser"]
        filepath: str = hospital["filepath"]
        
        print(f"\n{'─' * 65}")
        
        try:
            df = parser.parse(filepath)
            db.load_hospital(df, parser)
            loaded_count += 1
            
            # Free memory after loading into database
            del df
            
        except FileNotFoundError:
            print(f"  WARNING: File not found: {filepath}")
            print(f"  Skipping {parser.hospital_name}")
        except Exception as e:
            print(f"  ERROR loading {parser.hospital_name}: {e}")
    
    # Print summary
    total_time: float = time.time() - total_start
    
    print(f"\n{'=' * 65}")
    print(f"  DATABASE LOADING COMPLETE")
    print(f"{'=' * 65}")
    print(f"\n  Hospitals loaded:  {loaded_count}")
    print(f"  Total rows:        {db.get_total_rows():,}")
    print(f"  Database size:     {db.db_size_mb():.1f} MB")
    print(f"  Total time:        {total_time:.1f} seconds")
    print(f"\n  Database saved as: pricescope.db")
    print(f"\n  Now run: python compare_db.py")
    print(f"{'=' * 65}")
    
    db.close()


if __name__ == "__main__":
    main()