import unittest
from unittest.mock import MagicMock, patch
import services
from decimal import Decimal

class TestServices(unittest.TestCase):

    @patch('services.get_db_connection')
    def test_create_order_atomic_logic(self, mock_connect):
        # Setup Mocks
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        # Mock Product Fetch (id=1, price=10000, managed=True, stock=10)
        # Mock Product Fetch (id=2, price=5000, managed=False)
        def side_effect(query, params=None):
            if "SELECT * FROM products" in query:
                pid = params[0]
                if pid == 1:
                    return {'id': 1, 'name': 'P1', 'price': Decimal(10000), 'is_inventory_managed': True, 'stock': 10}
                elif pid == 2:
                    return {'id': 2, 'name': 'P2', 'price': Decimal(5000), 'is_inventory_managed': False, 'stock': 0}
            if "INSERT INTO orders" in query:
                return {'id': 123}
            return None

        mock_cur.execute.side_effect = None # We will inspect calls, but for fetchone we need return values
        mock_cur.fetchone.side_effect = [
            {'id': 1, 'name': 'P1', 'price': Decimal(10000), 'is_inventory_managed': True, 'stock': 10}, # Product 1
            {'id': 2, 'name': 'P2', 'price': Decimal(5000), 'is_inventory_managed': False, 'stock': 0}, # Product 2
            {'id': 123} # Return ID for order insert
        ]

        # Input Data
        items = [
            {'product_id': 1, 'quantity': 2},
            {'product_id': 2, 'quantity': 1}
        ]

        # Execute
        order_id = services.create_order('TX-001', items, 'cash')

        # Verification

        # 1. Check Inventory Deduction for P1
        # P1 stock was 10, bought 2 -> New stock 8.
        # Check if UPDATE was called with correct params
        update_calls = [c for c in mock_cur.execute.call_args_list if "UPDATE products" in str(c)]
        self.assertEqual(len(update_calls), 1)
        self.assertEqual(update_calls[0][0][1], (8, 1)) # (new_stock, product_id)

        # 2. Check Math
        # Item 1: 10000 * 2 = 20000
        # Item 2: 5000 * 1 = 5000
        # Subtotal: 25000
        # Tax: 25000 * 0.10 = 2500
        # Total: 27500

        # Check Order Insert
        insert_order_call = [c for c in mock_cur.execute.call_args_list if "INSERT INTO orders" in str(c)][0]
        params = insert_order_call[0][1]
        # Params: (transaction_code, total_amount, tax_amount, payment_method)
        self.assertEqual(params[1], 27500) # Total
        self.assertEqual(params[2], 2500)  # Tax
        self.assertIsInstance(params[1], int) # Ensure Integer
        self.assertIsInstance(params[2], int) # Ensure Integer

        # 3. Check Atomic Commit
        mock_conn.commit.assert_called_once()

        # 4. Check %s usage
        for call in mock_cur.execute.call_args_list:
            sql = call[0][0]
            self.assertIn("%s", sql)
            self.assertNotIn("?", sql)

if __name__ == '__main__':
    unittest.main()
