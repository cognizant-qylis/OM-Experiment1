# OpenMeta - Asset Management & Governance Pipeline

An enterprise-grade data asset management system built with OpenMetadata and FastAPI for automated governance, team management, and metadata orchestration.

## Features

- **Asset Management**: Create and manage data assets with rich metadata
- **Team Governance**: Automated team creation and user assignment
- **PostgreSQL Integration**: Persist asset metadata and governance records
- **OpenMetadata API**: Full integration with OpenMetadata for metadata management
- **FastAPI Endpoints**: RESTful API for asset operations
- **Automation Pipelines**: Orchestrate complex governance workflows

## Quick Start

### Prerequisites
- Python 3.8+
- PostgreSQL database
- OpenMetadata instance (running on localhost:8585)
- Docker & Docker Compose (optional)

### Installation

1. Clone the repository
```bash
git clone <repo-url>
cd OpenMeta
```

2. Create virtual environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies
```bash
pip install -r requirements.txt
```

4. Configure environment
```bash
cp .env.example .env
# Edit .env with your OpenMetadata and PostgreSQL credentials
```

### Running

#### Local Python
```bash
python main_openmetadata.py
```

#### FastAPI Server
```bash
python -m uvicorn main_openmetadata:app --reload
```

#### Docker Compose
```bash
docker-compose -f docker-compose-fastapi.yml up
```

## Project Structure

```
├── main_openmetadata.py              # Main application entry point
├── complete_asset_api_endpoint.py    # Complete asset workflow API
├── create_and_import_table.py        # Asset creation & import
├── auto_governance_pipeline.py       # Automated governance orchestration
├── enhanced_asset_workflow.py        # Advanced asset workflows
├── add_and_sync_metadata.py          # Metadata synchronization
├── enrich_tables_from_postgres.py    # Data enrichment pipeline
│
├── verify_team_members.py            # Team member verification
├── add_users_to_teams_v2.py          # User team management
├── list_all_teams.py                 # Team discovery
│
├── search_assets.py                  # Asset search & discovery
├── create_asset_explicit_location.py # Location-aware asset creation
├── import_databases_to_om.py         # Database import utilities
│
├── requirements.txt                  # Python dependencies
├── .env.example                      # Environment template
├── docker-compose-fastapi.yml        # FastAPI deployment config
└── docker-compose.yaml               # Full stack deployment
```

## Key Scripts

### Asset Management
- **complete_asset_api_endpoint.py**: All-in-one endpoint for asset creation, team setup, and user assignment
- **auto_governance_pipeline.py**: Orchestrate multi-step governance workflows
- **enhanced_asset_workflow.py**: Advanced asset creation with enrichment

### Team & User Management  
- **add_users_to_teams_v2.py**: Add users to teams via API
- **verify_team_members.py**: Verify team membership
- **list_all_teams.py**: Discover available teams

### Data Operations
- **import_databases_to_om.py**: Import databases into OpenMetadata
- **search_assets.py**: Search and filter assets
- **enrich_tables_from_postgres.py**: Enrich metadata from PostgreSQL

## API Integration

### OpenMetadata Configuration
Default configuration (update in `.env`):
- Host: `http://localhost:8585`
- Admin Email: `admin@open-metadata.org`
- Admin Password: `admin`

### PostgreSQL Configuration
Default configuration (update in `.env`):
- Host: `13.201.152.235`
- Port: `5432`
- Database: `postgres`
- User: `postgres`

## Environment Variables

See `.env.example` for available configuration options:
```
OM_HOST=http://localhost:8585
OM_EMAIL=admin@open-metadata.org
OM_PASSWORD=admin

PG_HOST=13.201.152.235
PG_PORT=5432
PG_DATABASE=postgres
PG_USER=postgres
PG_PASSWORD=<secure-password>
```

## Development

### Adding New Features
1. Create feature branch: `git checkout -b feature/my-feature`
2. Implement changes
3. Test thoroughly
4. Submit pull request

### Testing
```bash
# Run test scripts
python test_api_connection.py
python verify_team_members.py
```

## Troubleshooting

### Connection Issues
- Verify OpenMetadata is running on `localhost:8585`
- Check PostgreSQL connectivity
- Review `.env` configuration

### API Errors
- Enable debug logging in scripts
- Check OpenMetadata logs
- Verify authentication credentials

## License

[Add your license here]

## Support

For issues and questions, please [add support channel].
