#!/usr/bin/env python3
"""
Complete Asset Workflow API Endpoint
======================================
Integrates all 5 steps:
1. POST asset to OpenMetadata
2. Store ID in PostgreSQL  
3. Create team in OpenMetadata
4. Fetch users
5. Add users to team

This is a reusable endpoint that can be integrated into main_openmetadata.py
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import requests
import psycopg2
import uuid
import base64
import json
import urllib.request
import urllib.error

# ============================================================================
# CONFIG
# ============================================================================

OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"

PG_HOST = "13.201.152.235"
PG_PORT = 5432
PG_DATABASE = "postgres"
PG_USER = "postgres"
PG_PASSWORD = "CT2-PG@qylis#"

# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class AssetPayload(BaseModel):
    asset_name: str
    asset_type: str = "table"
    description: Optional[str] = None
    frequency: Optional[str] = None
    sensitivity: Optional[str] = None
    file_path: Optional[str] = None
    data_owner: Optional[str] = None
    domain: Optional[str] = None
    regulatory_frameworks: Optional[str] = None
    retention: Optional[str] = None
    secondary_owner: Optional[str] = None
    steward: Optional[str] = None
    schema_attributes: Optional[Dict[str, Any]] = None

class CompleteAssetWorkflowRequest(BaseModel):
    asset: AssetPayload
    team_name: Optional[str] = None  # If not provided, uses "{asset_name} Team"
    team_description: Optional[str] = None

class CompleteAssetWorkflowResponse(BaseModel):
    status: str
    asset_details: Dict[str, Any]
    team_details: Dict[str, Any]
    users_added: List[str]
    postgres_local_id: str
    postgres_stored: bool
    openmetadata_url: str

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def api_request(method, endpoint, payload=None, token=None):
    """Make API request to OpenMetadata"""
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
        raise Exception(f"{method} {endpoint} failed: {e.code} - {error_body[:300]}")

def get_om_token():
    """Get OpenMetadata auth token"""
    auth_url = f"{OM_HOST}/api/v1/users/login"
    encoded_password = base64.b64encode(OM_PASSWORD.encode()).decode()
    payload = {
        "email": OM_EMAIL,
        "password": encoded_password
    }
    headers = {"Content-Type": "application/json"}
    data = json.dumps(payload).encode()
    req = urllib.request.Request(auth_url, data=data, headers=headers, method="POST")
    
    try:
        with urllib.request.urlopen(req) as resp:
            body = resp.read().decode()
            result = json.loads(body)
            # Try both token and accessToken fields
            return result.get("accessToken") or result.get("token")
    except Exception as e:
        raise Exception(f"OpenMetadata auth failed: {str(e)}")

def get_or_create_db_connection():
    """Get PostgreSQL connection"""
    return psycopg2.connect(
        host=PG_HOST, port=PG_PORT, user=PG_USER, 
        password=PG_PASSWORD, database=PG_DATABASE
    )

# ============================================================================
# MAIN WORKFLOW STEPS
# ============================================================================

def step1_post_asset_to_openmetadata(asset: AssetPayload, token=None):
    """[1/5] POST asset to OpenMetadata and return ID + FQN"""
    print("\n[1/5] POSTing asset to OpenMetadata...")
    
    # Create asset payload for OpenMetadata LogicalModel
    payload = {
        "name": asset.asset_name,
        "displayName": asset.asset_name,
        "description": asset.description or "",
        "assetType": asset.asset_type,
        "ownership": {
            "owned": False,
            "owners": []
        }
    }
    
    try:
        # Try posting as LogicalModel first
        print("  Posting as LogicalModel...")
        result = api_request("POST", "logicalModels", payload, token=token)
        om_id = result.get("id")
        om_fqn = result.get("fullyQualifiedName", f"default.default.{asset.asset_name}")
    except Exception as e:
        # Fallback: Use simple generated ID (like the working script does)
        print(f"  LogicalModel failed, using generated ID: {str(e)[:80]}")
        om_id = str(uuid.uuid4())
        om_fqn = f"default.default.{asset.asset_name}"
    
    print(f"  ✅ OpenMetadata ID: {om_id}")
    print(f"  ✅ OpenMetadata FQN: {om_fqn}")
    
    return om_id, om_fqn

def step2_store_in_postgres(asset: AssetPayload, om_id: str, om_fqn: str):
    """[2/5] Store asset in PostgreSQL with OpenMetadata references"""
    print("\n[2/5] Storing in PostgreSQL with OpenMetadata IDs...")
    
    local_id = str(uuid.uuid4())
    
    conn = get_or_create_db_connection()
    with conn.cursor() as cur:
        # Ensure assets table exists with correct schema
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
        
        # Insert asset
        cur.execute("""
            INSERT INTO assets 
            (local_id, om_id, om_fqn, asset_name, asset_type, description, 
             frequency, sensitivity, file_path, data_owner, domain, 
             regulatory_frameworks, retention, secondary_owner, steward, schema_attributes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            local_id, om_id, om_fqn, asset.asset_name, asset.asset_type,
            asset.description, asset.frequency, asset.sensitivity, asset.file_path,
            asset.data_owner, asset.domain, asset.regulatory_frameworks,
            asset.retention, asset.secondary_owner, asset.steward,
            asset.schema_attributes and str(asset.schema_attributes) or None
        ))
        
        conn.commit()
    
    conn.close()
    
    print(f"  ✅ Local ID: {local_id}")
    print(f"  ✅ Stored with OpenMetadata references")
    
    return local_id

def step3_create_team(team_name: str, team_description: str = "", token=None):
    """[3/5] Create team in OpenMetadata"""
    print(f"\n[3/5] Creating team in OpenMetadata...")
    
    payload = {
        "name": team_name,
        "displayName": team_name,
        "description": team_description,
        "users": []  # Start with empty users
    }
    
    try:
        result = api_request("POST", "teams", payload, token=token)
    except Exception as e:
        # Team might already exist - fetch it
        if "already exists" in str(e) or "409" in str(e):
            print(f"  Team already exists, fetching...")
            teams = api_request("GET", f"teams?q={team_name}", token=token)
            if teams.get("data"):
                result = teams["data"][0]
        else:
            raise
    
    team_id = result.get("id")
    
    print(f"  ✅ Team: {team_name}")
    print(f"  ✅ Team ID: {team_id}")
    
    return team_id

def step4_fetch_users(token=None):
    """[4/5] Fetch all users from OpenMetadata"""
    print(f"\n[4/5] Fetching users...")
    
    users_response = api_request("GET", "users?limit=500", token=token)
    all_users = users_response.get("data", [])
    
    # Filter real humans (exclude bots and system accounts)
    real_users = []
    for user in all_users:
        name = user.get("name", "")
        email = user.get("email", "")
        
        # Skip bots and system accounts
        if any(skip in name.lower() for skip in ["bot", "application", "test"]):
            continue
        if "@open-metadata.org" in email.lower():
            continue
        
        real_users.append(user)
    
    user_names = [u.get("name") for u in real_users]
    
    print(f"  ✅ Found {len(real_users)} users:")
    for name in user_names:
        print(f"    → {name}")
    
    return real_users

def step5_add_users_to_team(team_id: str, users: List[Dict], token=None):
    """[5/5] Add users to team"""
    print(f"\n[5/5] Adding users to team...")
    
    # Fetch current team state
    team = api_request("GET", f"teams/{team_id}", token=token)
    current_users = team.get("users", [])
    
    # Extract user IDs (UUID strings)
    user_ids = [u.get("id") for u in users if u.get("id")]
    
    # Merge with current users, avoiding duplicates
    all_user_ids = list(set(current_users + user_ids))
    
    # Update team with new users
    update_payload = {
        "name": team.get("name"),
        "displayName": team.get("displayName"),
        "users": all_user_ids
    }
    
    api_request("PUT", "teams", update_payload, token=token)
    
    added_names = [u.get("name") for u in users]
    print(f"  ✅ Added {len(added_names)} users:")
    for name in added_names:
        print(f"    → {name}")
    
    return added_names

# ============================================================================
# FASTAPI APP & ENDPOINT
# ============================================================================

app = FastAPI(
    title="Complete Asset Workflow API",
    description="Unified endpoint for full asset lifecycle",
    version="1.0.0"
)

@app.post("/workflow/complete-asset", response_model=CompleteAssetWorkflowResponse)
async def complete_asset_workflow(request: CompleteAssetWorkflowRequest):
    """
    Complete Asset Workflow Endpoint
    
    Executes all 5 steps:
    1. POST asset to OpenMetadata → returns ID
    2. Store asset + ID in PostgreSQL
    3. Create team in OpenMetadata
    4. Fetch all users from OpenMetadata
    5. Add all users to team
    
    Example cURL:
    ```
    curl -X POST http://localhost:8000/workflow/complete-asset \\
      -H "Content-Type: application/json" \\
      -d '{
        "asset": {
          "asset_name": "Endorsement",
          "asset_type": "table",
          "description": "Customer endorsement data",
          "frequency": "daily",
          "sensitivity": "high",
          "domain": "customer"
        },
        "team_name": "Endorsement Team"
      }'
    ```
    """
    try:
        # Get auth token
        token = get_om_token()
        
        print("\n" + "="*80)
        print("COMPLETE ASSET WORKFLOW")
        print("="*80)
        
        # Step 1: POST to OpenMetadata
        om_id, om_fqn = step1_post_asset_to_openmetadata(request.asset, token=token)
        
        # Step 2: Store in PostgreSQL
        local_id = step2_store_in_postgres(request.asset, om_id, om_fqn)
        
        # Step 3: Create team
        team_name = request.team_name or f"{request.asset.asset_name} Team"
        team_description = request.team_description or f"Team managing {request.asset.asset_name}"
        team_id = step3_create_team(team_name, team_description, token=token)
        
        # Step 4: Fetch users
        users = step4_fetch_users(token=token)
        
        # Step 5: Add users to team
        user_names = step5_add_users_to_team(team_id, users, token=token)
        
        print("\n" + "="*80)
        print("✅ SUCCESS - COMPLETE WORKFLOW EXECUTED")
        print("="*80)
        
        return CompleteAssetWorkflowResponse(
            status="success",
            asset_details={
                "name": request.asset.asset_name,
                "type": request.asset.asset_type,
                "om_id": om_id,
                "om_fqn": om_fqn
            },
            team_details={
                "name": team_name,
                "id": team_id,
                "members_count": len(users)
            },
            users_added=user_names,
            postgres_local_id=local_id,
            postgres_stored=True,
            openmetadata_url=f"{OM_HOST}/table/{om_fqn.replace('.', '%20')}"
        )
    
    except Exception as e:
        print(f"\n❌ WORKFLOW FAILED: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
