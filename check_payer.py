import sqlite3

c = sqlite3.connect('pricescope.db').cursor()

c.execute("""
    SELECT payer_name, gross_charge, negotiated_dollar, discounted_cash, description
    FROM prices 
    WHERE description LIKE '%MRI%' 
    AND description LIKE '%BRAIN%' 
    AND payer_name = 'Cigna'
    LIMIT 5
""")

for r in c.fetchall():
    print(r)