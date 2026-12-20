import os
import pymysql


def get_database_schema(name: str, password: str | None = None) -> dict:
    password = password or os.getenv("DB_PASSWORD")
    if not password:
        raise RuntimeError("DB_PASSWORD must be configured.")

    conn = pymysql.connect(
        host="localhost",
        user="root",
        password=password,
        database=name,
        port=3306,
        autocommit=True
    )

    schema = {}

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT TABLE_NAME
                FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'
                ORDER BY TABLE_NAME
            """, (name,))
            tables = cursor.fetchall()

            for (table_name,) in tables:
                cursor.execute("""
                    SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY
                    FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                    ORDER BY ORDINAL_POSITION
                """, (name, table_name))
                columns = cursor.fetchall()

                cursor.execute("""
                    SELECT COLUMN_NAME, REFERENCED_TABLE_NAME,
                           REFERENCED_COLUMN_NAME
                    FROM information_schema.KEY_COLUMN_USAGE
                    WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                      AND REFERENCED_TABLE_NAME IS NOT NULL
                    ORDER BY ORDINAL_POSITION
                """, (name, table_name))
                foreign_keys = cursor.fetchall()

                schema[table_name] = {
                    "columns": [
                        {
                            "column": column_name,
                            "type": column_type,
                            "primary_key": column_key == "PRI",
                        }
                        for column_name, column_type, column_key in columns
                    ],
                    "foreign_keys": [
                        {
                            "column": column_name,
                            "references_table": referenced_table,
                            "references_column": referenced_column,
                        }
                        for column_name, referenced_table, referenced_column in foreign_keys
                    ],
                }
    finally:
        conn.close()

    return schema

