#!/usr/bin/env python3
"""
Create a new table in PostgreSQL, import to OpenMetadata, and sync metadata.
"""

import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import psycopg2
from psycopg2 import sql

# OpenMetadata Configuration
OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"
OM_SERVICE_NAME = "data scanning"

# PostgreSQL Configuration
PG_HOST = "13.201.152.235"
PG_PORT = 5432
PG_DATABASE = "postgres"
PG_USER = "postgres"
PG_PASSWORD = "CT2-PG@qylis#"


def api_request(method, endpoint, payload=None, token=None):
    """Make API request to OpenMetadata."""
    url = f"{OM_HOST}/api/v1/{endpoint}"
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read().decode()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8', errors='replace')
        raise RuntimeError(f"API Error {e.code}: {error_body[:150]}") from e


def om_login():
    """Get auth token from OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def create_postgres_table(pg_conn, table_name, columns_def):
    """Create a table in PostgreSQL."""
    cursor = pg_conn.cursor()
    
    # Build CREATE TABLE statement
    cols_sql = ", ".join(columns_def)
    create_table_sql = f"""
        CREATE TABLE IF NOT EXISTS public.{table_name} (
            {cols_sql}
        )
    """
    
    print(f"  Creating table in PostgreSQL: {table_name}")
    cursor.execute(create_table_sql)
    pg_conn.commit()
    cursor.close()
    print(f"  ✓ Table created")


def insert_sample_data(pg_conn, table_name, sample_rows):
    """Insert sample data into table."""
    cursor = pg_conn.cursor()
    
    if not sample_rows:
        cursor.close()
        return
    
    print(f"  Inserting {len(sample_rows)} sample rows...")
    
    # Get column names from first row
    columns = list(sample_rows[0].keys())
    col_names = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    
    insert_sql = f"INSERT INTO public.{table_name} ({col_names}) VALUES ({placeholders})"
    
    for row in sample_rows:
        values = tuple(row[col] for col in columns)
        cursor.execute(insert_sql, values)
    
    pg_conn.commit()
    cursor.close()
    print(f"  ✓ Data inserted")


def get_postgres_table_info(pg_conn, table_name):
    """Get table metadata from PostgreSQL."""
    cursor = pg_conn.cursor()
    
    cursor.execute(f"""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position
    """, (table_name,))
    
    columns = []
    for col_name, col_type, is_nullable in cursor.fetchall():
        col_dict = {
            "name": col_name,
            "dataType": map_postgres_type(col_type),
        }
        if col_type.lower() in ['character varying', 'varchar', 'char', 'character']:
            col_dict["dataLength"] = 255
        columns.append(col_dict)
    
    cursor.close()
    return columns


def map_postgres_type(pg_type):
    """Map PostgreSQL type to OpenMetadata type."""
    type_map = {
        "bigint": "BIGINT",
        "integer": "INT",
        "smallint": "SMALLINT",
        "numeric": "DECIMAL",
        "decimal": "DECIMAL",
        "real": "FLOAT",
        "double precision": "DOUBLE",
        "character varying": "VARCHAR",
        "character": "CHAR",
        "text": "TEXT",
        "boolean": "BOOLEAN",
        "date": "DATE",
        "timestamp without time zone": "TIMESTAMP",
        "timestamp with time zone": "TIMESTAMP",
        "time without time zone": "TIME",
        "json": "JSON",
        "jsonb": "JSON",
        "uuid": "STRING",
        "bytea": "STRING",
    }
    return type_map.get(pg_type.lower(), "STRING")


def import_table_to_om(token, table_name, columns, database_name="postgres", schema_name="public"):
    """Import table to OpenMetadata."""
    print(f"  Importing to OpenMetadata...")
    
    # Get service
    service = api_request("GET", f"services/databaseServices/name/{urllib.parse.quote(OM_SERVICE_NAME, safe='')}", token=token)
    service_fqn = service.get("fullyQualifiedName")
    
    # Get or create database
    try:
        db = api_request("GET", f"databases/name/{urllib.parse.quote(f'{service_fqn}.{database_name}', safe='')}", token=token)
    except:
        db_payload = {"name": database_name, "service": service_fqn}
        db = api_request("POST", "databases", db_payload, token=token)
    
    db_fqn = db.get("fullyQualifiedName", f"{service_fqn}.{database_name}")
    
    # Get or create schema
    try:
        schema = api_request("GET", f"databaseSchemas/name/{urllib.parse.quote(f'{db_fqn}.{schema_name}', safe='')}", token=token)
    except:
        schema_payload = {"name": schema_name, "database": db_fqn}
        schema = api_request("POST", "databaseSchemas", schema_payload, token=token)
    
    schema_fqn = schema.get("fullyQualifiedName", f"{db_fqn}.{schema_name}")
    
    # Create table
    table_payload = {
        "name": table_name,
        "databaseSchema": schema_fqn,
        "columns": columns,
        "description": f"Table {table_name}",
    }
    
    try:
        table = api_request("POST", "tables", table_payload, token=token)
        print(f"  ✓ Table imported to OpenMetadata")
        return table
    except RuntimeError as e:
        if "409" in str(e) or "already exists" in str(e).lower():
            print(f"  ℹ Table already exists in OpenMetadata")
            # Get existing table
            table_fqn = f"{schema_fqn}.{table_name}"
            table = api_request("GET", f"tables/name/{urllib.parse.quote(table_fqn, safe='')}", token=token)
            return table
        raise


def sync_to_postgres_metadata(pg_conn, table_fqn, table_name, metadata):
    """Sync table metadata to PostgreSQL metadata table."""
    cursor = pg_conn.cursor()
    
    print(f"  Syncing metadata to PostgreSQL...")
    
    # Insert or update metadata
    cursor.execute("""
        INSERT INTO table_metadata 
        (table_fqn, table_name, asset_name, asset_type, description, metadata_json, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON CONFLICT (table_fqn) DO UPDATE SET
            description = EXCLUDED.description,
            metadata_json = EXCLUDED.metadata_json,
            updated_at = CURRENT_TIMESTAMP
    """, (
        table_fqn,
        table_name,
        metadata.get('asset_name', table_name),
        metadata.get('asset_type', 'table'),
        metadata.get('description', f'Table {table_name}'),
        json.dumps(metadata)
    ))
    
    pg_conn.commit()
    cursor.close()
    print(f"  ✓ Metadata synced")


def main():
    try:
        print("="*70)
        print("CREATE TABLE IN POSTGRES -> IMPORT TO OPENMETADATA")
        print("="*70)
        
        # Table definition
        table_name = "orders"
        columns_def = [
            "id SERIAL PRIMARY KEY",
            "customer_id INTEGER NOT NULL",
            "order_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
            "amount DECIMAL(10, 2)",
            "status VARCHAR(50)",
            "description TEXT"
        ]
        
        # Sample data
        sample_data = [
            {"id": 1, "customer_id": 101, "order_date": "2026-03-20 10:30:00", "amount": 150.50, "status": "completed", "description": "Order 1"},
            {"id": 2, "customer_id": 102, "order_date": "2026-03-21 14:15:00", "amount": 200.00, "status": "pending", "description": "Order 2"},
            {"id": 3, "customer_id": 103, "order_date": "2026-03-22 09:45:00", "amount": 75.25, "status": "shipped", "description": "Order 3"},
        ]
        
        # Step 1: Connect and create in PostgreSQL
        print("\n[Step 1/4] Creating table in PostgreSQL...")
        pg_conn = psycopg2.connect(
            host=PG_HOST, port=PG_PORT, database=PG_DATABASE,
            user=PG_USER, password=PG_PASSWORD
        )
        
        create_postgres_table(pg_conn, table_name, columns_def)
        insert_sample_data(pg_conn, table_name, sample_data)
        
        # Step 2: Get table info from PostgreSQL
        print("\n[Step 2/4] Reading table schema from PostgreSQL...")
        columns = get_postgres_table_info(pg_conn, table_name)
        print(f"  ✓ Found {len(columns)} columns")
        for col in columns:
            print(f"    - {col['name']} ({col['dataType']})")
        
        # Step 3: Import to OpenMetadata
        print("\n[Step 3/4] Importing to OpenMetadata...")
        om_token = om_login()
        print(f"  ✓ Authenticated")
        
        om_table = import_table_to_om(om_token, table_name, columns)
        table_fqn = om_table.get("fullyQualifiedName")
        
        # Step 4: Sync metadata to PostgreSQL
        print("\n[Step 4/4] Syncing metadata to PostgreSQL...")
        metadata = {
            "asset_name": table_name,
            "asset_type": "table",
            "description": f"Order management table with {len(columns)} columns",
            "om_id": om_table.get("id"),
            "om_fqn": table_fqn,
            "created_at": om_table.get("created"),
            "columns": len(columns)
        }
        
        sync_to_postgres_metadata(pg_conn, table_fqn, table_name, metadata)
        
        pg_conn.close()
        
        # Summary
        print(f"\n{'='*70}")
        print("[SUCCESS] Table created and synced!")
        print(f"{'='*70}")
        print(f"\nTable: {table_name}")
        print(f"  PostgreSQL: public.{table_name} ({len(columns)} columns, {len(sample_data)} rows)")
        print(f"  OpenMetadata FQN: {table_fqn}")
        print(f"  Database: postgres/public")
        print(f"\n[View in UI] http://localhost:8585/service/databaseServices/{OM_SERVICE_NAME}")
        print(f"{'='*70}\n")
        
        return 0
        
    except Exception as e:
        print(f"\n[ERROR] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
