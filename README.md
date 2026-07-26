# PriceScope

**Hospital Price Transparency Engine for Greater Houston**

Every US hospital is required by law to publish their prices. But the data is a mess: different formats, different names for the same procedures, and different file types. PriceScope collects this data, cleans it up, and lets patients compare procedure costs across hospitals in a clean, transparent way.

Think of it as **Google Flights for hospital procedures.**

## What I've Found So Far

- Memorial Hermann TMC has **131,481** pricing rows covering **16,367** unique procedures
- The same brain MRI at one hospital ranges from **$227 to $2,417** — a **10.7x price difference**
- The average discount from list price is **68%**. Most published prices are completely different
- **43 different insurance companies** have negotiated wildly different rates for identical procedures

## Tech Stack

- Python 3.9+
- pandas (data processing)
- SQLite (database — coming soon)
- Streamlit (web app — coming soon)

## How to Run

```bash
pip install pandas
python compare.py
```

## Data Sources

All data is publicly available under the CMS Hospital Price Transparency mandate (effective January 2021). No patient health information (PHI) is collected or processed.

## Author

Built by Soupayan Vashisht — a high school student in Houston, TX who believes patients deserve to know what healthcare costs before they walk in the door.