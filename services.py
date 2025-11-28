from db import get_db_connection, get_db_cursor
from psycopg2.extras import RealDictCursor
import math

# Anti-Bug: Tax and Totals calculated as Integers
TAX_RATE = 0.10

class ServiceError(Exception):
    pass

def create_order(transaction_code, items, payment_method):
    """
    Creates an order with atomic transaction.
    items: list of dicts {'product_id': int, 'quantity': int}
    """
    conn = get_db_connection()
    conn.autocommit = False # Start transaction
    cur = get_db_cursor(conn)

    try:
        # 1. Validate Items & Calculate Subtotal
        total_subtotal = 0
        order_items_data = []

        for item in items:
            product_id = item['product_id']
            quantity = item['quantity']

            if quantity <= 0:
                raise ServiceError(f"Invalid quantity for product ID {product_id}")

            # Fetch Product (Locking row for update if inventory managed?)
            # Basic select first, logic check next.
            # Using FOR UPDATE to prevent race conditions on stock
            cur.execute("SELECT * FROM products WHERE id = %s FOR UPDATE", (product_id,))
            product = cur.fetchone()

            if not product:
                raise ServiceError(f"Product ID {product_id} not found")

            # Hybrid Inventory Check
            if product['is_inventory_managed']:
                if product['stock'] < quantity:
                    raise ServiceError(f"Insufficient stock for {product['name']}. Available: {product['stock']}")

                # Deduct Stock
                new_stock = product['stock'] - quantity
                cur.execute("UPDATE products SET stock = %s WHERE id = %s", (new_stock, product_id))

            # Snapshot Price & Calculate Item Subtotal (Integer Math)
            price = int(product['price'])
            item_subtotal = price * quantity
            total_subtotal += item_subtotal

            order_items_data.append({
                'product_name': product['name'],
                'price_snapshot': price,
                'quantity': quantity,
                'subtotal': item_subtotal
            })

        # 2. Calculate Tax and Total (Integer Math)
        # Tax = Subtotal * 0.10. Round to nearest integer.
        # Python's round() rounds to nearest even number for .5 cases.
        # Standard commercial rounding usually rounds up for .5, or strictly follows math rules.
        # Let's use standard integer arithmetic: (subtotal * 10) / 100 ? No, tax rate is 0.10.
        # tax = subtotal / 10.
        # If we need rounding: int(subtotal * 0.10 + 0.5) for standard rounding?
        # User said: "Calculate Tax and Totals as Integers (Rounded) in the backend"

        tax_amount = int(round(total_subtotal * TAX_RATE))
        total_amount = total_subtotal + tax_amount

        # 3. Create Order Record
        cur.execute(
            """
            INSERT INTO orders (transaction_code, total_amount, tax_amount, payment_method, status)
            VALUES (%s, %s, %s, %s, 'paid')
            RETURNING id
            """,
            (transaction_code, total_amount, tax_amount, payment_method)
        )
        order_id = cur.fetchone()['id']

        # 4. Create Order Items Records
        for item_data in order_items_data:
            cur.execute(
                """
                INSERT INTO order_items (order_id, product_name_snapshot, price_snapshot, quantity, subtotal)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    order_id,
                    item_data['product_name'],
                    item_data['price_snapshot'],
                    item_data['quantity'],
                    item_data['subtotal']
                )
            )

        conn.commit()
        return order_id

    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cur.close()
        conn.close()

def get_sales_report_last_7_days():
    """
    Returns daily sales total for the last 7 days.
    """
    conn = get_db_connection()
    cur = get_db_cursor(conn)
    try:
        query = """
        SELECT
            TO_CHAR(created_at, 'YYYY-MM-DD') as date,
            SUM(total_amount) as total
        FROM orders
        WHERE created_at >= CURRENT_DATE - INTERVAL '7 days'
        AND status = 'paid'
        GROUP BY date
        ORDER BY date ASC
        """
        cur.execute(query)
        results = cur.fetchall()
        return results
    finally:
        cur.close()
        conn.close()

def get_top_products():
    """
    Returns top 5 selling products.
    """
    conn = get_db_connection()
    cur = get_db_cursor(conn)
    try:
        query = """
        SELECT
            product_name_snapshot as name,
            SUM(quantity) as sold
        FROM order_items
        JOIN orders ON orders.id = order_items.order_id
        WHERE orders.status = 'paid'
        GROUP BY name
        ORDER BY sold DESC
        LIMIT 5
        """
        cur.execute(query)
        results = cur.fetchall()
        return results
    finally:
        cur.close()
        conn.close()

def void_transaction(order_id):
    """
    Voids a transaction and restores inventory for managed products.
    """
    conn = get_db_connection()
    conn.autocommit = False
    cur = get_db_cursor(conn)

    try:
        # Check order status
        cur.execute("SELECT status FROM orders WHERE id = %s FOR UPDATE", (order_id,))
        order = cur.fetchone()

        if not order:
            raise ServiceError("Order not found")

        if order['status'] == 'void':
            raise ServiceError("Order is already voided")

        # Get items to restore stock
        cur.execute("SELECT * FROM order_items WHERE order_id = %s", (order_id,))
        items = cur.fetchall()

        for item in items:
            # We match by name snapshot. Ideally we should have stored product_id in order_items
            # BUT schema spec only asked for `product_name_snapshot`.
            # Wait, prompt said: `order_items`: ..., `product_name_snapshot`.
            # It did NOT specify `product_id`.
            # However, to restore stock we need to know WHICH product it was.
            # Matching by name is risky if name changed.
            # But adhering to schema strictly: "order_items: id, order_id, product_name_snapshot..."
            # Let's assume name is unique or we do best effort match.
            # OR, did I miss `product_id` in schema requirement?
            # User Prompt: "order_items: id (SERIAL), order_id, product_name_snapshot, price_snapshot, quantity, subtotal."
            # Correct, no product_id.

            # ISSUE: How to restore stock if we don't have product_id?
            # Strategy: Look up product by name. If found and managed, restore.

            cur.execute("SELECT id, is_inventory_managed, stock FROM products WHERE name = %s", (item['product_name_snapshot'],))
            product = cur.fetchone()

            if product and product['is_inventory_managed']:
                new_stock = product['stock'] + item['quantity']
                cur.execute("UPDATE products SET stock = %s WHERE id = %s", (new_stock, product['id']))

        # Update Order Status
        cur.execute("UPDATE orders SET status = 'void' WHERE id = %s", (order_id,))

        conn.commit()
        return True

    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cur.close()
        conn.close()
