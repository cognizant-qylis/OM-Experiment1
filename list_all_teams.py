import requests
import base64

# OpenMetadata config
OM_URL = 'http://localhost:8585'
OM_USER = 'admin'
OM_PASSWORD = 'openmetadata'

# Login
auth_string = base64.b64encode(f'{OM_USER}:{OM_PASSWORD}'.encode()).decode()
headers = {
    'Authorization': f'Basic {auth_string}',
    'Content-Type': 'application/json'
}

response = requests.post(f'{OM_URL}/api/v1/users/login', json={}, headers=headers)
token = response.json().get('token')

# Get all teams
team_headers = {'Authorization': f'Bearer {token}'}
teams_response = requests.get(f'{OM_URL}/api/v1/teams?limit=100', headers=team_headers)

print('=== All OpenMetadata Teams ===\n')
teams_data = teams_response.json().get('data', [])
print(f'Total Teams: {len(teams_data)}\n')

for team in teams_data:
    print(f'Team: {team.get("name")} (ID: {team.get("id")})')
    print(f'  Type: {team.get("teamType")}')
    print(f'  Members: {len(team.get("users", []))}')
    if len(team.get("users", [])) > 0:
        for user in team.get("users", []):
            print(f'    - {user.get("name")}')
    print()
