import json
import os

json_files = [f for f in os.listdir(".") if 'hca' in f.lower() or '1619857' in f]
print("HCA files found:")
for f in json_files:
    size_mb = os.path.getsize(f) / (1024 * 1024)
    print(f"  {f} ({size_mb:.1f} MB)")

filename = json_files[0]
print(f"\nOpening: {filename}")
print("Loading...\n")

with open(filename, 'r', encoding='utf-8-sig') as f:
    data = json.load(f)

print(f"Type: {type(data)}")

if isinstance(data, dict):
    print(f"Top-level keys: {list(data.keys())}\n")
    
    for key in data.keys():
        value = data[key]
        if isinstance(value, list):
            print(f"'{key}': list with {len(value)} items")
            if len(value) > 0 and isinstance(value[0], dict):
                print(f"  First item keys: {list(value[0].keys())}")
                print(f"  Preview: {json.dumps(value[0], indent=2)[:800]}")
        elif isinstance(value, str):
            print(f"'{key}': \"{value[:100]}\"")
        else:
            print(f"'{key}': {str(value)[:100]}")
        print()