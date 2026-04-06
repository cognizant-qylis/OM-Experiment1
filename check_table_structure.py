#!/usr/bin/env python3
import requests
import base64
import json

# OpenMetadata config
OM_URL = 'http://localhost:8585'
OM_EMAIL = 'admin@open-metadata.org'
OM_PASSWORD = 'admin'

print("=== Checking Existing Table Structure ===\n")

# Login
encoded_pw = base64.b64encode(OM_PASSWORD.encode()).decode()
login_response = requests.post(
    f'{OM_URL}/api/v1/users/login',
    json={"email": OM_EMAIL, "password": encoded_pw}
)
token = login_response.json().get("accessToken")
headers = {'Authorization': f'Bearer {token}'}

# Get a table from data scanning.datascans.public
response = requests.get(
    f'{OM_URL}/api/v1/tables?limit=100',
    headers=headers
)

print("Finding a table in data scanning.datascans.public...")
for table in response.json().get('data', []):
    fqn = table.get('fullyQualifiedName', '')
    if 'data scanning.datascans.public' in fqn:
        print(f"\nFound: {fqn}")
        print(f"Columns structure:")
        columns = table.get('columns', [])
        print(json.dumps(columns[:2], indent=2))
        break
