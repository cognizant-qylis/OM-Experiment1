#!/usr/bin/env python3
"""
Reset PostgreSQL assets table for new schema.
"""

import psycopg2

PG_HOST = "13.201.152.235"
PG_PORT = 5432
PG_DATABASE = "postgres"
PG_USER = "postgres"
PG_PASSWORD = "CT2-PG@qylis#"

conn = psycopg2.connect(
    host=PG_HOST, port=PG_PORT, user=PG_USER, password=PG_PASSWORD, database=PG_DATABASE
)

with conn.cursor() as cur:
    # Drop existing table
    cur.execute("DROP TABLE IF EXISTS assets CASCADE;")
    conn.commit()
    print("Dropped old assets table")
    
    # Create new table with correct schema
    cur.execute("""
        CREATE TABLE assets (
            local_id VARCHAR(50) PRIMARY KEY,
            om_id VARCHAR(255),
            om_fqn VARCHAR(500),
            asset_name VARCHAR(255) NOT NULL,
            asset_type VARCHAR(50),
            description TEXT,
            frequency VARCHAR(50),
            sensitivity VARCHAR(50),
            file_path VARCHAR(500),
            data_owner VARCHAR(255),
            domain VARCHAR(100),
            regulatory_frameworks VARCHAR(500),
            retention VARCHAR(50),
            secondary_owner VARCHAR(255),
            steward VARCHAR(255),
            schema_attributes JSONB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    print("Created new assets table with correct schema")

conn.close()
