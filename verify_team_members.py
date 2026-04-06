#!/usr/bin/env python3
"""
Verify which users are in the Sales Team.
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
        raise RuntimeError(f"API Error {e.code}") from e


def om_login():
    """Authenticate."""
    encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
    result = api_request("POST", "users/login", {"email": OM_EMAIL, "password": encoded_pw})
    return result["accessToken"]


def get_team(token, team_name):
    """Get team details."""
    encoded_name = urllib.parse.quote(team_name.lower().replace(" ", "_"), safe="")
    team = api_request("GET", f"teams/name/{encoded_name}", token=token)
    return team


def main():
    token = om_login()
    
    print("="*80)
    print("VERIFY SALES TEAM MEMBERS")
    print("="*80)
    
    team = get_team(token, "Sales Team")
    users = team.get("users", [])
    
    print(f"\nTeam: {team.get('displayName')}")
    print(f"Total Members: {len(users)}\n")
    
    if not users:
        print("  [No users in team]")
    else:
        print("Members:")
        for i, user_id in enumerate(users, 1):
            print(f"  {i}. {user_id}")
    
    print(f"\n{'='*80}\n")


if __name__ == "__main__":
    main()
