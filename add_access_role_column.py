#!/usr/bin/env python3
"""Add access_role column to Endorsement table via API"""

import requests
import base64
import json

# OpenMetadata config
OM_URL = 'http://localhost:8585'
OM_EMAIL = 'admin@open-metadata.org'
OM_PASSWORD = 'admin'

print("=== Adding Access Role Column to Endorsement Table ===\n")

# Step 1: Login
print("[1] Authenticating...")
encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
login_response = requests.post(
    f'{OM_URL}/api/v1/users/login',
    json={"email": OM_EMAIL, "password": encoded_pw}
)
token = login_response.json().get("accessToken")
print("  ✓ Authenticated\n")

# Step 2: Get Endorsement table
print("[2] Fetching Endorsement table...")
headers = {'Authorization': f'Bearer {token}'}
table_response = requests.get(
    f'{OM_URL}/api/v1/tables?limit=100&fqn=data%20scanning.datascans.public.Endorsement',
    headers=headers
)

table = None
for t in table_response.json().get('data', []):
    if 'Endorsement' in t.get('name', ''):
        table = t
        break

if not table:
    print("  ✗ Endorsement table not found")
    exit(1)

table_id = table.get('id')
print(f"  ✓ Found Endorsement (ID: {table_id})\n")

# Step 3: Add new column
print("[3] Adding access_role column...")
new_column = {
    "name": "access_role",
    "dataType": "VARCHAR",
    "dataLength": 50,
    "description": "Access role for the column"
}

# Get existing columns
columns = table.get('columns', [])
print(f"  Current columns: {len(columns)}")

# Add new column
columns.append(new_column)
print(f"  Updated columns: {len(columns)}")

# Step 4: Update table with new column
print("\n[4] Updating table in OpenMetadata...")

update_payload = {
    "id": table_id,
    "name": table.get('name'),
    "displayName": table.get('displayName'),
    "description": table.get('description'),
    "columns": columns,
    "databaseSchema": table.get('databaseSchema')
}

update_response = requests.put(
    f'{OM_URL}/api/v1/tables/{table_id}',
    json=update_payload,
    headers={**headers, 'Content-Type': 'application/json'}
)

if update_response.status_code in [200, 201]:
    result = update_response.json()
    print("  ✓ Column added successfully!\n")
    print("=== Summary ===")
    print(f"Table: Endorsement")
    print(f"New Column: access_role (VARCHAR, 50)")
    print(f"Total Columns: {len(result.get('columns', []))}")
    print(f"\nColumns in table:")
    for col in result.get('columns', []):
        print(f"  • {col.get('name')} ({col.get('dataType')})")
else:
    print(f"  ✗ Failed! Status: {update_response.status_code}")
    print(f"  Error: {update_response.json().get('message', 'Unknown error')}")
