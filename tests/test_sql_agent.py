import unittest
from unittest.mock import patch
from sql_agent.data_schema import get_database_schema
from sql_agent.query_validator import read_only_select


class QueryValidatorTests(unittest.TestCase):
    def test_accepts_selects_and_removes_sql_fences(self):
        self.assertEqual(
            read_only_select("```sql\nSELECT id FROM products\n```"),
            "SELECT id FROM products",
        )
        self.assertEqual(
            read_only_select("SELECT 'UPDATE' AS status"),
            "SELECT 'UPDATE' AS status",
        )

    def test_rejects_non_select_and_multiple_statements(self):
        for query in (
            "DELETE FROM products",
            "TRUNCATE TABLE products",
            "SELECT id FROM products; DELETE FROM products",
            "SELECT id FROM products INTO OUTFILE '/tmp/products.txt'",
            "SELECT id FROM products FOR UPDATE",
        ):
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    read_only_select(query)


class _FakeCursor:
    def __init__(self):
        self.is_open = False
        self.result = []
        self.executed = []

    def __enter__(self):
        self.is_open = True
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.is_open = False

    def execute(self, query, parameters=None):
        if not self.is_open:
            raise AssertionError("Cursor used outside its context manager.")
        self.executed.append((query, parameters))
        if "information_schema.TABLES" in query:
            self.result = [("products",)]
        elif "information_schema.COLUMNS" in query:
            self.result = [("id", "int", "PRI"), ("name", "varchar(80)", "")]
        elif "information_schema.KEY_COLUMN_USAGE" in query:
            self.result = [("category_id", "categories", "id")]
        else:
            raise AssertionError(f"Unexpected metadata query: {query}")

    def fetchall(self):
        if not self.is_open:
            raise AssertionError("Cursor used outside its context manager.")
        return self.result


class _FakeConnection:
    def __init__(self):
        self.fake_cursor = _FakeCursor()
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def close(self):
        self.closed = True


class DatabaseSchemaTests(unittest.TestCase):
    def test_reads_mysql_metadata_and_closes_connection(self):
        connection = _FakeConnection()
        with patch("sql_agent.data_schema.pymysql.connect", return_value=connection):
            schema = get_database_schema("shop", "secret")

        self.assertEqual(
            schema,
            {
                "products": {
                    "columns": [
                        {"column": "id", "type": "int", "primary_key": True},
                        {"column": "name", "type": "varchar(80)", "primary_key": False},
                    ],
                    "foreign_keys": [
                        {
                            "column": "category_id",
                            "references_table": "categories",
                            "references_column": "id",
                        }
                    ],
                }
            },
        )
        self.assertTrue(connection.closed)
        self.assertEqual(len(connection.fake_cursor.executed), 3)


if __name__ == "__main__":
    unittest.main()
