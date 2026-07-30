import sqlite3
import pandas as pd
import time
import os


class PriceScopeDB:
    """
    SQLite database manager for PriceScope.
    
    Stores all hospital pricing data in a single SQLite file (pricescope.db).
    Parse once with load_data.py, then query instantly with compare.py.
    
    Before SQLite: Load 2.3 GB into RAM every time (15+ seconds)
    After SQLite:  Query from disk instantly (under 1 second)
    
    Attributes:
        db_path: Path to the SQLite database file
        conn: Active database connection (call by reference — shared connection)
    """
    
    def __init__(self, db_path: str = "pricescope.db") -> None:
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file. Created if it doesn't exist.
        """
        self.db_path: str = db_path
        self.conn: sqlite3.Connection = sqlite3.connect(db_path)
        self.conn.execute("PRAGMA journal_mode=WAL")  # Better performance
    
    def create_tables(self) -> None:
        """
        Create the database tables if they don't exist.
        
        Tables:
            hospitals — one row per hospital
            prices — all pricing data from all hospitals
        """
        cursor: sqlite3.Cursor = self.conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS hospitals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                source TEXT NOT NULL UNIQUE,
                file_format TEXT,
                row_count INTEGER,
                procedure_count INTEGER,
                memory_mb REAL,
                load_time_seconds REAL,
                loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hospital_source TEXT NOT NULL,
                description TEXT,
                code_1 TEXT,
                code_1_type TEXT,
                billing_class TEXT,
                setting TEXT,
                gross_charge REAL,
                discounted_cash REAL,
                negotiated_dollar REAL,
                payer_name TEXT,
                plan_name TEXT,
                min_charge REAL,
                max_charge REAL
            )
        """)
        
        # Create indexes for fast searching
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_prices_description 
            ON prices(description)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_prices_hospital 
            ON prices(hospital_source)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_prices_payer 
            ON prices(payer_name)
        """)
        
        self.conn.commit()
        print("Database tables created successfully.")
    
    def clear_hospital(self, hospital_source: str) -> None:
        """
        Remove all data for a specific hospital before reloading.
        
        Args:
            hospital_source: The hospital identifier to clear
        """
        cursor: sqlite3.Cursor = self.conn.cursor()
        cursor.execute("DELETE FROM prices WHERE hospital_source = ?", (hospital_source,))
        cursor.execute("DELETE FROM hospitals WHERE source = ?", (hospital_source,))
        self.conn.commit()
    
    def load_hospital(self, df: pd.DataFrame, parser) -> None:
        """
        Load a parsed hospital DataFrame into the database.
        
        This is the key function — takes the output of any parser
        and stores it in SQLite. The DataFrame is read but not 
        modified (read-only use of call by reference).
        
        Args:
            df: Parsed hospital DataFrame (call by reference — not modified)
            parser: The parser object (has stats like load_time, memory_mb)
        """
        hospital_source: str = parser.hospital_source
        
        # Clear old data for this hospital
        self.clear_hospital(hospital_source)
        
        # Rename columns to match database schema
        db_df: pd.DataFrame = df.rename(columns={
            'code|1': 'code_1',
            'code|1|type': 'code_1_type',
            'standard_charge|gross': 'gross_charge',
            'standard_charge|discounted_cash': 'discounted_cash',
            'standard_charge|negotiated_dollar': 'negotiated_dollar',
            'standard_charge|min': 'min_charge',
            'standard_charge|max': 'max_charge',
        })
        
        # Select only the columns we need
        keep_cols: list = [
            'hospital_source', 'description', 'code_1', 'code_1_type',
            'billing_class', 'setting', 'gross_charge', 'discounted_cash',
            'negotiated_dollar', 'payer_name', 'plan_name', 'min_charge', 'max_charge'
        ]
        existing_cols: list = [c for c in keep_cols if c in db_df.columns]
        db_df = db_df[existing_cols]
        
        # Write to database in chunks for speed
        print(f"  Writing {len(db_df):,} rows to database...")
        start_time: float = time.time()

        db_df.to_sql('prices', self.conn, if_exists='append', index=False)
        
        write_time: float = time.time() - start_time
        print(f"  Written in {write_time:.2f} seconds")
        
        # Record hospital info
        cursor: sqlite3.Cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO hospitals (name, source, file_format, 
                row_count, procedure_count, memory_mb, load_time_seconds)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            parser.hospital_name,
            parser.hospital_source,
            'csv' if 'csv' in str(type(parser).__name__).lower() or 
                     parser.hospital_source in ['memorial_hermann', 'texas_childrens'] 
                  else 'json',
            parser.row_count,
            parser.procedure_count,
            parser.memory_mb,
            parser.load_time
        ))
        self.conn.commit()
    
    def search_procedures(self, search_term: str) -> pd.DataFrame:
        """
        Search for procedures across all hospitals.
        
        Uses SQL LIKE for pattern matching. Returns cash prices only
        (where payer_name is NULL).
        
        Args:
            search_term: Procedure name to search (supports % wildcards)
            
        Returns:
            DataFrame with matching procedures sorted by cash price
        """
        # Convert regex-style search to SQL LIKE pattern
        sql_pattern: str = search_term.replace(".*", "%").replace("*", "%")
        sql_pattern = f"%{sql_pattern}%"
        
        query: str = """
            SELECT 
                h.name as hospital,
                p.description as procedure,
                p.gross_charge as list_price,
                p.discounted_cash as cash_price
            FROM prices p
            JOIN hospitals h ON p.hospital_source = h.source
            WHERE p.description LIKE ?
              AND p.payer_name IS NULL
              AND p.discounted_cash > 0
            GROUP BY h.name, p.description, p.discounted_cash
            ORDER BY p.discounted_cash ASC
        """
        
        df: pd.DataFrame = pd.read_sql(query, self.conn, params=[sql_pattern])
        return df
    
    def get_stats(self) -> pd.DataFrame:
        """
        Get summary statistics for all loaded hospitals.
        
        Returns:
            DataFrame with hospital stats (name, rows, procedures, etc.)
        """
        query: str = """
            SELECT name, source, file_format, row_count, 
                   procedure_count, memory_mb, load_time_seconds,
                   loaded_at
            FROM hospitals
            ORDER BY name
        """
        return pd.read_sql(query, self.conn)
    
    def get_total_rows(self) -> int:
        """
        Get total number of rows across all hospitals.
        
        Returns:
            Total row count
        """
        cursor: sqlite3.Cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM prices")
        result: tuple = cursor.fetchone()
        return result[0]
    
    def get_hospital_count(self) -> int:
        """
        Get number of hospitals in the database.
        
        Returns:
            Hospital count
        """
        cursor: sqlite3.Cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM hospitals")
        result: tuple = cursor.fetchone()
        return result[0]
    
    def close(self) -> None:
        """Close the database connection."""
        self.conn.close()
    
    def db_size_mb(self) -> float:
        """
        Get the database file size in megabytes.
        
        Returns:
            File size in MB
        """
        if os.path.exists(self.db_path):
            return os.path.getsize(self.db_path) / (1024 * 1024)
        return 0.0