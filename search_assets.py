#!/usr/bin/env python3
"""
Search Assets in PostgreSQL
============================
Various ways to query and search for assets stored in the assets table.
"""

import psycopg2
from psycopg2.extras import RealDictCursor

PG_HOST = "13.201.152.235"
PG_PORT = 5432
PG_DATABASE = "postgres"
PG_USER = "postgres"
PG_PASSWORD = "CT2-PG@qylis#"

def get_connection():
    """Get PostgreSQL connection"""
    return psycopg2.connect(
        host=PG_HOST, port=PG_PORT, user=PG_USER, 
        password=PG_PASSWORD, database=PG_DATABASE
    )

# ============================================================================
# SEARCH METHODS
# ============================================================================

def search_by_name(asset_name):
    """Search asset by exact name"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE asset_name = %s;",
            (asset_name,)
        )
        results = cur.fetchall()
    conn.close()
    return results

def search_by_name_partial(pattern):
    """Search asset by partial name (LIKE search)"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE asset_name ILIKE %s;",
            (f"%{pattern}%",)
        )
        results = cur.fetchall()
    conn.close()
    return results

def search_by_om_id(om_id):
    """Search by OpenMetadata ID"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE om_id = %s;",
            (om_id,)
        )
        result = cur.fetchone()
    conn.close()
    return result

def search_by_local_id(local_id):
    """Search by Local ID (primary key)"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE local_id = %s;",
            (local_id,)
        )
        result = cur.fetchone()
    conn.close()
    return result

def search_by_domain(domain):
    """Search assets by domain"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE domain = %s ORDER BY created_at DESC;",
            (domain,)
        )
        results = cur.fetchall()
    conn.close()
    return results

def search_by_owner(data_owner):
    """Search assets by data owner"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE data_owner ILIKE %s ORDER BY created_at DESC;",
            (f"%{data_owner}%",)
        )
        results = cur.fetchall()
    conn.close()
    return results

def search_by_sensitivity(sensitivity_level):
    """Search assets by sensitivity level"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT * FROM assets WHERE sensitivity = %s ORDER BY created_at DESC;",
            (sensitivity_level,)
        )
        results = cur.fetchall()
    conn.close()
    return results

def search_all_assets():
    """Get all assets"""
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT local_id, asset_name, domain, data_owner, sensitivity, created_at FROM assets ORDER BY created_at DESC;"
        )
        results = cur.fetchall()
    conn.close()
    return results

def advanced_search(filters=None):
    """
    Advanced search with multiple filters
    
    Example filters:
    {
        "asset_name": "Endorsement",
        "domain": "customer",
        "sensitivity": "high",
        "data_owner": "finance"
    }
    """
    conn = get_connection()
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        query = "SELECT * FROM assets WHERE 1=1"
        params = []
        
        if filters:
            if filters.get("asset_name"):
                query += " AND asset_name ILIKE %s"
                params.append(f"%{filters['asset_name']}%")
            
            if filters.get("domain"):
                query += " AND domain = %s"
                params.append(filters['domain'])
            
            if filters.get("sensitivity"):
                query += " AND sensitivity = %s"
                params.append(filters['sensitivity'])
            
            if filters.get("data_owner"):
                query += " AND data_owner ILIKE %s"
                params.append(f"%{filters['data_owner']}%")
            
            if filters.get("frequency"):
                query += " AND frequency = %s"
                params.append(filters['frequency'])
        
        query += " ORDER BY created_at DESC;"
        
        cur.execute(query, params)
        results = cur.fetchall()
    conn.close()
    return results

# ============================================================================
# DEMO / USAGE EXAMPLES
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*80)
    print("ASSET SEARCH EXAMPLES")
    print("="*80)
    
    # 1. Get all assets
    print("\n[1] GET ALL ASSETS:")
    all_assets = search_all_assets()
    if all_assets:
        print(f"Found {len(all_assets)} assets:")
        for asset in all_assets:
            print(f"  • {asset['asset_name']:20} | Domain: {asset['domain']:15} | Owner: {asset['data_owner']}")
    else:
        print("  No assets found")
    
    # 2. Search by exact name
    print("\n[2] SEARCH BY NAME (Exact):")
    result = search_by_name("Endorsement")
    if result:
        print(f"  ✅ Found: {result[0]['asset_name']}")
        print(f"     OM ID: {result[0]['om_id']}")
        print(f"     Domain: {result[0]['domain']}")
    else:
        print("  ❌ Not found")
    
    # 3. Search by partial name
    print("\n[3] SEARCH BY PARTIAL NAME (LIKE):")
    results = search_by_name_partial("Inv")
    if results:
        print(f"  Found {len(results)} match(es):")
        for r in results:
            print(f"    • {r['asset_name']}")
    else:
        print("  No matches")
    
    # 4. Search by domain
    print("\n[4] SEARCH BY DOMAIN:")
    results = search_by_domain("customer")
    if results:
        print(f"  Found {len(results)} asset(s) in 'customer' domain:")
        for r in results:
            print(f"    • {r['asset_name']}")
    else:
        print("  No assets in this domain")
    
    # 5. Search by sensitivity
    print("\n[5] SEARCH BY SENSITIVITY:")
    results = search_by_sensitivity("high")
    if results:
        print(f"  Found {len(results)} asset(s) with HIGH sensitivity:")
        for r in results:
            print(f"    • {r['asset_name']}")
    else:
        print("  No assets with this sensitivity")
    
    # 6. Advanced search with multiple filters
    print("\n[6] ADVANCED SEARCH (Multiple Filters):")
    results = advanced_search({
        "domain": "finance",
        "sensitivity": "confidential"
    })
    if results:
        print(f"  Found {len(results)} asset(s) matching filters:")
        for r in results:
            print(f"    • {r['asset_name']} | {r['domain']} | {r['sensitivity']}")
    else:
        print("  No assets matching filters")
    
    # 7. Search by OpenMetadata ID
    print("\n[7] SEARCH BY OPENMETADATA ID:")
    result = search_by_om_id("280c01c4-0101-463f-bfb6-002818f42452")
    if result:
        print(f"  ✅ Found: {result['asset_name']}")
        print(f"     Local ID: {result['local_id']}")
        print(f"     FQN: {result['om_fqn']}")
    else:
        print("  ❌ Not found")
    
    print("\n" + "="*80 + "\n")
