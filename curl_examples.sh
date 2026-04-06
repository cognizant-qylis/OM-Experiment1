#!/bin/bash

# OpenMetadata FastAPI - cURL Example Commands
# Make sure the API is running on http://localhost:8000

BASE_URL="http://localhost:8000"

echo "=================================="
echo "OpenMetadata FastAPI - cURL Examples"
echo "=================================="

# 1. Health Check
echo -e "\n[1] Health Check"
echo "Command:"
echo "curl http://localhost:8000/health"
curl http://localhost:8000/health -w "\n\n"

# 2. Create Asset
echo "[2] Create Asset"
echo "Command:"
echo 'curl -X POST http://localhost:8000/assets \'
echo '  -H "Content-Type: application/json" \'
echo '  -d '"'"'{...}'"'"
ASSET_ID=$(curl -X POST $BASE_URL/assets \
  -H "Content-Type: application/json" \
  -d '{
    "asset_name": "customers",
    "asset_type": "table",
    "description": "Customer data table",
    "domain": "sales",
    "sensitivity": "PII",
    "file_path": "/data/customers.csv",
    "data_owner": "john.doe@company.com"
  }' 2>/dev/null | jq -r '.id')

echo "Response:"
curl -X POST $BASE_URL/assets \
  -H "Content-Type: application/json" \
  -d '{
    "asset_name": "customers",
    "asset_type": "table",
    "description": "Customer data table",
    "domain": "sales",
    "sensitivity": "PII",
    "file_path": "/data/customers.csv",
    "data_owner": "john.doe@company.com"
  }' -w "\n\n" | jq '.'

echo "✓ Created asset with ID: $ASSET_ID"

# 3. Get Asset by ID
echo -e "\n[3] Get Asset by ID"
echo "Command:"
echo "curl http://localhost:8000/assets/$ASSET_ID"
echo ""
curl "$BASE_URL/assets/$ASSET_ID" -w "\n\n" | jq '.'

# 4. List Assets
echo "[4] List All Assets (with pagination)"
echo "Command:"
echo "curl 'http://localhost:8000/assets?skip=0&limit=10'"
echo ""
curl "$BASE_URL/assets?skip=0&limit=10" -w "\n\n" | jq '.'

# 5. Filter by Domain
echo "[5] Filter Assets by Domain"
echo "Command:"
echo "curl 'http://localhost:8000/assets?domain=sales'"
echo ""
curl "$BASE_URL/assets?domain=sales" -w "\n\n" | jq '.'

# 6. Filter by Sensitivity
echo "[6] Filter Assets by Sensitivity"
echo "Command:"
echo "curl 'http://localhost:8000/assets?sensitivity=PII'"
echo ""
curl "$BASE_URL/assets?sensitivity=PII" -w "\n\n" | jq '.'

# 7. Filter by Asset Type
echo "[7] Filter Assets by Type"
echo "Command:"
echo "curl 'http://localhost:8000/assets?asset_type=table'"
echo ""
curl "$BASE_URL/assets?asset_type=table" -w "\n\n" | jq '.'

# 8. Search by Name
echo "[8] Search Assets by Name"
echo "Command:"
echo "curl 'http://localhost:8000/assets/search/by-name?query=customer&limit=10'"
echo ""
curl "$BASE_URL/assets/search/by-name?query=customer&limit=10" -w "\n\n" | jq '.'

# 9. Get Assets by Type
echo "[9] Get Assets by Type"
echo "Command:"
echo "curl 'http://localhost:8000/assets/by-type/table'"
echo ""
curl "$BASE_URL/assets/by-type/table" -w "\n\n" | jq '.'

# 10. Update Asset
echo "[10] Update Asset"
echo "Command:"
echo "curl -X PUT http://localhost:8000/assets/$ASSET_ID \\"
echo '  -H "Content-Type: application/json" \'
echo '  -d '"'"'{...}'"'"
echo ""
curl -X PUT "$BASE_URL/assets/$ASSET_ID" \
  -H "Content-Type: application/json" \
  -d '{
    "description": "Updated customer data - comprehensive info",
    "data_owner": "new.owner@company.com"
  }' -w "\n\n" | jq '.'

# 11. Create Multiple Assets
echo "[11] Create Multiple Assets (Batch)"
echo "Command:"
echo "curl -X POST http://localhost:8000/assets/batch \\"
echo '  -H "Content-Type: application/json" \'
echo '  -d '"'"'[...]'"'"
echo ""
curl -X POST "$BASE_URL/assets/batch" \
  -H "Content-Type: application/json" \
  -d '[
    {
      "asset_name": "orders",
      "asset_type": "table",
      "domain": "sales"
    },
    {
      "asset_name": "inventory",
      "asset_type": "table",
      "domain": "inventory"
    }
  ]' -w "\n\n" | jq '.'

# 12. Delete Asset
echo "[12] Delete Asset"
echo "Command:"
echo "curl -X DELETE http://localhost:8000/assets/$ASSET_ID"
echo ""
curl -X DELETE "$BASE_URL/assets/$ASSET_ID" -w "\n\n"
echo "✓ Asset deleted"

echo -e "\n=================================="
echo "Examples completed!"
echo "=================================="
echo -e "\nAPI Documentation:"
echo "  Swagger UI: http://localhost:8000/docs"
echo "  ReDoc: http://localhost:8000/redoc"
