#!/bin/bash

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}================================================${NC}"
echo -e "${BLUE}OpenMetadata FastAPI - Quick Start Guide${NC}"
echo -e "${BLUE}================================================${NC}"

# Check if Python is installed
if ! command -v python &> /dev/null; then
    echo -e "${YELLOW}✗ Python is not installed${NC}"
    exit 1
fi

echo -e "\n${GREEN}✓ Python is installed${NC}"

# Check if pip is installed
if ! command -v pip &> /dev/null; then
    echo -e "${YELLOW}✗ pip is not installed${NC}"
    exit 1
fi

echo -e "${GREEN}✓ pip is installed${NC}"

# Install dependencies
echo -e "\n${BLUE}[1/5] Installing dependencies...${NC}"
pip install -r requirements.txt
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}✗ Failed to install dependencies${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Dependencies installed${NC}"

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo -e "\n${BLUE}[2/5] Creating .env file...${NC}"
    cp .env.example .env
    echo -e "${GREEN}✓ .env file created${NC}"
else
    echo -e "\n${BLUE}[2/5] .env file already exists${NC}"
fi

# Check PostgreSQL
echo -e "\n${BLUE}[3/5] Checking PostgreSQL...${NC}"

if command -v psql &> /dev/null; then
    echo -e "${GREEN}✓ PostgreSQL client found${NC}"
    
    # Try to connect to PostgreSQL
    psql -U postgres -c "SELECT 1" > /dev/null 2>&1
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ PostgreSQL is running and accessible${NC}"
    else
        echo -e "${YELLOW}! PostgreSQL is installed but not running${NC}"
        echo -e "${YELLOW}  Start PostgreSQL and try again${NC}"
        exit 1
    fi
else
    echo -e "${YELLOW}! PostgreSQL client not found${NC}"
    echo -e "${YELLOW}  Install PostgreSQL or use Docker:${NC}"
    echo -e "${YELLOW}  docker-compose -f docker-compose-fastapi.yml up${NC}"
fi

# Setup database
echo -e "\n${BLUE}[4/5] Setting up database...${NC}"
python initial_setup.py
if [ $? -ne 0 ]; then
    echo -e "${YELLOW}✗ Database setup failed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Database configured${NC}"

echo -e "\n${BLUE}[5/5] Ready to start API${NC}"

echo -e "\n${GREEN}================================================${NC}"
echo -e "${GREEN}✓ Setup completed successfully!${NC}"
echo -e "${GREEN}================================================${NC}"

echo -e "\n${BLUE}To start the API:${NC}"
echo -e "  ${YELLOW}python -m uvicorn main:app --reload${NC}"

echo -e "\n${BLUE}To test the API:${NC}"
echo -e "  ${YELLOW}python test_api.py${NC}"

echo -e "\n${BLUE}API Documentation:${NC}"
echo -e "  ${YELLOW}Swagger UI: http://localhost:8000/docs${NC}"
echo -e "  ${YELLOW}ReDoc: http://localhost:8000/redoc${NC}"

echo -e "\n${BLUE}Using Docker? Run:${NC}"
echo -e "  ${YELLOW}docker-compose -f docker-compose-fastapi.yml up${NC}"
