import unittest
from unittest.mock import MagicMock, patch
import init_db

class TestInitDb(unittest.TestCase):

    @patch('init_db.get_db_connection')
    def test_init_db_execution(self, mock_connect):
        # Setup mock connection and cursor
        mock_conn = MagicMock()
        mock_cur = MagicMock()
        mock_connect.return_value = mock_conn
        mock_conn.cursor.return_value = mock_cur

        # Run init_db
        init_db.init_db()

        # Verify connection and cursor creation
        mock_connect.assert_called_once()
        mock_conn.cursor.assert_called_once()

        # Verify Schema execution (simplified check)
        # We expect multiple executes.
        # 1. Drop tables (4 times)
        # 2. Schema creation (1 time - schema.sql content)
        # 3. Seed users (2 times)
        # 4. Seed products (5 times)

        # Collect all execute calls
        calls = mock_cur.execute.call_args_list

        # Verify Drop Tables
        self.assertTrue(any("DROP TABLE IF EXISTS order_items" in str(c) for c in calls))
        self.assertTrue(any("DROP TABLE IF EXISTS orders" in str(c) for c in calls))

        # Verify Schema
        self.assertTrue(any("CREATE TABLE IF NOT EXISTS users" in str(c) for c in calls))

        # Verify Users Seed (Check for %s usage)
        user_inserts = [c for c in calls if "INSERT INTO users" in str(c)]
        self.assertEqual(len(user_inserts), 2)
        for call in user_inserts:
            sql = call[0][0]
            self.assertIn("%s", sql)
            self.assertNotIn("?", sql) # Anti-bug check

        # Verify Products Seed (Check for %s usage)
        product_inserts = [c for c in calls if "INSERT INTO products" in str(c)]
        self.assertEqual(len(product_inserts), 5)
        for call in product_inserts:
            sql = call[0][0]
            self.assertIn("%s", sql)
            self.assertNotIn("?", sql) # Anti-bug check

        # Verify Commit
        mock_conn.commit.assert_called_once()

if __name__ == '__main__':
    unittest.main()
