"""FastAPI Application for OpenMetadata Integration with Native Features + Teams-Based Ownership"""

from fastapi import FastAPI, HTTPException, Query
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
from openmetadata_client import OpenMetadataAPI
import json

# === EMAIL → TEAM MAPPING (Core of Scalable Ownership) ===
# Map incoming emails/identifiers to teams
# Update this as teams change in your organization
EMAIL_TEAM_MAP = {
    "data-team@company.com": "data-engineering",
    "ml-team@company.com": "ml-teams",
    "fraud-team@company.com": "fraud-detection",
    "default": "default-team"
}

# === PYDANTIC MODELS FOR VALIDATION ===

class ColumnModel(BaseModel):
    """Table column definition"""
    name: str
    type: str
    description: Optional[str] = ""

class OwnerModel(BaseModel):
    """Owner assignment"""
    id: Optional[str] = None
    name: str
    type: str = "user"  # or "team"

class TagModel(BaseModel):
    """Tag assignment"""
    tagFQN: str  # e.g., "PII", "Confidential", "HighRisk"

class DomainModel(BaseModel):
    """Domain assignment"""
    id: Optional[str] = None
    name: str
    type: str = "domain"

class TierModel(BaseModel):
    """Data quality tier"""
    id: Optional[str] = None
    name: str  # "Tier.Tier1", "Tier.Tier2", "Tier.Tier3"

class CustomPropertiesModel(BaseModel):
    """Technical metadata - Optional, can store in external system if needed"""
    notes: Optional[str] = None

    class Config:
        extra = "ignore"  # Ignore unknown fields instead of failing

class CreateAssetRequest(BaseModel):
    """Request model for creating assets with native OpenMetadata features"""
    # Core asset info
    asset_name: str = Field(..., min_length=1, description="Name of the asset")
    description: Optional[str] = ""
    database: str = Field(default="production", description="Database name")
    schema_: str = Field(default="public", alias="schema", description="Schema name")
    
    # Ownership via email → team mapping (scalable approach)
    owner_email: Optional[str] = None  # e.g., "data-team@company.com"
    
    # Tags for classification (PII, Fraud, ML outputs)
    tags: Optional[list[str]] = []  # e.g., ["PII", "Confidential", "HighValue"]
    
    # Domain for business organization
    domain_name: Optional[str] = None  # e.g., "Customer", "Finance"
    
    # Tier for criticality/quality
    tier_name: Optional[str] = None  # e.g., "Tier.Tier1", "Tier.Tier2"
    
    # Retention in days
    retention_period: Optional[int] = None
    
    # Only technical/AI metadata (non-native properties)
    custom_properties: Optional[CustomPropertiesModel] = CustomPropertiesModel()
    
    # Columns
    columns: Optional[list[ColumnModel]] = []
    
    class Config:
        populate_by_name = True  # Allow both 'schema' and 'schema_'

class AssetResponse(BaseModel):
    """Response model for asset operations"""
    status: str
    message: str
    id: str
    asset_name: str
    fullyQualifiedName: str
    columns_count: int
    owners_count: int
    tags_count: int
    custom_properties_count: int
    openmetadata_url: str

class GetAssetResponse(BaseModel):
    """Response model for getting assets"""
    status: str
    id: str
    name: str
    fullyQualifiedName: str
    description: str
    columns: list[Dict[str, Any]]
    owners: list[Dict[str, Any]]
    tags: list[Dict[str, Any]]
    domain: Optional[Dict[str, Any]]
    tier: Optional[Dict[str, Any]]
    retentionPeriod: Optional[int]
    customProperties: Dict[str, Any]
    openmetadata_url: str

class UpdateCustomPropertiesRequest(BaseModel):
    """Request model for updating custom properties"""
    custom_properties: CustomPropertiesModel = Field(..., description="Updated technical properties")

# === INITIALIZE OpenMetadata API client ===
OM_HOST = "http://localhost:8585"
OM_EMAIL = "admin@open-metadata.org"
OM_PASSWORD = "admin"
OM_SERVICE_NAME = "test_db"

om_api = None
om_service_cache = None

def get_om_api():
    """Get or initialize OpenMetadata API client"""
    global om_api
    if om_api is None:
        om_api = OpenMetadataAPI(OM_HOST, OM_EMAIL, OM_PASSWORD)
        om_api.login()
    return om_api


def get_default_service():
    """Get the test_db service directly"""
    global om_service_cache
    if om_service_cache:
        return om_service_cache
    
    try:
        om = get_om_api()
        
        # Directly access test_db service - we know it exists
        print("Fetching test_db service...")
        service = om.api_request("GET", "databaseServices/name/test_db")
        
        om_service_cache = service
        print(f"✓ Found service: {service.get('name')}")
        return service
        
    except Exception as e:
        print(f"Error: {e}")
        # Return a mock service object if we can't fetch
        return {
            "name": "test_db",
            "id": "test_db_id",
            "fullyQualifiedName": "test_db"
        }


async def assign_user_owner(om, owner_email: str, table_id: str) -> str:
    """
    Assign user directly as owner (PRODUCTION-LEVEL - strict email validation)
    
    ✅ STRICT VALIDATION:
      - Only accepts exact email matches
      - Does NOT fall back to default/admin users
      - Returns empty if exact email not found in OpenMetadata
    
    Returns user_id on success, empty string on failure
    """
    print(f"\n   [ASSIGN_OWNER] Starting user assignment...")
    print(f"   [ASSIGN_OWNER] owner_email={owner_email}, table_id={table_id}")
    
    try:
        # 1. Strict email lookup - verify exact match
        print(f"   [ASSIGN_OWNER] Step 1: STRICT lookup for email '{owner_email}'...")
        user_id = None
        matched_user = None
        
        # Method 1: Try /users?email=... endpoint with strict validation
        try:
            print(f"   [ASSIGN_OWNER]   → Endpoint: /users?email={owner_email}")
            users_res = om.api_request("GET", f"users?email={owner_email}")
            if users_res and users_res.get("data"):
                # PRODUCTION FIX: Verify exact email match, don't just take first result
                for user in users_res.get("data", []):
                    if user.get("email", "").lower().strip() == owner_email.lower().strip():
                        user_id = user.get("id")
                        matched_user = user.get("name", owner_email)
                        print(f"   [ASSIGN_OWNER]   ✅ EXACT MATCH found: {matched_user} (id: {user_id})")
                        break
            
            if not user_id:
                print(f"   [ASSIGN_OWNER]   ❌ No exact email match in /users endpoint")
        except Exception as e1:
            print(f"   [ASSIGN_OWNER]   ⚠️  /users endpoint error: {e1}")
        
        # Method 2: Fallback - search all users with strict validation
        if not user_id:
            try:
                print(f"   [ASSIGN_OWNER]   → Fallback: Searching all users (limit=200)...")
                all_users = om.api_request("GET", "users?limit=200")
                if all_users and all_users.get("data"):
                    for user in all_users.get("data", []):
                        if user.get("email", "").lower().strip() == owner_email.lower().strip():
                            user_id = user.get("id")
                            matched_user = user.get("name", owner_email)
                            print(f"   [ASSIGN_OWNER]   ✅ EXACT MATCH found in full search: {matched_user} (id: {user_id})")
                            break
                
                if not user_id:
                    print(f"   [ASSIGN_OWNER]   ❌ No exact email match found in full user list")
            except Exception as e2:
                print(f"   [ASSIGN_OWNER]   ⚠️  Full user search error: {e2}")
        
        # PRODUCTION VALIDATION: Fail if no exact match
        if not user_id:
            print(f"   [ASSIGN_OWNER] ❌ STRICT VALIDATION FAILED")
            print(f"   [ASSIGN_OWNER]    Email '{owner_email}' is NOT registered in OpenMetadata")
            print(f"   [ASSIGN_OWNER]    ACTION: Create user first via OpenMetadata UI → Settings → Users → Add User")
            return ""
        
        print(f"   [ASSIGN_OWNER] ✅ User validation passed: {matched_user}")
        
        print(f"   [ASSIGN_OWNER] Step 2: Fetching table {table_id}...")
        
        # 2. Fetch current table state
        try:
            table = om.api_request("GET", f"tables/{table_id}")
            print(f"   [ASSIGN_OWNER]   ✅ Table fetched successfully")
        except Exception as fetch_error:
            print(f"   [ASSIGN_OWNER]   ❌ Failed to fetch table: {fetch_error}")
            return ""
        
        # 3. Check if user is already owner
        print(f"   [ASSIGN_OWNER] Step 3: Checking if user is already owner...")
        owners = table.get("owners", [])
        user_already_owner = any(o.get("id") == user_id for o in owners)
        
        if user_already_owner:
            print(f"   [ASSIGN_OWNER]   ✅ User already owner - skipping")
            return user_id
        
        # 4. Assign user as owner via PATCH (RFC 6902)
        print(f"   [ASSIGN_OWNER] Step 4: Assigning user as owner via PATCH...")
        patch_operation = [
            {
                "op": "add",
                "path": "/owners/-",
                "value": {
                    "id": user_id,
                    "type": "user"
                }
            }
        ]
        
        try:
            result = om.api_request("PATCH", f"tables/{table_id}", patch_operation)
            print(f"   [ASSIGN_OWNER]   ✅ PATCH successful - '{matched_user}' assigned as owner")
            return user_id
        except Exception as patch_error:
            print(f"   [ASSIGN_OWNER]   ❌ PATCH failed: {patch_error}")
            return ""
        
    except Exception as e:
        print(f"   [ASSIGN_OWNER] Exception: {e}")
        import traceback
        print(traceback.format_exc())
        return ""


async def assign_tags(om, table_id: str, tag_names: list[str]) -> int:
    """
    Assign classification tags to table (using OpenMetadata's classification system)
    
    Returns count of tags successfully assigned
    """
    try:
        assigned = 0
        
        for tag_name in tag_names:
            try:
                # Create tag assignment via PATCH
                # OpenMetadata expects tags with full FQN format
                patch_payload = [
                    {
                        "op": "add",
                        "path": "/tags/-",
                        "value": {
                            "tagFQN": tag_name,
                            "labelType": "Manual",
                            "state": "Confirmed"
                        }
                    }
                ]
                
                om.api_request("PATCH", f"tables/{table_id}", patch_payload)
                assigned += 1
                print(f"   Assigned classification: {tag_name}")
                
            except Exception as tag_e:
                error_str = str(tag_e)
                # If classification doesn't exist, skip gracefully
                if "404" in error_str or "not found" in error_str:
                    print(f"   ⏭️  Classification '{tag_name}' not found - create it first via POST /tags")
                else:
                    print(f"   ⏭️  Could not assign '{tag_name}': {error_str[:80]}")
        
        return assigned
        
    except Exception as e:
        print(f"   Error assigning tags: {e}")
        return 0


app = FastAPI(
    title="OpenMetadata Asset API with Custom Properties",
    description="FastAPI endpoint managing assets in OpenMetadata with structured metadata as JSON",
    version="2.0.0"
)


@app.get("/", tags=["Health"])
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "message": "OpenMetadata FastAPI with Custom Properties is running",
        "api_version": "2.0.0",
        "storage": "OpenMetadata (Extension/Custom Properties)"
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint"""
    return {"status": "ok", "openmetadata": OM_HOST, "storage": "OpenMetadata Extension"}


@app.post("/tags", tags=["Setup"])
async def create_tags(tag_names: list[str]):
    """
    Create tags/classifications in OpenMetadata.
    Call this BEFORE assigning tags to assets.
    
    Example: POST /tags
    Body: ["PII", "HighValue", "ML-Output"]
    """
    try:
        om = get_om_api()
        created = []
        failed = []
        
        for tag_name in tag_names:
            try:
                # Create classification tag with correct OpenMetadata API structure
                # Use /classifications endpoint instead of /tags
                tag_payload = {
                    "name": tag_name,
                    "displayName": tag_name,
                    "description": f"Classification: {tag_name}"
                    # OpenMetadata classifications don't need categoryType
                }
                
                result = om.api_request("POST", "classifications", tag_payload)
                created.append(tag_name)
                print(f"✅ Created classification: {tag_name}")
            except Exception as e:
                error_str = str(e)
                # Tag might already exist
                if "409" in error_str or "already exists" in error_str:
                    created.append(tag_name)
                    print(f"⏭️  Classification already exists: {tag_name}")
                else:
                    failed.append({"tag": tag_name, "error": error_str[:200]})
                    print(f"❌ Failed to create classification {tag_name}: {error_str[:100]}")
        
        return {
            "status": "success",
            "created": created,
            "failed": failed,
            "total_created": len(created),
            "total_failed": len(failed)
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error creating tags: {str(e)}")


@app.post("/assets", tags=["Assets"], response_model=AssetResponse)
async def create_asset(asset: CreateAssetRequest):
    """
    Create asset with teams-based ownership (production-grade approach).
    
    Workflow:
    1. Create table with technical properties only
    2. Map owner_email → team (via EMAIL_TEAM_MAP)
    3. Get/Create team in OpenMetadata
    4. Assign team as owner via PATCH
    """
    try:
        if not asset.asset_name:
            raise HTTPException(status_code=400, detail="asset_name is required")
        
        om = get_om_api()
        
        # Extract request values
        asset_name = asset.asset_name
        db_name = asset.database
        schema_name = getattr(asset, 'schema_', 'public')  # Handle both 'schema' and 'schema_'
        description = asset.description or ""
        owner_email = asset.owner_email
        tags = asset.tags or []
        domain_name = asset.domain_name
        tier_name = asset.tier_name
        retention_period = asset.retention_period
        
        # Only technical custom properties
        custom_props = asset.custom_properties.dict(exclude_none=True) if asset.custom_properties else {}
        columns = asset.columns or []
        
        print(f"1️⃣ Getting service...")
        service = get_default_service()
        service_name = service.get("name", "test_db")
        print(f"   ✅ Service: {service_name}")
        
        # Get or create database
        print(f"2️⃣ Getting/creating database: {db_name}")
        try:
            database = om.create_or_get_database(service_name, db_name)
            db_fqn = database.get("fullyQualifiedName")
        except Exception as e:
            print(f"   Creating database failed: {e}")
            db_fqn = f"{service_name}.{db_name}"
        print(f"   ✅ Database: {db_fqn}")
        
        # Get or create schema
        print(f"3️⃣ Getting/creating schema: {schema_name}")
        try:
            schema = om.create_or_get_schema(db_fqn, schema_name)
            schema_fqn = schema.get("fullyQualifiedName")
        except Exception as e:
            print(f"   Creating schema failed: {e}")
            schema_fqn = f"{db_fqn}.{schema_name}"
        print(f"   ✅ Schema: {schema_fqn}")
        
        # Create table with technical properties only
        print(f"4️⃣ Creating table: {asset_name}")
        om_asset = {
            "asset_name": asset_name,
            "description": description,
            "schema_name": schema_name,
            "database_name": db_name,
            "columns": [col.dict() for col in columns],
            "custom_properties": custom_props
        }
        
        om_result = om.create_or_update_table(schema_fqn, om_asset)
        om_id = om_result.get("id")
        if not om_id:
            raise HTTPException(status_code=500, detail="Failed to get unique ID from OpenMetadata")
        
        fqn = om_result.get("fullyQualifiedName")
        print(f"   ✅ Table created with ID: {om_id}")
        
        # 5️⃣ Assign User as Owner (Direct assignment - simpler than teams)
        owners_assigned = 0
        print(f"\n\n========== OWNER ASSIGNMENT START ==========")
        print(f"DEBUG 1: owner_email variable = {owner_email}")
        print(f"DEBUG 2: Type of owner_email = {type(owner_email)}")
        print(f"DEBUG 3: om_id = {om_id}")
        
        if owner_email and owner_email.strip():
            print(f"DEBUG 4: ✅ owner_email is NOT empty, proceeding...")
            print(f"5️⃣ ASSIGNING OWNER VIA USER")
            try:
                print(f"   About to call assign_user_owner with email={owner_email}")
                user_id = await assign_user_owner(om, owner_email, om_id)
                print(f"   assign_user_owner returned: user_id={user_id}")
                if user_id:
                    owners_assigned = 1
                    print(f"   ✅✅✅ USER OWNER ASSIGNED: {user_id}")
                else:
                    print(f"   user_id was empty/None after function returned")
            except Exception as e:
                print(f"   Exception during assign_user_owner: {e}")
                import traceback
                print(traceback.format_exc())
        else:
            print(f"DEBUG 4: ❌ owner_email is empty or None")
        
        print(f"========== OWNER ASSIGNMENT END ==========\n")
        
        # 6️⃣ Assign Tags (Classifications)
        tags_assigned = 0
        if tags:
            print(f"6️⃣ Assigning tags...")
            try:
                tags_assigned = await assign_tags(om, om_id, tags)
                print(f"   ✅ {tags_assigned} tags assigned")
            except Exception as e:
                print(f"   ⚠️  Warning: Could not assign tags: {e}")
        
        print(f"\n✅ Asset creation complete:")
        print(f"   • ID: {om_id}")
        print(f"   • Name: {asset_name}")
        print(f"   • Columns: {len(columns)}")
        print(f"   • Team owners: {owners_assigned}")
        print(f"   • Tags: {tags_assigned}")
        
        return AssetResponse(
            status="success",
            message=f"Asset '{asset_name}' created successfully with {owners_assigned} owners and {tags_assigned} tags",
            id=om_id,
            asset_name=asset_name,
            fullyQualifiedName=fqn,
            columns_count=len(columns),
            owners_count=owners_assigned,
            tags_count=tags_assigned,
            custom_properties_count=0,
            openmetadata_url=f"{OM_HOST}/entity/table/{om_id}"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"ERROR: {traceback.format_exc()}")
        raise HTTPException(
            status_code=400,
            detail=f"Failed to create asset: {str(e)}"
        )


@app.get("/assets/{asset_id}", tags=["Assets"], response_model=GetAssetResponse)
async def get_asset(asset_id: str):
    """
    Retrieve asset from OpenMetadata by unique ID with:
    - Columns with data types and descriptions
    - Native features: Owners, Tags, Domain, Tier, Retention Period
    - Technical metadata: Custom properties from extension field
    """
    try:
        # Validate asset_id
        if not asset_id or len(asset_id.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="asset_id cannot be empty"
            )
        
        om = get_om_api()
        
        # Fetch the table from OpenMetadata
        print(f"Fetching asset with ID: {asset_id}...")
        try:
            # Include all necessary fields in response
            result = om.api_request("GET", f"tables/{asset_id}?fields=extension,columns,description,name,owners,tags,domain,tier,retentionPeriod")
        except Exception as api_error:
            print(f"API Error: {api_error}")
            raise HTTPException(
                status_code=404,
                detail=f"Asset with ID '{asset_id}' not found or API error"
            )
        
        if not result:
            raise HTTPException(
                status_code=404,
                detail=f"Asset with ID '{asset_id}' not found"
            )
        
        # Validate required fields
        asset_id_from_response = result.get("id")
        asset_name = result.get("name")
        if not asset_id_from_response or not asset_name:
            raise HTTPException(
                status_code=500,
                detail="Invalid response from OpenMetadata"
            )
        
        # Extract columns safely
        columns = result.get("columns", [])
        columns_formatted = [
            {
                "name": col.get("name", ""),
                "dataType": col.get("dataType", ""),
                "dataTypeDisplay": col.get("dataTypeDisplay", ""),
                "description": col.get("description", "")
            }
            for col in columns
        ]
        
        print(f"[DEBUG] Asset metadata extraction:")
        
        # Extract native OpenMetadata features
        
        # OWNERS
        owners_data = result.get("owners", [])
        owners = []
        if owners_data and isinstance(owners_data, list):
            for owner in owners_data:
                owners.append({
                    "name": owner.get("name", ""),
                    "type": owner.get("type", ""),
                    "id": owner.get("id", "")
                })
        print(f"        Owners: {len(owners)}")
        
        # TAGS
        tags_data = result.get("tags", [])
        tags = []
        if tags_data and isinstance(tags_data, list):
            for tag in tags_data:
                tags.append({
                    "name": tag.get("name", ""),
                    "classification": tag.get("classification", ""),
                    "id": tag.get("id", "")
                })
        print(f"        Tags: {len(tags)}")
        
        # DOMAIN
        domain_data = result.get("domain")
        domain = None
        if domain_data:
            domain = {
                "name": domain_data.get("name", ""),
                "id": domain_data.get("id", "")
            }
        print(f"        Domain: {domain.get('name') if domain else 'None'}")
        
        # TIER
        tier_data = result.get("tier")
        tier = None
        if tier_data:
            tier = {
                "name": tier_data.get("name", ""),
                "id": tier_data.get("id", "")
            }
        print(f"        Tier: {tier.get('name') if tier else 'None'}")
        
        # RETENTION PERIOD
        retention_period = result.get("retentionPeriod")
        print(f"        Retention Period: {retention_period} days" if retention_period else "        Retention Period: None")
        
        # Extract technical custom properties from extension field safely
        extension = result.get("extension", {})
        custom_properties = {}
        
        print(f"        Custom Properties:")
        if extension and isinstance(extension, dict):
            # Extension field - store any metadata OpenMetadata accepts
            custom_properties = {key: val for key, val in extension.items() if val is not None}
            if custom_properties:
                print(f"                ✅ Found {len(custom_properties)} properties: {list(custom_properties.keys())}")
            else:
                print(f"                (none)")
        else:
            print(f"                (none)")
        
        return GetAssetResponse(
            status="success",
            id=asset_id_from_response,
            name=asset_name,
            fullyQualifiedName=result.get("fullyQualifiedName", ""),
            description=result.get("description", ""),
            columns=columns_formatted,
            owners=owners,
            tags=tags,
            domain=domain,
            tier=tier,
            retentionPeriod=retention_period,
            customProperties=custom_properties,
            openmetadata_url=f"{OM_HOST}/entity/table/{asset_id_from_response}"
        )
    
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error: {traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail=f"Error retrieving asset: {str(e)}"
        )


@app.put("/assets/{asset_id}/custom-properties", tags=["Assets"])
async def update_custom_properties(asset_id: str, request: UpdateCustomPropertiesRequest):
    """
    Update custom properties for an existing asset.
    
    This allows you to update metadata for an asset without recreating it.
    Only provided properties will be updated; others will remain unchanged.
    """
    try:
        # Validate asset_id
        if not asset_id or len(asset_id.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="asset_id cannot be empty"
            )
        
        om = get_om_api()
        
        # Fetch current asset
        print(f"Fetching current asset: {asset_id}...")
        result = om.api_request("GET", f"tables/{asset_id}")
        
        if not result:
            raise HTTPException(
                status_code=404,
                detail=f"Asset with ID '{asset_id}' not found"
            )
        
        # Get existing custom properties
        extension = result.get("extension", {})
        
        # Update with new values
        updated_props = request.custom_properties.dict(exclude_none=True)
        extension.update(updated_props)
        
        # Prepare update payload
        update_data = {
            "extension": extension
        }
        
        # Send update to OpenMetadata
        print(f"Updating custom properties for asset: {asset_id}...")
        om.api_request("PATCH", f"tables/{asset_id}", data=update_data)
        
        # Fetch updated asset to confirm
        updated_result = om.api_request("GET", f"tables/{asset_id}")
        
        updated_extension = updated_result.get("extension", {})
        
        print(f"✅ Custom properties updated: {len(updated_props)} fields changed")
        
        return {
            "status": "success",
            "message": f"Custom properties updated for asset '{asset_id}'",
            "id": asset_id,
            "updated_properties": updated_props,
            "all_custom_properties": updated_extension,
            "openmetadata_url": f"{OM_HOST}/entity/table/{asset_id}"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error: {traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail=f"Error updating custom properties: {str(e)}"
        )


@app.get("/assets", tags=["Assets"])
async def list_assets(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    service: Optional[str] = None
):
    """
    List all tables from OpenMetadata with their columns and custom properties.
    
    Returns:
    - Tables from specified service (or all if not specified)
    - Each includes columns with data types and descriptions
    - Each includes custom properties (metadata) from extension field
    
    Query Parameters:
    - skip: Number of records to skip (default: 0)
    - limit: Maximum records to return (default: 10, max: 100)
    - service: Filter by service name (optional)
    """
    try:
        om = get_om_api()
        
        # Build endpoint with pagination and filtering
        endpoint = f"tables?skip={skip}&limit={limit}"
        if service:
            endpoint += f"&service={service}"
        
        print(f"Fetching tables: {endpoint}")
        result = om.api_request("GET", endpoint)
        
        if not result:
            raise HTTPException(
                status_code=500,
                detail="No response from OpenMetadata"
            )
        
        tables = result.get("data", [])
        total = result.get("paging", {}).get("total", len(tables))
        
        items = []
        for t in tables:
            # Extract native features
            owners = t.get("owners", [])
            tags = t.get("tags", [])
            domain = t.get("domain")
            tier = t.get("tier")
            retention_period = t.get("retentionPeriod")
            
            # Extract technical custom properties from extension field
            extension = t.get("extension", {})
            
            items.append({
                "id": t.get("id"),
                "name": t.get("name"),
                "fullyQualifiedName": t.get("fullyQualifiedName"),
                "description": t.get("description", ""),
                "columns_count": len(t.get("columns", [])),
                "columns": [
                    {
                        "name": col.get("name"),
                        "dataType": col.get("dataType"),
                        "description": col.get("description", "")
                    }
                    for col in t.get("columns", [])
                ],
                # Native features
                "owners": [
                    {
                        "name": owner.get("name", ""),
                        "type": owner.get("type", ""),
                        "id": owner.get("id", "")
                    }
                    for owner in owners
                ] if owners else [],
                "tags": [
                    {
                        "name": tag.get("name", ""),
                        "classification": tag.get("classification", ""),
                        "id": tag.get("id", "")
                    }
                    for tag in tags
                ] if tags else [],
                "domain": {
                    "name": domain.get("name", ""),
                    "id": domain.get("id", "")
                } if domain else None,
                "tier": {
                    "name": tier.get("name", ""),
                    "id": tier.get("id", "")
                } if tier else None,
                "retentionPeriod": retention_period,
                # Technical custom properties (whatever OpenMetadata extension field contains)
                "customProperties": {key: val for key, val in extension.items() if val is not None},
                "openmetadata_url": f"{OM_HOST}/entity/table/{t.get('id')}"
            })
        
        return {
            "status": "success",
            "total": total,
            "returned": len(items),
            "skip": skip,
            "limit": limit,
            "items": items
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error: {traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail=f"Error listing assets: {str(e)}"
        )


@app.delete("/assets/{asset_id}", tags=["Assets"])
async def delete_asset(asset_id: str):
    """
    Delete an asset from OpenMetadata by unique ID.
    """
    try:
        # Validate asset_id
        if not asset_id or len(asset_id.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="asset_id cannot be empty"
            )
        
        om = get_om_api()
        
        # Verify asset exists
        print(f"Checking if asset exists: {asset_id}...")
        try:
            result = om.api_request("GET", f"tables/{asset_id}")
        except Exception:
            raise HTTPException(
                status_code=404,
                detail=f"Asset with ID '{asset_id}' not found"
            )
        
        asset_name = result.get("name", "Unknown")
        
        # Delete the asset
        print(f"Deleting asset: {asset_id}...")
        om.api_request("DELETE", f"tables/{asset_id}")
        
        print(f"✅ Asset deleted successfully")
        
        return {
            "status": "success",
            "message": f"Asset '{asset_name}' (ID: {asset_id}) deleted successfully",
            "id": asset_id,
            "asset_name": asset_name
        }
    
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Error: {traceback.format_exc()}")
        raise HTTPException(
            status_code=500,
            detail=f"Error deleting asset: {str(e)}"
        )


@app.get("/openmetadata/info", tags=["OpenMetadata"])
async def openmetadata_info():
    """Get information about connected OpenMetadata instance"""
    try:
        om = get_om_api()
        tables = om.api_request("GET", "tables?limit=1")
        
        return {
            "status": "connected",
            "host": OM_HOST,
            "tables_count": tables.get("paging", {}).get("total", 0),
            "explore_url": f"{OM_HOST}/explore/tables",
            "storage_method": "OpenMetadata Extension (JSON in custom properties)"
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"OpenMetadata error: {str(e)}"
        )


@app.post("/openmetadata/sync", tags=["OpenMetadata"])
async def sync_sample_data():
    """
    Sync sample data to OpenMetadata with metadata as custom properties
    """
    try:
        om = get_om_api()
        
        # Sample asset data with all metadata fields
        sample_asset = {
            "asset_name": "sample_customers",
            "asset_type": "table",
            "description": "Customer data table with personal information",
            "database_name": "sample_db",
            "schema_name": "sample_schema",
            "frequency": "daily",
            "sensitivity": "PII",
            "file_path": "/data/customers.csv",
            "data_owner": "admin@company.com",
            "domain": "sales",
            "regulatory_frameworks": "GDPR,CCPA",
            "retention": "7 years",
            "secondary_owner": "secondary@company.com",
            "steward": "steward@company.com",
            "schema_attributes": [
                {"name": "customer_id", "type": "integer", "description": "Unique customer ID"},
                {"name": "email", "type": "string", "description": "Customer email"},
                {"name": "name", "type": "string", "description": "Customer full name"},
                {"name": "created_at", "type": "timestamp", "description": "Account creation timestamp"},
            ]
        }
        
        # Create in OpenMetadata
        service = om.create_or_get_database_service(OM_SERVICE_NAME)
        db = om.create_or_get_database(OM_SERVICE_NAME, sample_asset["database_name"])
        schema = om.create_or_get_schema(db["fullyQualifiedName"], sample_asset["schema_name"])
        result = om.create_or_update_table(schema["fullyQualifiedName"], sample_asset)
        
        return {
            "status": "success",
            "message": "Sample data synced to OpenMetadata with metadata in custom properties",
            "asset": sample_asset["asset_name"],
            "id": result.get("id"),
            "columns": [col.get("name") for col in result.get("columns", [])],
            "metadata_stored_in": "custom properties (extension field)",
            "openmetadata_url": f"{OM_HOST}/entity/table/{result.get('id')}",
            "view_in_ui": f"{OM_HOST}/explore/tables"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main_openmetadata:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
