import pandas as pd
import os

# Find the file
csv_files = [f for f in os.listdir(".") if 'texas' in f.lower() and f.endswith('.csv')]
print("Texas Children's files found:")
for f in csv_files:
    size_mb = os.path.getsize(f) / (1024 * 1024)
    print(f"  {f} ({size_mb:.1f} MB)")

filename = csv_files[0]

# Look at raw rows first
print(f"\n=== RAW FILE PREVIEW ===\n")
with open(filename, 'r', encoding='utf-8', errors='replace') as f:
    for i, line in enumerate(f):
        print(f"Row {i}: {line[:200]}")
        if i >= 5:
            break

# Try loading with skiprows=2 (same as Memorial Hermann)
print(f"\n=== TRYING SKIPROWS=2 ===\n")
try:
    df = pd.read_csv(filename, skiprows=2, on_bad_lines='skip', low_memory=False)
    print(f"Rows: {df.shape[0]:,}")
    print(f"Columns: {df.shape[1]}")
    print(f"\nColumn names:")
    for col in df.columns:
        print(f"  - {col}")
    print(f"\nFirst 3 rows:")
    print(df.head(3))
except Exception as e:
    print(f"Error: {e}")