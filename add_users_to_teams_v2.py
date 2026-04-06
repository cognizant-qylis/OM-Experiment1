#!/usr/bin/env python3
"""
Add users to teams - CORRECTED VERSION
Uses direct user endpoint instead of team update.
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
        raise RuntimeError(f"API Error {e.code}: {error_body}") from e


def om_login():
    """Authenticate with OpenMetadata."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def get_all_users(token):
    """Get all users from OpenMetadata."""
    users = api_request("GET", "users?limit=100", token=token)
    return users.get("data", [])


def get_team(token, team_name):
    """Get team by name."""
    encoded_name = urllib.parse.quote(team_name.lower().replace(" ", "_"), safe="")
    team = api_request("GET", f"teams/name/{encoded_name}", token=token)
    return team


def add_user_to_team_direct(token, user_id, team_id):
    """Add user to team via user endpoint - PUT /users/{userId} with teams array."""
    try:
        # Get user first
        user = api_request("GET", f"users/{user_id}", token=token)
        
        # Get current teams
        teams = user.get("teams", [])
        team_ids = [t.get("id") if isinstance(t, dict) else str(t) for t in teams]
        
        # Check if already in team
        if team_id in team_ids:
            return user
        
        # Add team to user's teams list
        teams.append(team_id)
        
        # Update user
        update_payload = {
            "id": user.get("id"),
            "email": user.get("email"),
            "displayName": user.get("displayName"),
            "teams": teams
        }
        
        result = api_request("PUT", "users", update_payload, token=token)
        return result
    except Exception as e:
        raise e


def main():
    try:
        print("="*80)
        print("ADD USERS TO TEAMS (CORRECTED)")
        print("="*80)
        
        # Login
        print("\n[1/3] Authenticating...")
        token = om_login()
        print("  + Authenticated")
        
        # Get all users
        print("\n[2/3] Fetching users...")
        all_users = get_all_users(token)
        
        # Filter real users
        real_users = []
        for u in all_users:
            name = u.get("name", "").lower()
            email = u.get("email", "").lower()
            is_bot = any(x in name for x in ["bot", "application"])
            is_system = any(x in email for x in ["@open-metadata.org", "@openmetadata.org"])
            if not is_bot and not is_system:
                real_users.append(u)
        
        print(f"  + Real users: {len(real_users)}")
        for user in real_users:
            print(f"    → {user.get('name')} ({user.get('email')})")
        
        # Get team
        print(f"\n[3/3] Adding to Sales Team...")
        team = get_team(token, "Sales Team")
        team_id = team.get("id")
        
        added = 0
        for user in real_users:
            user_id = user.get("id")
            user_name = user.get("name")
            
            try:
                add_user_to_team_direct(token, user_id, team_id)
                print(f"    + {user_name}")
                added += 1
            except Exception as e:
                print(f"    x {user_name}: {str(e)[:60]}")
        
        print(f"\n{'='*80}")
        print(f"Result: {added} users added to Sales Team")
        print(f"{'='*80}\n")
        
        return 0
        
    except Exception as e:
        print(f"\n[ERROR] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
