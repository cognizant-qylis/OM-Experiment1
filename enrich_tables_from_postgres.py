#!/usr/bin/env python3
"""
Enrich OpenMetadata tables with metadata from PostgreSQL.
Pulls metadata from the PostgreSQL metadata tables and applies to OM tables.
"""

import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import psycopg2

OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"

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
        raise RuntimeError(f"API Error {e.code}: {error_body[:100]}") from e


def om_login():
    """Get auth token from OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def get_pg_metadata(pg_conn, table_fqn):
    """Get metadata from PostgreSQL."""
    cursor = pg_conn.cursor()
    
    cursor.execute("""
        SELECT asset_name, asset_type, description, frequency, sensitivity, 
               file_path, data_owner, domain, regulatory_frameworks, retention,
               secondary_owner, steward
        FROM table_metadata
        WHERE table_fqn = %s
    """, (table_fqn,))
    
    row = cursor.fetchone()
    cursor.close()
    
    if row:
        return {
            "asset_name": row[0],
            "asset_type": row[1],
            "description": row[2],
            "frequency": row[3],
            "sensitivity": row[4],
            "file_path": row[5],
            "data_owner": row[6],
            "domain": row[7],
            "regulatory_frameworks": row[8],
            "retention": row[9],
            "secondary_owner": row[10],
            "steward": row[11],
        }
    return None


def get_om_tables(token):
    """Get all tables from OpenMetadata."""
    tables = api_request("GET", "tables?limit=1000", token=token)
    return tables.get("data", [])


def update_om_table(token, table_id, table_data, metadata):
    """Update OpenMetadata table with metadata."""
    # Build description with metadata
    base_desc = table_data.get("description", f"Table {table_data.get('name')}")
    if metadata:
        metadata_text = f"\n\nMetadata:\n"
        for key, value in metadata.items():
            if value and key != "description":
                formatted_key = key.replace("_", " ").title()
                metadata_text += f"- {formatted_key}: {value}\n"
        full_desc = base_desc + metadata_text
    else:
        full_desc = base_desc
    
    # Prepare minimal update payload 
    db_schema = table_data.get("databaseSchema", {})
    if isinstance(db_schema, dict):
        db_schema_fqn = db_schema.get("fullyQualifiedName")
    else:
        db_schema_fqn = str(db_schema)
    
    update_payload = {
        "name": table_data.get("name"),
        "description": full_desc,
        "databaseSchema": db_schema_fqn,
    }
    
    # Update table using PUT /tables endpoint
    api_request("PUT", "tables", update_payload, token=token)


def main():
    try:
        print("="*70)
        print("ENRICHING OPENMETADATA TABLES WITH POSTGRES METADATA")
        print("="*70)
        
        # Connect to services
        print("\n[1/3] Connecting to services...")
        om_token = om_login()
        print("  ✓ OpenMetadata")
        
        pg_conn = psycopg2.connect(
            host=PG_HOST, port=PG_PORT, database=PG_DATABASE,
            user=PG_USER, password=PG_PASSWORD
        )
        print("  ✓ PostgreSQL")
        
        # Get all tables
        print("\n[2/3] Fetching tables from OpenMetadata...")
        tables = get_om_tables(om_token)
        print(f"  Found {len(tables)} tables")
        
        # Update tables with metadata
        print("\n[3/3] Enriching tables with metadata...")
        updated = 0
        skipped = 0
        
        for table in tables:
            table_fqn = table.get("fullyQualifiedName")
            table_name = table.get("name")
            
            # Try to find metadata in PostgreSQL
            metadata = get_pg_metadata(pg_conn, table_fqn)
            
            if not metadata and table_name == "customers":
                # Try specific customers table FQN
                metadata = get_pg_metadata(pg_conn, "test_db.sales_db.public_data.customers")
            
            if metadata:
                print(f"  ✓ {table_name} (enriching with metadata)...", end=" ")
                try:
                    update_om_table(om_token, table.get("id"), table, metadata)
                    print("OK")
                    updated += 1
                except Exception as e:
                    print(f"FAILED: {str(e)[:80]}")
            else:
                skipped += 1
        
        pg_conn.close()
        
        print(f"\n{'='*70}")
        print(f"[COMPLETE] Enriched {updated} tables, skipped {skipped}")
        print(f"{'='*70}\n")
        
        return 0
        
    except Exception as e:
        print(f"\n[ERROR] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
