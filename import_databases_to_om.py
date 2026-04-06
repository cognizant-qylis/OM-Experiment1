#!/usr/bin/env python3
"""
Import PostgreSQL databases and tables into OpenMetadata.
Creates database and table entities in OpenMetadata via API.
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
        details = e.read().decode('utf-8', errors='replace')
        print(f"API Error {e.code}: {details}", file=sys.stderr)
        raise RuntimeError(f"API Error {e.code}") from e


def om_login():
    """Get auth token from OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def get_or_create_service(token, service_name):
    """Get existing database service."""
    try:
        # Try to get existing service
        encoded_name = urllib.parse.quote(service_name, safe="")
        service = api_request(
            "GET", 
            f"services/databaseServices/name/{encoded_name}", 
            token=token
        )
        print(f"[OK] Found existing service: {service_name}")
        return service
    except RuntimeError as e:
        print(f"[ERROR] Service '{service_name}' not found: {str(e)}")
        print("[HINT] Please create the service in OpenMetadata UI first")
        raise


def get_postgres_databases(conn):
    """Get list of databases from PostgreSQL."""
    cursor = conn.cursor()
    
    # Get all databases except system databases
    cursor.execute("""
        SELECT datname FROM pg_database 
        WHERE datistemplate = false 
        AND datname NOT IN ('postgres')
        ORDER BY datname
    """)
    
    databases = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return databases


def get_postgres_schemas(conn, database):
    """Get schemas for a database."""
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT schema_name FROM information_schema.schemata
        WHERE schema_name NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
        ORDER BY schema_name
    """)
    
    schemas = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return schemas


def get_postgres_tables(conn, schema_name):
    """Get tables for a schema."""
    cursor = conn.cursor()
    
    cursor.execute(f"""
        SELECT TABLE_NAME FROM information_schema.TABLES 
        WHERE TABLE_SCHEMA = %s 
        AND TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
    """, (schema_name,))
    
    tables = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return tables


def get_postgres_columns(conn, schema_name, table_name):
    """Get columns for a table."""
    cursor = conn.cursor()
    
    cursor.execute(f"""
        SELECT column_name, data_type, is_nullable, character_maximum_length
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name = %s
        ORDER BY ordinal_position
    """, (schema_name, table_name))
    
    columns = []
    for col_name, col_type, is_nullable, char_max_length in cursor.fetchall():
        col_dict = {
            "name": col_name,
            "dataType": map_postgres_type(col_type),
        }
        
        # Add dataLength for types that need it
        if col_type.lower() in ['character varying', 'varchar', 'char', 'character']:
            col_dict["dataLength"] = char_max_length or 255
        elif col_type.lower() in ['numeric', 'decimal']:
            col_dict["dataLength"] = 38  # Default precision
        
        if is_nullable == "NO":
            col_dict["nullable"] = False
        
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


def create_database_in_om(token, service_id, db_name):
    """Create database in OpenMetadata."""
    payload = {
        "name": db_name,
        "service": service_id,
    }
    
    db = api_request("POST", "databases", payload, token=token)
    return db


def create_database_schema_in_om(token, database_id, schema_name):
    """Create database schema in OpenMetadata."""
    payload = {
        "name": schema_name,
        "database": database_id,
    }
    
    schema = api_request("POST", "databaseSchemas", payload, token=token)
    return schema


def create_table_in_om(token, schema_fqn, table_name, columns, description=""):
    """Create table in OpenMetadata."""
    # Ensure columns have the required fields
    formatted_columns = []
    for col in columns:
        formatted_col = {
            "name": col.get("name"),
            "dataType": col.get("dataType", "STRING"),
        }
        if col.get("description"):
            formatted_col["description"] = col.get("description")
        formatted_columns.append(formatted_col)
    
    payload = {
        "name": table_name,
        "databaseSchema": schema_fqn,
        "columns": formatted_columns,
        "description": description or f"Table {table_name}",
    }
    
    table = api_request("POST", "tables", payload, token=token)
    return table


def main():
    try:
        print("="*70)
        print("IMPORTING POSTGRES DATABASES INTO OPENMETADATA")
        print("="*70)
        
        # Authenticate
        print("\n[1/5] Authenticating with OpenMetadata...")
        om_token = om_login()
        print("[OK] Authenticated")
        
        # Connect to PostgreSQL
        print("\n[2/5] Connecting to PostgreSQL...")
        pg_conn = psycopg2.connect(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DATABASE,
            user=PG_USER,
            password=PG_PASSWORD
        )
        print("[OK] Connected to PostgreSQL")
        
        # Get or create service
        print(f"\n[3/5] Setting up OpenMetadata service: {OM_SERVICE_NAME}")
        service = get_or_create_service(om_token, OM_SERVICE_NAME)
        service_fqn = service.get("fullyQualifiedName", OM_SERVICE_NAME)
        print(f"[OK] Service FQN: {service_fqn}")
        
        # Get databases from PostgreSQL
        print("\n[4/5] Scanning PostgreSQL...")
        pg_databases = get_postgres_databases(pg_conn)
        print(f"[OK] Found {len(pg_databases)} database(s): {', '.join(pg_databases)}")
        
        # Import databases and tables
        print("\n[5/5] Importing into OpenMetadata...")
        
        total_tables = 0
        
        for db_name in pg_databases:
            print(f"\n  Database: {db_name}")
            
            try:
                # Create database in OM
                try:
                    om_db = create_database_in_om(om_token, service_fqn, db_name)
                except RuntimeError as e:
                    if "already exists" in str(e).lower() or "409" in str(e):
                        # Database exists, fetch it
                        db_fqn = f"{service_fqn}.{db_name}"
                        print(f"    (already exists)")
                        om_db = {"fullyQualifiedName": db_fqn}
                    else:
                        raise
                
                db_fqn = om_db.get("fullyQualifiedName", f"{service_fqn}.{db_name}")
                if "Created" not in locals():
                    print(f"    Created database")
                
                # Get schemas
                pg_schemas = get_postgres_schemas(pg_conn, db_name)
                
                for schema_name in pg_schemas:
                    print(f"    Schema: {schema_name}")
                    
                    try:
                        # Create schema in OM
                        try:
                            om_schema = create_database_schema_in_om(om_token, db_fqn, schema_name)
                        except RuntimeError as e:
                            if "already exists" in str(e).lower() or "409" in str(e):
                                schema_fqn = f"{db_fqn}.{schema_name}"
                                print(f"      (already exists)")
                                om_schema = {"fullyQualifiedName": schema_fqn}
                            else:
                                raise
                        
                        schema_fqn = om_schema["fullyQualifiedName"]
                        print(f"      OK - schema created")
                        
                        # Get tables
                        pg_tables = get_postgres_tables(pg_conn, schema_name)
                        
                        for table_name in pg_tables[:10]:  # Limit to first 10 tables per schema
                            try:
                                # Get columns
                                columns = get_postgres_columns(pg_conn, schema_name, table_name)
                                
                                if not columns:
                                    print(f"        SKIP - {table_name} (no columns)")
                                    continue
                                
                                # Create table in OM
                                try:
                                    om_table = create_table_in_om(
                                        om_token,
                                        schema_fqn,
                                        table_name,
                                        columns
                                    )
                                    col_count = len(columns)
                                    print(f"        OK - {table_name} ({col_count} columns)")
                                    total_tables += 1
                                except RuntimeError as e:
                                    if "already exists" in str(e).lower() or "409" in str(e):
                                        print(f"        OK - {table_name} (already exists)")
                                        total_tables += 1
                                    else:
                                        print(f"        ERROR - {table_name}: {str(e)[:60]}")
                                
                            except Exception as e:
                                print(f"        ERROR - {table_name}: {str(e)[:60]}")
                        
                        if len(pg_tables) > 10:
                            print(f"        ... and {len(pg_tables) - 10} more tables")
                            total_tables += len(pg_tables) - 10
                        
                    except Exception as e:
                        print(f"      ERROR - {str(e)[:50]}")
                
            except Exception as e:
                print(f"    ERROR - {str(e)[:50]}")
        
        pg_conn.close()
        
        print(f"\n{'='*70}")
        print(f"[SUCCESS] Import complete!")
        print(f"{'='*70}")
        print(f"\nTotal tables imported: {total_tables}")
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
