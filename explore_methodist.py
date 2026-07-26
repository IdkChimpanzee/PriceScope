import json
import os

# Find the JSON file
json_files = [f for f in os.listdir(".") if f.endswith(".json")]
print("JSON files found:")
for f in json_files:
    size_mb = os.path.getsize(f) / (1024 * 1024)
    print(f"  {f} ({size_mb:.1f} MB)")

if not json_files:
    print("No JSON files found! Make sure the Houston Methodist file is in this folder.")
    exit()

filename = json_files[0]
print(f"\nOpening: {filename}")
print("This might take a minute for large files...\n")

# Load the JSON
with open(filename, 'r', encoding='utf-8-sig') as f:
    data = json.load(f)

# Explore the structure
print(f"Type: {type(data)}")

if isinstance(data, dict):
    print(f"Top-level keys: {list(data.keys())}\n")
    
    for key in data.keys():
        value = data[key]
        if isinstance(value, list):
            print(f"'{key}': list with {len(value)} items")
            if len(value) > 0:
                print(f"  First item type: {type(value[0])}")
                if isinstance(value[0], dict):
                    print(f"  First item keys: {list(value[0].keys())}")
                    print(f"\n  First item preview:")
                    print(json.dumps(value[0], indent=2)[:1000])
        elif isinstance(value, str):
            print(f"'{key}': \"{value[:100]}\"")
        else:
            print(f"'{key}': {type(value)} = {str(value)[:100]}")
        print()

elif isinstance(data, list):
    print(f"List with {len(data)} items")
    if len(data) > 0:
        print(f"First item type: {type(data[0])}")
        if isinstance(data[0], dict):
            print(f"First item keys: {list(data[0].keys())}")
            print(f"\nFirst item preview:")
            print(json.dumps(data[0], indent=2)[:1000])