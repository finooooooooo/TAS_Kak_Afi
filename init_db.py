import psycopg2
from werkzeug.security import generate_password_hash
from db import get_db_connection, get_db_cursor, DB_CONFIG

# Seed Data
USERS = [
    ('admin', 'admin123', 'admin'),
    ('cashier', 'cashier123', 'cashier')
]

PRODUCTS = [
    ('Nasi Goreng Special', 25000, 'Food', 'https://placehold.co/600x400?text=No+Image', True, 50),
    ('Es Teh Manis', 5000, 'Beverage', 'https://placehold.co/600x400?text=No+Image', False, 0),
    ('Ayam Bakar Madu', 35000, 'Food', 'https://placehold.co/600x400?text=No+Image', True, 30),
    ('Kopi Susu Gula Aren', 18000, 'Beverage', 'https://placehold.co/600x400?text=No+Image', True, 100),
    ('Mie Goreng Seafood', 28000, 'Food', 'https://placehold.co/600x400?text=No+Image', False, 0)
]

def init_db():
    try:
        conn = get_db_connection()
        conn.autocommit = False # Use explicit transaction
        cur = get_db_cursor(conn)

        # Read schema
        with open('schema.sql', 'r') as f:
            schema_sql = f.read()

        # Execute schema (Drop tables first for clean slate if needed, but schema uses IF NOT EXISTS)
        # However, for a reboot/init, we might want to clean up.
        # But `init_db.py` usually implies setting up if missing or resetting.
        # Given "PROJECT REBOOT", let's drop tables to ensure fresh start.
        cur.execute("DROP TABLE IF EXISTS order_items CASCADE;")
        cur.execute("DROP TABLE IF EXISTS orders CASCADE;")
        cur.execute("DROP TABLE IF EXISTS products CASCADE;")
        cur.execute("DROP TABLE IF EXISTS users CASCADE;")

        cur.execute(schema_sql)
        print("Schema initialized.")

        # Seed Users
        print("Seeding users...")
        for username, password, role in USERS:
            pwhash = generate_password_hash(password)
            cur.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                (username, pwhash, role)
            )

        # Seed Products
        print("Seeding products...")
        for name, price, category, img, managed, stock in PRODUCTS:
            cur.execute(
                "INSERT INTO products (name, price, category, image_url, is_inventory_managed, stock) VALUES (%s, %s, %s, %s, %s, %s)",
                (name, price, category, img, managed, stock)
            )

        conn.commit()
        print("Database initialized and seeded successfully.")

    except Exception as e:
        if 'conn' in locals() and conn:
            conn.rollback()
        print(f"Error initializing database: {e}")
    finally:
        if 'cur' in locals() and cur:
            cur.close()
        if 'conn' in locals() and conn:
            conn.close()

if __name__ == '__main__':
    init_db()
