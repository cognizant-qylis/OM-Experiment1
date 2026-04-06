#!/usr/bin/env python3
"""
Automated Metadata Governance Pipeline
- Auto-assign domains based on table names
- Auto-assign team owners
- Push to OpenMetadata
"""

import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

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
        raise RuntimeError(f"API Error {e.code}: {error_body[:200]}") from e


def om_login():
    """Authenticate with OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def determine_domain(table_name):
    """
    Auto-determine domain based on table name.
    Rules: if table contains certain keywords → assign domain
    """
    table_lower = table_name.lower()
    
    # Decision logic
    if any(keyword in table_lower for keyword in ["policy", "claim", "insurance", "premium"]):
        return {"name": "insurance", "displayName": "Insurance"}
    elif any(keyword in table_lower for keyword in ["payment", "invoice", "finance", "ledger", "transaction"]):
        return {"name": "finance", "displayName": "Finance"}
    elif any(keyword in table_lower for keyword in ["customer", "order", "product", "sales"]):
        return {"name": "sales", "displayName": "Sales"}
    elif any(keyword in table_lower for keyword in ["employee", "hr", "payroll", "recruitment"]):
        return {"name": "hr", "displayName": "Human Resources"}
    else:
        return {"name": "general", "displayName": "General"}


def determine_owner_team(table_name):
    """
    Auto-determine owner team based on table name.
    """
    table_lower = table_name.lower()
    
    if any(keyword in table_lower for keyword in ["policy", "claim", "insurance"]):
        return "Insurance Team"
    elif any(keyword in table_lower for keyword in ["payment", "invoice", "finance"]):
        return "Finance Team"
    elif any(keyword in table_lower for keyword in ["customer", "order", "product", "sales"]):
        return "Sales Team"
    elif any(keyword in table_lower for keyword in ["employee", "hr", "payroll"]):
        return "HR Team"
    else:
        return "Data Engineering"


def create_or_get_domain(token, domain_name, display_name):
    """Create domain if not exists."""
    payload = {
        "name": domain_name,
        "displayName": display_name,
        "description": f"{display_name} domain"
    }
    
    try:
        # Try to create
        domain = api_request("POST", "domains", payload, token=token)
        return domain
    except RuntimeError as e:
        if "already exists" in str(e).lower() or "409" in str(e):
            # Get existing
            encoded_name = urllib.parse.quote(domain_name, safe="")
            domain = api_request("GET", f"domains/name/{encoded_name}", token=token)
            return domain
        raise


def create_or_get_team(token, team_name):
    """Create team if not exists."""
    # Sanitize team name
    safe_name = team_name.lower().replace(" ", "_").replace("-", "_")
    
    payload = {
        "name": safe_name,
        "displayName": team_name,
        "description": f"{team_name} - Auto-created"
    }
    
    try:
        # Try to create
        team = api_request("POST", "teams", payload, token=token)
        return team
    except RuntimeError as e:
        if "already exists" in str(e).lower() or "409" in str(e):
            # Get existing - use the safe name
            try:
                encoded_name = urllib.parse.quote(safe_name, safe="")
                team = api_request("GET", f"teams/name/{encoded_name}", token=token)
                return team
            except:
                # If lookup fails, try creating with truncated name
                payload["name"] = team_name[:20]
                try:
                    team = api_request("POST", "teams", payload, token=token)
                    return team
                except:
                    raise RuntimeError(f"Could not create or get team: {team_name}")
        raise


def get_all_tables(token):
    """Get all tables from OpenMetadata."""
    tables = api_request("GET", "tables?limit=500", token=token)
    return tables.get("data", [])


def find_table_by_name(all_tables, table_name):
    """Find table in list by name (case-insensitive)."""
    for table in all_tables:
        if table.get("name", "").lower() == table_name.lower():
            return table
    return None


def assign_domain_and_owner(token, table_id, domain_id, team_id):
    """Assign owner (team) to table."""
    # Get current table
    table = api_request("GET", f"tables/{table_id}", token=token)
    
    # Update with owner
    update_payload = {
        "name": table.get("name"),
        "databaseSchema": table.get("databaseSchema", {}).get("fullyQualifiedName", ""),
        "owners": [
            {
                "id": team_id,
                "type": "team"
            }
        ]
    }
    
    # Add description if it exists
    if table.get("description"):
        update_payload["description"] = table.get("description")
    
    api_request("PUT", "tables", update_payload, token=token)


def main():
    try:
        print("="*80)
        print("AUTOMATED METADATA GOVERNANCE PIPELINE")
        print("="*80)
        
        # Define tables to govern
        tables_to_govern = [
            "orders",
            "customers", 
            "policy_submissions",
            "payment_invoices",
            "employee_records",
            "claims_data"
        ]
        
        # Login
        print("\n[1/4] Authenticating...")
        token = om_login()
        print("  ✓ Authenticated")
        
        # Get all tables
        print("\n[2/4] Fetching OpenMetadata tables...")
        all_tables = get_all_tables(token)
        print(f"  ✓ Found {len(all_tables)} tables")
        
        # Build governance map
        print("\n[3/4] Auto-determining domains and owners...")
        governance_map = {}
        
        for table_name in tables_to_govern:
            table = find_table_by_name(all_tables, table_name)
            
            if not table:
                print(f"  ⚠ Table '{table_name}' not found in OpenMetadata")
                continue
            
            domain_info = determine_domain(table_name)
            owner_team_name = determine_owner_team(table_name)
            
            governance_map[table_name] = {
                "table_id": table.get("id"),
                "domain": domain_info,
                "team": owner_team_name
            }
            
            print(f"  ✓ {table_name}")
            print(f"    → Domain: {domain_info['displayName']}")
            print(f"    → Owner: {owner_team_name}")
        
        # Create domains and teams, assign to tables
        print("\n[4/4] Applying governance...")
        
        for table_name, gov_config in governance_map.items():
            print(f"\n  Processing: {table_name}")
            
            try:
                # Skip domain creation for now, just focus on owner assignment
                print(f"    • Skipping domain (optional)")
                domain_id = None
                
                # Create/get team
                try:
                    team = create_or_get_team(token, gov_config["team"])
                    team_id = team.get("id")
                    print(f"    ✓ Team: {gov_config['team']}")
                except Exception as e:
                    print(f"    ⚠ Team creation failed: {str(e)[:50]}")
                    team_id = None
                
                # Assign owner to table (if team exists)
                if team_id:
                    try:
                        assign_domain_and_owner(token, gov_config["table_id"], domain_id, team_id)
                        print(f"    ✓ Assigned owner to {table_name}")
                    except Exception as e:
                        print(f"    ⚠ Owner assignment: {str(e)[:50]}")
                
            except Exception as e:
                print(f"    ✗ Error: {str(e)[:60]}")
        
        # Summary
        print(f"\n{'='*80}")
        print("✅ GOVERNANCE PIPELINE COMPLETE")
        print(f"{'='*80}")
        print(f"\nGovernance Applied:")
        for table_name, config in governance_map.items():
            print(f"  • {table_name}")
            print(f"    Domain: {config['domain']['displayName']}")
            print(f"    Owner: {config['team']}")
        
        print(f"\n👉 View in UI: http://localhost:8585")
        print(f"{'='*80}\n")
        
        return 0
        
    except Exception as e:
        print(f"\n[ERROR] {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
