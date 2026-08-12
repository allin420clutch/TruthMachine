#!/usr/bin/env python3
"""
TruthMachine — Unified Public Records Pipeline Orchestrator
Ingests, indexes, and cross-references public taxpayer-funded data across:
- OPM Federal Employee Salaries
- FEC Campaign Finance & Contributions
- ProPublica IRS 990 Non-Profit Organizations
- USASpending.gov Federal Awards & Contracts
- Court Filings & Legal Documents
"""
import sys
import os
import argparse
import uuid
import datetime

try:
    import pandas as pd
except ImportError:
    pd = None

from fetchers.opm_salaries import fetch_opm_salaries, insert_opm_salaries
from fetchers.fec_finance import fetch_fec_contributions, insert_fec_contributions
from fetchers.nonprofits import fetch_nonprofits, insert_nonprofits
from fetchers.usaspending import fetch_federal_spending, insert_federal_spending

CH_HOST = 'localhost'
CH_DATABASE = 'truth_machine'

def get_clickhouse_client(host=CH_HOST, database=CH_DATABASE):
    try:
        import clickhouse_connect
        client = clickhouse_connect.get_client(host=host, database=database)
        print(f"[+] Connected to ClickHouse database '{database}' at {host}.")
        return client
    except Exception as e:
        print(f"[!] Note: ClickHouse database connection not active ({e}).")
        print("[!] Pipeline running in live fetch & cross-indexing mode.")
        return None

def init_db_schema(client, schema_path='truth_db_schema.sql'):
    if not client:
        return
    print(f"[*] Initializing database schema from {schema_path}...")
    if os.path.exists(schema_path):
        with open(schema_path, 'r') as f:
            sql_content = f.read()
        statements = [s.strip() for s in sql_content.split(';') if s.strip()]
        for stmt in statements:
            client.command(stmt)
        print("[+] Database schema successfully verified/initialized.")

def build_entity_index(client, records_dict):
    """
    Cross-reference ingested records across datasets into truth_machine.entity_index.
    """
    index_entries = []
    print("[*] Cross-referencing entities into global Entity Index...")
    
    for source_name, records in records_dict.items():
        for r in records:
            if source_name == 'public_employees':
                canonical = r.get('name')
                entity_type = 'individual'
                linked_id = r.get('record_id')
                details = f"Agency: {r.get('agency')} | Title: {r.get('job_title')} | Salary: ${r.get('salary', 0):,.2f}"
            elif source_name == 'campaign_finance':
                canonical = r.get('contributor_name') or r.get('candidate_name')
                entity_type = 'individual'
                linked_id = r.get('transaction_id')
                details = f"Recipient: {r.get('recipient_name')} | Amount: ${r.get('amount', 0):,.2f} | Employer: {r.get('contributor_employer')}"
            elif source_name == 'nonprofit_orgs':
                canonical = r.get('org_name')
                entity_type = 'organization'
                linked_id = r.get('ein')
                details = f"EIN: {r.get('ein')} | Rev: ${r.get('total_revenue', 0):,.2f} | Tax Status: {r.get('tax_status')}"
            elif source_name == 'federal_spending':
                canonical = r.get('recipient_name')
                entity_type = 'organization'
                linked_id = r.get('award_id')
                details = f"Awarding Agency: {r.get('awarding_agency')} | Amount: ${r.get('award_amount', 0):,.2f} | Type: {r.get('award_type')}"
            else:
                continue

            entity_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{canonical}-{entity_type}"))
            index_entries.append({
                'entity_id': entity_id,
                'canonical_name': str(canonical),
                'entity_type': entity_type,
                'linked_source': source_name,
                'linked_id': str(linked_id),
                'details': str(details),
                'indexed_at': datetime.datetime.now()
            })

    print(f"[+] Formatted {len(index_entries)} entity cross-index links.")
    
    if client and index_entries:
        try:
            col_names = list(index_entries[0].keys())
            data = [list(e.values()) for e in index_entries]
            client.insert('entity_index', data, column_names=col_names)
            print(f"[+] Saved {len(index_entries)} indexed entities to ClickHouse.")
        except Exception as e:
            print(f"[!] Error saving entity index to ClickHouse: {e}")

    return index_entries

def display_summary_report(records_dict, entity_index):
    print("\n" + "="*70)
    print("        TRUTH MACHINE PUBLIC RECORDS PIPELINE REPORT")
    print("="*70)
    
    total_recs = sum(len(recs) for recs in records_dict.values())
    print(f"Total Public Records Ingested: {total_recs}")
    for src, recs in records_dict.items():
        print(f"  - {src}: {len(recs)} records")
        
    print(f"Cross-Referenced Entity Links Created: {len(entity_index)}")
    print("-"*70)
    
    all_summary = []
    for src, recs in records_dict.items():
        for r in recs[:3]:
            name = r.get('name') or r.get('contributor_name') or r.get('org_name') or r.get('recipient_name')
            val = r.get('salary') or r.get('amount') or r.get('total_revenue') or r.get('award_amount') or 0.0
            val_str = f"${val:,.2f}" if isinstance(val, (int, float)) else str(val)
            all_summary.append((src, str(name)[:30], val_str))

    if pd is not None:
        df = pd.DataFrame(all_summary, columns=['Source', 'Target Entity', 'Key Amount'])
        print(df.to_string(index=False))
    else:
        print(f"{'Source':<20} | {'Target Entity':<30} | {'Key Amount':<15}")
        print("-" * 70)
        for src, ent, amt in all_summary:
            print(f"{src:<20} | {ent:<30} | {amt:<15}")

    print("="*70 + "\n")


def run_pipeline(query, source='all', host=CH_HOST, database=CH_DATABASE, limit=10):
    client = get_clickhouse_client(host=host, database=database)
    if client:
        init_db_schema(client)

    records_dict = {}

    if source in ['all', 'opm']:
        opm_recs = fetch_opm_salaries(query, limit=limit)
        records_dict['public_employees'] = opm_recs
        if client:
            insert_opm_salaries(client, opm_recs)

    if source in ['all', 'fec']:
        fec_recs = fetch_fec_contributions(query, limit=limit)
        records_dict['campaign_finance'] = fec_recs
        if client:
            insert_fec_contributions(client, fec_recs)

    if source in ['all', 'nonprofit']:
        np_recs = fetch_nonprofits(query, limit=limit)
        records_dict['nonprofit_orgs'] = np_recs
        if client:
            insert_nonprofits(client, np_recs)

    if source in ['all', 'spending']:
        sp_recs = fetch_federal_spending(query, limit=limit)
        records_dict['federal_spending'] = sp_recs
        if client:
            insert_federal_spending(client, sp_recs)

    entity_idx = build_entity_index(client, records_dict)
    display_summary_report(records_dict, entity_idx)

def main():
    parser = argparse.ArgumentParser(description="TruthMachine — Public Taxpayer-Funded Records Ingestion & Entity Cross-Indexing Pipeline")
    parser.add_argument("--query", "-q", type=str, required=True, help="Target entity, official name, agency, or organization to query across public records")
    parser.add_argument("--source", "-s", type=str, default="all", choices=["all", "opm", "fec", "nonprofit", "spending"], help="Specific public records dataset to query")
    parser.add_argument("--limit", "-l", type=int, default=10, help="Maximum number of records to pull per data connector")
    parser.add_argument("--host", type=str, default=CH_HOST, help="ClickHouse server hostname")
    parser.add_argument("--db", type=str, default=CH_DATABASE, help="ClickHouse database name")
    
    args = parser.parse_args()
    run_pipeline(query=args.query, source=args.source, host=args.host, database=args.db, limit=args.limit)

if __name__ == "__main__":
    main()
