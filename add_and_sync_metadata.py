#!/usr/bin/env python3
"""
Add complete metadata to OpenMetadata and sync to PostgreSQL.
"""

import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import psycopg2
from datetime import datetime

# OpenMetadata Configuration
OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"

# PostgreSQL Configuration
PG_HOST = "13.201.152.235"
PG_PORT = 5432
PG_DATABASE = "postgres"
PG_USER = "postgres"
PG_PASSWORD = "CT2-PG@qylis#"

# Asset metadata
ASSET = {
    "asset_name": "customers",
    "asset_type": "table",
    "description": "Customer data table with personal information",
    "frequency": "daily",
    "sensitivity": "PII",
    "file_path": "/data/customers.csv",
    "data_owner": "john.doe@company.com",
    "domain": "sales",
    "regulatory_frameworks": "GDPR,CCPA",
    "retention": "7 years",
    "secondary_owner": "jane.smith@company.com",
    "steward": "data.steward@company.com",
    "schema_attributes": [
        {"name": "customer_id", "type": "integer", "description": "Unique customer identifier"},
        {"name": "email", "type": "string", "description": "Customer email address"},
        {"name": "first_name", "type": "string", "description": "Customer first name"},
        {"name": "last_name", "type": "string", "description": "Customer last name"},
        {"name": "created_at", "type": "timestamp", "description": "Account creation date"}
    ]
}


def om_type(col_type):
    """Map column type to OpenMetadata type."""
    mapping = {
        "int": "INT",
        "integer": "INT",
        "bigint": "BIGINT",
        "smallint": "SMALLINT",
        "float": "FLOAT",
        "double": "DOUBLE",
        "decimal": "DECIMAL",
        "number": "NUMBER",
        "numeric": "NUMERIC",
        "string": "STRING",
        "varchar": "VARCHAR",
        "char": "CHAR",
        "text": "TEXT",
        "boolean": "BOOLEAN",
        "bool": "BOOLEAN",
        "date": "DATE",
        "timestamp": "TIMESTAMP",
        "datetime": "TIMESTAMP",
        "time": "TIME",
        "json": "JSON",
        "array": "ARRAY",
        "struct": "STRUCT",
    }
    key = (col_type or "").strip().lower()
    return mapping.get(key, "STRING")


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
        print(f"API Error: {details}", file=sys.stderr)
        raise RuntimeError(f"API Error {e.code}") from e


def om_login():
    """Get auth token from OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def connect_postgres():
    """Connect to PostgreSQL."""
    try:
        conn = psycopg2.connect(
            host=PG_HOST,
            port=PG_PORT,
            database=PG_DATABASE,
            user=PG_USER,
            password=PG_PASSWORD
        )
        return conn
    except psycopg2.Error as e:
        print(f"[ERROR] PostgreSQL connection failed: {e}")
        raise


def create_postgres_tables(conn):
    """Create metadata tables in PostgreSQL."""
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS table_metadata (
            id SERIAL PRIMARY KEY,
            table_fqn VARCHAR(255) UNIQUE NOT NULL,
            table_name VARCHAR(255) NOT NULL,
            asset_name VARCHAR(255),
            asset_type VARCHAR(50),
            description TEXT,
            frequency VARCHAR(100),
            sensitivity VARCHAR(100),
            file_path VARCHAR(500),
            data_owner VARCHAR(255),
            secondary_owner VARCHAR(255),
            steward VARCHAR(255),
            domain VARCHAR(100),
            regulatory_frameworks VARCHAR(500),
            retention VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            metadata_json JSONB
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS column_metadata (
            id SERIAL PRIMARY KEY,
            table_fqn VARCHAR(255) NOT NULL,
            column_name VARCHAR(255) NOT NULL,
            data_type VARCHAR(100),
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(table_fqn, column_name),
            FOREIGN KEY (table_fqn) REFERENCES table_metadata(table_fqn) ON DELETE CASCADE
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS metadata_audit (
            id SERIAL PRIMARY KEY,
            table_fqn VARCHAR(255) NOT NULL,
            action VARCHAR(50),
            details JSONB,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (table_fqn) REFERENCES table_metadata(table_fqn) ON DELETE CASCADE
        )
    """)
    
    conn.commit()
    cursor.close()


def sync_to_postgres(pg_conn, table_fqn, om_table, metadata):
    """Sync OpenMetadata changes to PostgreSQL."""
    cursor = pg_conn.cursor()
    
    metadata_json = {
        "asset_name": metadata.get('asset_name'),
        "asset_type": metadata.get('asset_type'),
        "frequency": metadata.get('frequency'),
        "sensitivity": metadata.get('sensitivity'),
        "file_path": metadata.get('file_path'),
        "data_owner": metadata.get('data_owner'),
        "domain": metadata.get('domain'),
        "regulatory_frameworks": metadata.get('regulatory_frameworks'),
        "retention": metadata.get('retention'),
        "secondary_owner": metadata.get('secondary_owner'),
        "steward": metadata.get('steward'),
        "om_id": om_table.get('id'),
        "om_fqn": om_table.get('fullyQualifiedName'),
    }
    
    # Upsert table metadata
    cursor.execute("""
        INSERT INTO table_metadata 
        (table_fqn, table_name, asset_name, asset_type, description, 
         frequency, sensitivity, file_path, data_owner, secondary_owner, 
         steward, domain, regulatory_frameworks, retention, metadata_json, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
        ON CONFLICT (table_fqn) DO UPDATE SET
            asset_name = EXCLUDED.asset_name,
            asset_type = EXCLUDED.asset_type,
            description = EXCLUDED.description,
            frequency = EXCLUDED.frequency,
            sensitivity = EXCLUDED.sensitivity,
            file_path = EXCLUDED.file_path,
            data_owner = EXCLUDED.data_owner,
            secondary_owner = EXCLUDED.secondary_owner,
            steward = EXCLUDED.steward,
            domain = EXCLUDED.domain,
            regulatory_frameworks = EXCLUDED.regulatory_frameworks,
            retention = EXCLUDED.retention,
            metadata_json = EXCLUDED.metadata_json,
            updated_at = CURRENT_TIMESTAMP
    """, (
        table_fqn,
        om_table.get('name'),
        metadata.get('asset_name'),
        metadata.get('asset_type'),
        om_table.get('description'),
        metadata.get('frequency'),
        metadata.get('sensitivity'),
        metadata.get('file_path'),
        metadata.get('data_owner'),
        metadata.get('secondary_owner'),
        metadata.get('steward'),
        metadata.get('domain'),
        metadata.get('regulatory_frameworks'),
        metadata.get('retention'),
        json.dumps(metadata_json)
    ))
    
    # Sync columns
    for col in om_table.get('columns', []):
        cursor.execute("""
            INSERT INTO column_metadata 
            (table_fqn, column_name, data_type, description, updated_at)
            VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
            ON CONFLICT (table_fqn, column_name) DO UPDATE SET
                data_type = EXCLUDED.data_type,
                description = EXCLUDED.description,
                updated_at = CURRENT_TIMESTAMP
        """, (
            table_fqn,
            col.get('name'),
            col.get('dataType'),
            col.get('description', '')
        ))
    
    # Log audit trail
    cursor.execute("""
        INSERT INTO metadata_audit (table_fqn, action, details)
        VALUES (%s, %s, %s)
    """, (
        table_fqn,
        'SYNC',
        json.dumps({
            'timestamp': datetime.now().isoformat(),
            'source': 'OpenMetadata',
            'action': 'Complete Metadata Update'
        })
    ))
    
    pg_conn.commit()
    cursor.close()


def main():
    try:
        print("="*70)
        print("ADDING COMPLETE METADATA & SYNCING TO POSTGRES")
        print("="*70)
        
        # Authenticate with OpenMetadata
        om_token = om_login()
        print("\n[OK] Authenticated with OpenMetadata")
        
        # Get the existing table
        table_fqn = "test_db.sales_db.public_data.customers"
        print(f"\nFetching table: {table_fqn}")
        encoded_fqn = urllib.parse.quote(table_fqn, safe="")
        table = api_request("GET", f"tables/name/{encoded_fqn}?fields=columns", token=om_token)
        print("[OK] Table fetched")
        
        # Display metadata being added
        print(f"\n{'='*70}")
        print("METADATA BEING ADDED:")
        print(f"{'='*70}")
        
        print(f"\nAsset Name: {ASSET['asset_name']}")
        print(f"Asset Type: {ASSET['asset_type']}")
        
        print(f"\nOPERATIONAL:")
        print(f"  * frequency: {ASSET['frequency']}")
        print(f"  * file_path: {ASSET['file_path']}")
        
        print(f"\nGOVERNANCE:")
        print(f"  * sensitivity: {ASSET['sensitivity']}")
        print(f"  * domain: {ASSET['domain']}")
        print(f"  * regulatory_frameworks: {ASSET['regulatory_frameworks']}")
        print(f"  * retention: {ASSET['retention']}")
        
        print(f"\nOWNERSHIP:")
        print(f"  * data_owner: {ASSET['data_owner']}")
        print(f"  * secondary_owner: {ASSET['secondary_owner']}")
        print(f"  * steward: {ASSET['steward']}")
        
        print(f"\nSCHEMA ATTRIBUTES:")
        for attr in ASSET.get("schema_attributes", []):
            print(f"  * {attr['name']} ({attr['type']})")
            print(f"    -> {attr['description']}")
        
        # Build columns
        columns = []
        for item in ASSET.get("schema_attributes", []):
            col_name = item.get("name")
            if not col_name:
                continue
            columns.append(
                {
                    "name": col_name,
                    "dataType": om_type(item.get("type", "string")),
                    "description": item.get("description", ""),
                }
            )

        # Update table in OpenMetadata
        print(f"\n{'='*70}")
        print("UPDATING OPENMETADATA...")
        print(f"{'='*70}\n")

        metadata_summary = (
            "\n\nMetadata:\n"
            f"- asset_name: {ASSET['asset_name']}\n"
            f"- asset_type: {ASSET['asset_type']}\n"
            f"- frequency: {ASSET['frequency']}\n"
            f"- sensitivity: {ASSET['sensitivity']}\n"
            f"- file_path: {ASSET['file_path']}\n"
            f"- data_owner: {ASSET['data_owner']}\n"
            f"- domain: {ASSET['domain']}\n"
            f"- regulatory_frameworks: {ASSET['regulatory_frameworks']}\n"
            f"- retention: {ASSET['retention']}\n"
            f"- secondary_owner: {ASSET['secondary_owner']}\n"
            f"- steward: {ASSET['steward']}"
        )

        table_update_payload = {
            "name": table["name"],
            "description": ASSET["description"] + metadata_summary,
            "tableType": table.get("tableType", "Regular"),
            "databaseSchema": table.get("databaseSchema", {}).get("fullyQualifiedName", ""),
            "columns": columns,
        }

        api_request("PUT", "tables", table_update_payload, token=om_token)
        
        # Get updated table
        updated_table = api_request("GET", f"tables/name/{encoded_fqn}?fields=columns", token=om_token)
        
        print("[SUCCESS] Metadata added to OpenMetadata")
        
        # Sync to PostgreSQL
        print(f"\n{'='*70}")
        print("SYNCING TO POSTGRES...")
        print(f"{'='*70}\n")
        
        pg_conn = connect_postgres()
        print("[OK] Connected to PostgreSQL")
        
        create_postgres_tables(pg_conn)
        print("[OK] PostgreSQL tables ready")
        
        sync_to_postgres(pg_conn, table_fqn, updated_table, ASSET)
        print("[OK] Metadata synced to PostgreSQL")
        
        # Display final state
        print(f"\n{'='*70}")
        print("FINAL STATE:")
        print(f"{'='*70}")
        print(f"\nTable: {updated_table['fullyQualifiedName']}")
        print(f"Description: {updated_table.get('description', 'N/A')[:100]}...")
        print(f"Columns: {len(updated_table.get('columns', []))}")
        
        for col in updated_table.get("columns", []):
            print(f"  ✓ {col['name']} ({col['dataType']})")
            if col.get('description'):
                print(f"    → {col['description']}")
        
        # Verify PostgreSQL
        cursor = pg_conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM column_metadata WHERE table_fqn = %s", (table_fqn,))
        col_count = cursor.fetchone()[0]
        cursor.close()
        pg_conn.close()
        
        print(f"\n[POSTGRES VERIFICATION] {col_count} columns synced to table_metadata")
        
        print(f"\n{'='*70}")
        print("[SUCCESS] Complete metadata added and synced!")
        print(f"{'='*70}")
        print(f"[View in UI] http://localhost:8585/service/databaseServices/test_db")
        print(f"{'='*70}\n")
        
        return 0
        
    except Exception as e:
        print(f"\n[ERROR] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
