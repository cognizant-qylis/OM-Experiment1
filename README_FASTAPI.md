# OpenMetadata FastAPI - Asset Management API

A FastAPI-based REST API for managing assets with PostgreSQL storage. Every asset automatically receives a unique UUID that can be used for retrieval and updates.

## Features

- ✅ **FastAPI** framework for high-performance REST API
- ✅ **PostgreSQL** for persistent data storage
- ✅ **Unique UUIDs** automatically generated for each asset
- ✅ **CRUD Operations** - Create, Read, Update, Delete assets
- ✅ **Batch Operations** - Create multiple assets at once
- ✅ **Search & Filter** - By name, type, domain, sensitivity
- ✅ **Pagination** - List assets with skip/limit
- ✅ **SQLAlchemy ORM** - Type-safe database operations
- ✅ **Pydantic Validation** - Request/response validation
- ✅ **Auto-generated Docs** - Swagger UI and ReDoc

## Prerequisites

- Python 3.8+
- PostgreSQL 12+

## Installation

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Setup Database

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Then run the initial setup:

```bash
python initial_setup.py
```

This will:
- Create the PostgreSQL database
- Create all required tables

## Running the API

### Development Mode

```bash
python -m uvicorn main:app --reload
```

### Production Mode

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
```

The API will be available at: **http://localhost:8000**

## API Documentation

Interactive API documentation is available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Create Asset (POST)
```bash
curl -X POST http://localhost:8000/assets \
  -H "Content-Type: application/json" \
  -d '{
    "asset_name": "customers",
    "asset_type": "table",
    "description": "Customer data",
    "domain": "sales",
    "sensitivity": "PII"
  }'
```

**Response:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "asset_name": "customers",
  "asset_type": "table",
  "description": "Customer data",
  "domain": "sales",
  "sensitivity": "PII",
  "created_at": "2024-03-18T10:30:00",
  "updated_at": "2024-03-18T10:30:00"
}
```

### Get Asset by ID (GET)
```bash
curl http://localhost:8000/assets/550e8400-e29b-41d4-a716-446655440000
```

### List All Assets (GET)
```bash
curl http://localhost:8000/assets?skip=0&limit=10
```

### Filter Assets
```bash
# By type
curl http://localhost:8000/assets?asset_type=table

# By domain
curl http://localhost:8000/assets?domain=sales

# By sensitivity
curl http://localhost:8000/assets?sensitivity=PII
```

### Search Assets (GET)
```bash
curl "http://localhost:8000/assets/search/by-name?query=customer"
```

### Update Asset (PUT)
```bash
curl -X PUT http://localhost:8000/assets/550e8400-e29b-41d4-a716-446655440000 \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Updated customer data",
    "domain": "sales-analytics"
  }'
```

### Delete Asset (DELETE)
```bash
curl -X DELETE http://localhost:8000/assets/550e8400-e29b-41d4-a716-446655440000
```

### Create Multiple Assets (POST)
```bash
curl -X POST http://localhost:8000/assets/batch \
  -H "Content-Type: application/json" \
  -d '[
    {
      "asset_name": "customers",
      "asset_type": "table",
      "domain": "sales"
    },
    {
      "asset_name": "orders",
      "asset_type": "table",
      "domain": "sales"
    }
  ]'
```

## Project Structure

```
├── main.py                 # FastAPI application and routes
├── database.py             # PostgreSQL configuration
├── models.py               # SQLAlchemy models
├── schemas.py              # Pydantic validation schemas
├── initial_setup.py        # Database setup script
├── requirements.txt        # Python dependencies
├── .env                    # Environment variables (create from .env.example)
└── README_FASTAPI.md       # This file
```

## Data Model

### Asset Table

| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key (auto-generated) |
| asset_name | String | Name of the asset |
| asset_type | String | Type (table, database, schema, etc.) |
| description | Text | Asset description |
| frequency | String | Update frequency (daily, weekly, etc.) |
| sensitivity | String | Data sensitivity level (PII, Confidential, etc.) |
| file_path | String | File path if applicable |
| data_owner | String | Owner email/name |
| domain | String | Business domain |
| regulatory_frameworks | String | Applicable frameworks (GDPR, CCPA, etc.) |
| retention | String | Data retention policy |
| secondary_owner | String | Secondary owner email/name |
| steward | String | Data steward email/name |
| schema_attributes | JSON | Column/field definitions |
| metadata | JSON | Additional custom metadata |
| created_at | DateTime | Creation timestamp |
| updated_at | DateTime | Last update timestamp |

## Environment Configuration

Create `.env` file with:

```ini
DATABASE_URL=postgresql://postgres:password@localhost:5432/openmetadata
API_HOST=0.0.0.0
API_PORT=8000
API_RELOAD=true
LOG_LEVEL=info
```

## Example Usage with Python Requests

```python
import requests
import json

BASE_URL = "http://localhost:8000"

# Create an asset
response = requests.post(f"{BASE_URL}/assets", json={
    "asset_name": "customers",
    "asset_type": "table",
    "description": "Customer data table",
    "domain": "sales",
    "sensitivity": "PII"
})

asset = response.json()
asset_id = asset["id"]
print(f"Created asset with ID: {asset_id}")

# Get the asset
response = requests.get(f"{BASE_URL}/assets/{asset_id}")
print(json.dumps(response.json(), indent=2))

# Update the asset
requests.put(f"{BASE_URL}/assets/{asset_id}", json={
    "description": "Updated customer data"
})

# List all assets
response = requests.get(f"{BASE_URL}/assets?limit=5")
print(json.dumps(response.json(), indent=2))

# Delete the asset
requests.delete(f"{BASE_URL}/assets/{asset_id}")
```

## Docker Deployment (Optional)

With PostgreSQL in Docker:

```bash
# Start PostgreSQL
docker run -d \
  --name postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=openmetadata \
  -p 5432:5432 \
  postgres:15

# Run setup
python initial_setup.py

# Run API
python -m uvicorn main:app --reload
```

## Troubleshooting

### Database Connection Error
- Check PostgreSQL is running: `psql -U postgres -c "SELECT version();"`
- Verify DATABASE_URL in `.env`: `postgresql://username:password@host:port/dbname`
- Ensure database exists: `psql -l`

### Port Already in Use
```bash
# Use different port
python -m uvicorn main:app --port 8001
```

### Migration Issues
- Drop and recreate database: `dropdb openmetadata && createdb openmetadata`
- Rerun: `python initial_setup.py`

## Performance Tips

- Use pagination (limit ≤ 100) for large datasets
- Index frequently filtered columns in PostgreSQL
- Use connection pooling for production
- Enable query caching where appropriate

## Security Notes

- Use strong database passwords in production
- Enable HTTPS/TLS for API endpoints
- Implement authentication/authorization as needed
- Validate input with Pydantic schemas (already in place)
- Use environment variables for sensitive config

## License

Same as OpenMetadata project

## Support

For issues or questions, refer to the main OpenMetadata documentation.
