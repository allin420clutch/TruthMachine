#!/usr/bin/env python3
import os
import hashlib
import subprocess
from datetime import datetime

try:
    import clickhouse_connect
except ImportError:
    clickhouse_connect = None

CH_HOST = 'localhost'
CH_DATABASE = 'truth_machine'
INPUT_DIR = './raw_pdfs'
OUTPUT_DIR = './processed_pdfs'

os.makedirs(INPUT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

if clickhouse_connect:
    try:
        client = clickhouse_connect.get_client(host=CH_HOST, database=CH_DATABASE)
    except Exception:
        client = None
else:
    client = None


def get_sha256(file_path):
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()

def process_pdf(file_name):
    input_path = os.path.join(INPUT_DIR, file_name)
    output_path = os.path.join(OUTPUT_DIR, f"ocr_{file_name}")
    file_hash = get_sha256(input_path)
    
    print(f"\n[*] FORCING ENGINE TO READ: {file_name}...")

    try:
        # --force-ocr makes the machine ignore existing junk and read the pixels
        subprocess.run([
            'ocrmypdf', 
            '--force-ocr', 
            '--sidecar', f'{output_path}.txt', 
            input_path, 
            output_path
        ], check=True)
        
        with open(f'{output_path}.txt', 'r') as f:
            raw_text = f.read()

        data_row = {
            'case_id': os.path.splitext(file_name)[0],
            'official_name': 'Research_Document',
            'court_location': 'Local_Archive',
            'jurisdiction': 'Non-Court',
            'judges': [],
            'prosecutors': [],
            'defense_attorneys': [],
            'cps_agents': [],
            'social_workers': [],
            'witnesses': [],
            'other_parties': [],
            'ruling_outcome': 'Unclassified',
            'recommendations': '',
            'actions_taken': [],
            'ruling_date': datetime.now().date(),
            'document_created_at': datetime.now(),
            'submitted_by': 'Admin',
            'source_url': 'Local',
            'document_hash': file_hash,
            'raw_text': raw_text,
            'text_vector': [0.0] * 384
        }

        if client:
            client.insert('court_filings', [list(data_row.values())], column_names=list(data_row.keys()))
            print(f"[+] SUCCESS: {file_name} ingested into database with {len(raw_text)} characters.")
        else:
            print(f"[+] PROCESSED (Offline Mode): {file_name} OCR completed with {len(raw_text)} characters.")
        
    except Exception as e:
        print(f"[!] Error processing {file_name}: {e}")


for file in os.listdir(INPUT_DIR):
    if file.lower().endswith(".pdf"):
        process_pdf(file)
