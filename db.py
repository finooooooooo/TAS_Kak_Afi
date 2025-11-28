import psycopg2
from psycopg2.extras import RealDictCursor
import os

# Hardcoded credentials as requested for local setup
DB_CONFIG = {
    'dbname': 'kasir_db',
    'user': 'postgres',
    'password': '5432',
    'host': 'localhost',
    'port': '5432'
}

def get_db_connection():
    """
    Establishes a connection to the PostgreSQL database.
    Returns a connection object.
    """
    conn = psycopg2.connect(**DB_CONFIG)
    return conn

def get_db_cursor(conn):
    """
    Returns a RealDictCursor for the given connection.
    """
    return conn.cursor(cursor_factory=RealDictCursor)
