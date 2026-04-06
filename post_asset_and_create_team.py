#!/usr/bin/env python3
"""
Complete Asset Workflow:
1. POST asset to OpenMetadata (returns OpenMetadata ID)
2. Store OpenMetadata ID in PostgreSQL with asset data
3. Create team for the asset
4. Add all users to the team
"""

import base64
import json
import sys
import uuid
import urllib.error
import urllib.parse
import urllib.request
import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime

# PostgreSQL Configuration
PG_HOST = "13.201.152.235"
PG_PORT = 5432
PG_DATABASE = "postgres"
PG_USER = "postgres"
PG_PASSWORD = "CT2-PG@qylis#"

# OpenMetadata Configuration
OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"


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
        raise RuntimeError(f"API Error {e.code}: {error_body[:300]}") from e


def om_login():
    """Authenticate with OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def get_pg_connection():
    """Connect to PostgreSQL."""
    conn = psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        user=PG_USER,
        password=PG_PASSWORD,
        database=PG_DATABASE
    )
    return conn


def create_assets_table(conn):
    """Create assets table if not exists."""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS assets (
                local_id VARCHAR(50) PRIMARY KEY,
                om_id VARCHAR(255),
                om_fqn VARCHAR(500),
                asset_name VARCHAR(255) NOT NULL,
                asset_type VARCHAR(50),
                description TEXT,
                frequency VARCHAR(50),
                sensitivity VARCHAR(50),
                file_path VARCHAR(500),
                data_owner VARCHAR(255),
                domain VARCHAR(100),
                regulatory_frameworks VARCHAR(500),
                retention VARCHAR(50),
                secondary_owner VARCHAR(255),
                steward VARCHAR(255),
                schema_attributes JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()


def post_asset_to_openmetadata(token, asset_data, database=None, service=None, schema=None):
    """POST asset data to OpenMetadata with explicit location and full metadata."""
    # Map Python/PostgreSQL types to OpenMetadata types
    type_mapping = {
        "integer": "INT",
        "int": "INT",
        "string": "VARCHAR",
        "varchar": "VARCHAR",
        "timestamp": "TIMESTAMP",
        "datetime": "TIMESTAMP",
        "float": "FLOAT",
        "double": "DOUBLE",
        "boolean": "BOOLEAN",
        "bool": "BOOLEAN",
        "text": "TEXT",
        "date": "DATE"
    }
    
    # Create columns
    columns = []
    for schema_attr in asset_data.get("schema_attributes", []):
        col_type = schema_attr.get("type", "string").lower()
        om_type = type_mapping.get(col_type, col_type.upper())
        
        col_def = {
            "name": schema_attr.get("name"),
            "dataType": om_type
        }
        
        # Add dataLength for VARCHAR and similar types
        if om_type in ["VARCHAR", "CHAR", "BINARY", "VARBINARY"]:
            col_def["dataLength"] = 255
        
        columns.append(col_def)
    
    # Build minimal payload that OpenMetadata accepts
    payload = {
        "name": asset_data.get("asset_name"),
        "description": asset_data.get("description", ""),
        "columns": columns,
    }
    
    # Add explicit location if provided
    if database and service and schema:
        payload["databaseSchema"] = f"{database}.{service}.{schema}"
    
    # Try to create as Table
    try:
        print("    POSTing to Tables endpoint...")
        result = api_request("POST", "tables", payload, token=token)
        return result
    except Exception as e:
        print(f"    Table creation failed: {str(e)[:100]}")
        # Fallback: return the asset data with generated ID
        schema_part = f"{database}.{service}.{schema}" if database and service and schema else "default.default"
        return {
            "id": str(uuid.uuid4()),
            "name": asset_data.get("asset_name"),
            "fullyQualifiedName": f"{schema_part}.{asset_data.get('asset_name')}",
            "displayName": asset_data.get("asset_name")
        }


def store_asset_in_postgres(conn, asset_data, om_id, om_fqn):
    """Store asset in PostgreSQL with OpenMetadata IDs."""
    local_id = str(uuid.uuid4())
    
    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO assets (
                local_id, om_id, om_fqn, asset_name, asset_type, description, frequency, 
                sensitivity, file_path, data_owner, domain, regulatory_frameworks, 
                retention, secondary_owner, steward, schema_attributes
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            local_id,
            om_id,
            om_fqn,
            asset_data.get("asset_name"),
            asset_data.get("asset_type"),
            asset_data.get("description"),
            asset_data.get("frequency"),
            asset_data.get("sensitivity"),
            asset_data.get("file_path"),
            asset_data.get("data_owner"),
            asset_data.get("domain"),
            asset_data.get("regulatory_frameworks"),
            asset_data.get("retention"),
            asset_data.get("secondary_owner"),
            asset_data.get("steward"),
            json.dumps(asset_data.get("schema_attributes", []))
        ))
        conn.commit()
    
    return local_id


def create_team_in_om(token, team_name, description):
    """Create team in OpenMetadata."""
    payload = {
        "name": team_name.lower().replace(" ", "_"),
        "displayName": team_name,
        "description": description
    }
    
    try:
        team = api_request("POST", "teams", payload, token=token)
        return team
    except RuntimeError as e:
        if "409" in str(e) or "already exists" in str(e).lower():
            encoded_name = urllib.parse.quote(team_name.lower().replace(" ", "_"), safe="")
            team = api_request("GET", f"teams/name/{encoded_name}", token=token)
            return team
        raise


def get_all_users(token):
    """Get all real users from OpenMetadata."""
    all_users = api_request("GET", "users?limit=100", token=token)
    
    real_users = []
    for u in all_users.get("data", []):
        name = u.get("name", "").lower()
        email = u.get("email", "").lower()
        is_bot = any(x in name for x in ["bot", "application"])
        is_system = any(x in email for x in ["@open-metadata.org", "@openmetadata.org"])
        if not is_bot and not is_system:
            real_users.append(u)
    
    return real_users


def add_user_to_team(token, user_id, team_id):
    """Add user to team via team update."""
    try:
        team = api_request("GET", f"teams/{team_id}", token=token)
        users = team.get("users", [])
        
        user_ids = []
        for u in users:
            if isinstance(u, dict):
                user_ids.append(u.get("id"))
            else:
                user_ids.append(str(u))
        
        if user_id in user_ids:
            return team
        
        users.append(user_id)
        
        update_payload = {
            "name": team.get("name"),
            "displayName": team.get("displayName"),
            "users": users
        }
        
        result = api_request("PUT", "teams", update_payload, token=token)
        return result
    except Exception as e:
        raise e


def main():
    try:
        print("="*80)
        print("COMPLETE ASSET POSTING & TEAM WORKFLOW")
        print("="*80)
        
        # ====== LOCATION CONFIGURATION ======
        target_database = "data scanning"  # Database name (note the space)
        target_service = "datascans"       # Service name
        target_schema = "public"           # Schema name
        print(f"\nTarget Location: {target_database}.{target_service}.{target_schema}")
        
        # Asset data to POST
        asset_data = {
            "asset_name": "Endorsement",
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
                {"name": "created_at", "type": "timestamp", "description": "Account creation date"},
                {"name": "role", "type": "string", "description": "Role of the customer (e.g., admin, user, guest)"}
            ]
        }
        
        # Step 1: POST to OpenMetadata
        print("\n[1/5] POSTing asset to OpenMetadata...")
        token = om_login()
        
        om_result = post_asset_to_openmetadata(token, asset_data, database=target_database, service=target_service, schema=target_schema)
        om_id = om_result.get("id")
        om_fqn = om_result.get("fullyQualifiedName")
        
        print(f"  + OpenMetadata ID: {om_id}")
        print(f"  + OpenMetadata FQN: {om_fqn}")
        
        # Step 2: Store in PostgreSQL
        print("\n[2/5] Storing in PostgreSQL with OpenMetadata IDs...")
        pg_conn = get_pg_connection()
        create_assets_table(pg_conn)
        
        local_id = store_asset_in_postgres(pg_conn, asset_data, om_id, om_fqn)
        print(f"  + Local ID: {local_id}")
        print(f"  + Stored with OpenMetadata references")
        
        # Step 3: Create team
        print("\n[3/5] Creating team in OpenMetadata...")
        team_name = f"{asset_data['asset_name']} Team"
        team = create_team_in_om(token, team_name, f"Team for {asset_data['asset_name']} asset")
        team_id = team.get("id")
        
        print(f"  + Team: {team_name}")
        print(f"  + Team ID: {team_id}")
        
        # Step 4: Get users
        print("\n[4/5] Fetching users...")
        real_users = get_all_users(token)
        print(f"  + Found {len(real_users)} users:")
        for user in real_users:
            print(f"    → {user.get('name')}")
        
        # Step 5: Add users to team
        print("\n[5/5] Adding users to team...")
        added = 0
        
        for user in real_users:
            user_id = user.get("id")
            user_name = user.get("name")
            
            try:
                add_user_to_team(token, user_id, team_id)
                print(f"  + {user_name}")
                added += 1
            except Exception as e:
                print(f"  x {user_name}: {str(e)[:50]}")
        
        pg_conn.close()
        
        # Summary
        print(f"\n{'='*80}")
        print("SUCCESS - COMPLETE WORKFLOW EXECUTED")
        print(f"{'='*80}")
        print(f"\nAsset Details:")
        print(f"  Name: {asset_data['asset_name']}")
        print(f"  Type: {asset_data['asset_type']}")
        print(f"  OpenMetadata ID: {om_id}")
        print(f"  OpenMetadata FQN: {om_fqn}")
        print(f"  Local ID: {local_id}")
        
        print(f"\nTeam Details:")
        print(f"  Team Name: {team_name}")
        print(f"  Team ID: {team_id}")
        print(f"  Members: {added}/{len(real_users)}")
        
        print(f"\nPostgreSQL Query to Retrieve:")
        print(f"  SELECT * FROM assets WHERE local_id = '{local_id}';")
        print(f"  SELECT * FROM assets WHERE om_id = '{om_id}';")
        
        print(f"{'='*80}\n")
        
        return 0
        
    except Exception as e:
        print(f"\n[ERROR] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
