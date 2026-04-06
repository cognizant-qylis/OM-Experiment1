#!/usr/bin/env python3
"""
Create Asset with EXPLICIT Database & Schema Location
=====================================================
Control exactly where the asset is stored in OpenMetadata
"""

import base64
import json
import uuid
import urllib.request
import urllib.error

OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"

def get_om_token():
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    auth_req = urllib.request.Request(
        f'{OM_HOST}/api/v1/users/login',
        data=json.dumps({'email': OM_EMAIL, 'password': encoded_pw}).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    with urllib.request.urlopen(auth_req) as resp:
        return json.loads(resp.read().decode()).get('accessToken')

def create_asset_in_location(asset_name, db_name, schema_name, token):
    """Create asset in EXPLICIT database/schema location"""
    
    print(f"\n📍 Creating: {asset_name}")
    print(f"   Database: {db_name}")
    print(f"   Schema: {schema_name}")
    
    # Step 1: Get the database
    try:
        db_req = urllib.request.Request(
            f'{OM_HOST}/api/v1/databases/name/{db_name}',
            headers={'Authorization': f'Bearer {token}'},
            method='GET'
        )
        with urllib.request.urlopen(db_req) as resp:
            database = json.loads(resp.read().decode())
            db_id = database.get('id')
            print(f"   ✅ Database ID: {db_id[:12]}...")
    except Exception as e:
        print(f"   ⚠️  Database '{db_name}' not found: {str(e)[:60]}")
        return None
    
    # Step 2: Get the schema under that database
    try:
        schemas_req = urllib.request.Request(
            f'{OM_HOST}/api/v1/databaseSchemas?database={db_id}&limit=100',
            headers={'Authorization': f'Bearer {token}'},
            method='GET'
        )
        with urllib.request.urlopen(schemas_req) as resp:
            schemas_data = json.loads(resp.read().decode())
            schema_id = None
            for s in schemas_data.get('data', []):
                if s.get('name') == schema_name:
                    schema_id = s.get('id')
                    break
            
            if not schema_id:
                print(f"   ⚠️  Schema '{schema_name}' not found in {db_name}")
                return None
            
            schema_fqn = f"{db_name}.{schema_name}"
            print(f"   ✅ Schema ID: {schema_id[:12]}...")
    except Exception as e:
        print(f"   ⚠️  Schema lookup failed: {str(e)[:60]}")
        return None
    
    # Step 3: Create table in that schema
    payload = {
        "name": asset_name,
        "displayName": asset_name,
        "description": f"{asset_name} table",
        "databaseSchema": schema_fqn,  # This is the key - specify exact location!
        "columns": [
            {
                "name": "id",
                "displayName": "id",
                "dataType": "INTEGER",
                "description": "ID column"
            }
        ]
    }
    
    try:
        table_req = urllib.request.Request(
            f'{OM_HOST}/api/v1/tables',
            data=json.dumps(payload).encode(),
            headers={
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            },
            method='POST'
        )
        
        with urllib.request.urlopen(table_req) as resp:
            result = json.loads(resp.read().decode())
            om_id = result.get('id')
            fqn = result.get('fullyQualifiedName')
            
            print(f"   ✅ Created: {fqn}")
            print(f"   ✅ URL: {OM_HOST}/table/{fqn.replace('.', '%20')}")
            return fqn
    except Exception as e:
        print(f"   ❌ Creation failed: {str(e)[:60]}")
        return None

# ============================================================================
# EXAMPLES - Different Locations
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*80)
    print("CREATE ASSET IN SPECIFIC DATABASE/SCHEMA")
    print("="*80)
    
    token = get_om_token()
    
    # Example 1: In test_db (default)
    create_asset_in_location("Orders", "test_db", "production", token)
    
    # Example 2: In default database
    create_asset_in_location("Customers", "default", "public", token)
    
    print("\n" + "="*80)
    print("KEY POINT:")
    print("  Use 'databaseSchema' parameter with FQN: {db_name}.{schema_name}")
    print("="*80 + "\n")
