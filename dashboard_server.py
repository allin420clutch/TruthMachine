#!/usr/bin/env python3
"""
TruthMachine — Web Dashboard Server
Zero-dependency Python HTTP server serving static dashboard files and exposing JSON endpoints to run pipelines.
"""
import http.server
import socketserver
import json
import urllib.parse
import subprocess
import sys
import os

PORT = 8080
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class DashboardHandler(http.server.BaseHTTPRequestHandler):
    def end_headers(self):
        # Enable CORS for developer ease
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        if path == '/' or path == '/index.html':
            self.serve_file('index.html', 'text/html')
        elif path == '/index.css':
            self.serve_file('index.css', 'text/css')
        elif path == '/dashboard.js':
            self.serve_file('dashboard.js', 'application/javascript')
        elif path == '/api/history':
            self.get_history()
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def do_POST(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path

        # Read POST body
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length).decode('utf-8') if content_length > 0 else ""
        
        try:
            body = json.loads(post_data) if post_data else {}
        except Exception:
            body = {}

        if path == '/api/query':
            self.handle_query(body)
        elif path == '/api/ingest':
            self.handle_ingest(body)
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def serve_file(self, filename, content_type):
        filepath = os.path.join(DIRECTORY, filename)
        if not os.path.exists(filepath):
            self.send_response(404)
            self.end_headers()
            self.wfile.write(f"File {filename} not found".encode('utf-8'))
            return
        
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.end_headers()
        with open(filepath, 'rb') as f:
            self.wfile.write(f.read())

    def get_history(self):
        # Read from local query cache history if any
        history_file = os.path.join(DIRECTORY, 'query_history.json')
        history_data = []
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r') as f:
                    history_data = json.load(f)
            except Exception:
                pass
        
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(history_data).encode('utf-8'))

    def handle_query(self, body):
        query = body.get('query', '').strip()
        source = body.get('source', 'all').strip()
        limit = int(body.get('limit', 10))

        if not query:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(json.dumps({'error': 'Query term is required'}).encode('utf-8'))
            return

        print(f"[*] API Query received: query='{query}', source='{source}', limit={limit}")
        
        # Invoke pipeline fetchers directly via Python imports
        try:
            from fetchers.opm_salaries import fetch_opm_salaries
            from fetchers.fec_finance import fetch_fec_contributions
            from fetchers.nonprofits import fetch_nonprofits
            from fetchers.usaspending import fetch_federal_spending

            records_dict = {}
            if source in ['all', 'opm']:
                records_dict['public_employees'] = fetch_opm_salaries(query, limit=limit)
            if source in ['all', 'fec']:
                # FEC contribution dates must be formatted as strings for JSON response
                fec_data = fetch_fec_contributions(query, limit=limit)
                for fd in fec_data:
                    if 'transaction_date' in fd:
                        fd['transaction_date'] = str(fd['transaction_date'])
                records_dict['campaign_finance'] = fec_data
            if source in ['all', 'nonprofit']:
                records_dict['nonprofit_orgs'] = fetch_nonprofits(query, limit=limit)
            if source in ['all', 'spending']:
                # Spend dates must be formatted as strings for JSON response
                spend_data = fetch_federal_spending(query, limit=limit)
                for sd in spend_data:
                    if 'start_date' in sd:
                        sd['start_date'] = str(sd['start_date'])
                    if 'end_date' in sd:
                        sd['end_date'] = str(sd['end_date'])
                records_dict['federal_spending'] = spend_data

            # Generate local indexing entries
            from pipeline import build_entity_index
            entity_index = build_entity_index(None, records_dict)
            
            # Format datetime objects inside records_dict for JSON serialization
            for key, list_recs in records_dict.items():
                for rec in list_recs:
                    for field, val in rec.items():
                        if isinstance(val, (datetime.datetime, datetime.date)):
                            rec[field] = str(val)
            
            for index_item in entity_index:
                if 'indexed_at' in index_item:
                    index_item['indexed_at'] = str(index_item['indexed_at'])

            response_data = {
                'records': records_dict,
                'entity_index': entity_index
            }

            # Update cache history
            self.save_to_history(query, source, len(entity_index))

            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response_data, default=str).encode('utf-8'))

        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(e)}).encode('utf-8'))

    def handle_ingest(self, body):
        query = body.get('query', '').strip()
        source = body.get('source', 'all').strip()
        limit = int(body.get('limit', 10))

        if not query:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(json.dumps({'error': 'Query term is required for ingestion'}).encode('utf-8'))
            return

        # We will execute pipeline.py as a subprocess and stream chunks of output back
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.send_header('Connection', 'keep-alive')
        self.end_headers()

        cmd = [sys.executable, 'pipeline.py', '--query', query, '--source', source, '--limit', str(limit)]
        
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=DIRECTORY
            )

            for line in iter(process.stdout.readline, ''):
                if line:
                    # SSE format: data: <content>\n\n
                    self.wfile.write(f"data: {line.strip()}\n\n".encode('utf-8'))
                    self.wfile.flush()
            
            process.stdout.close()
            process.wait()
            
            self.wfile.write(f"data: [COMPLETED] Ingestion pipeline finished with exit code {process.returncode}\n\n".encode('utf-8'))
            self.wfile.flush()

        except Exception as e:
            self.wfile.write(f"data: [ERROR] Failed to run ingestion pipeline: {e}\n\n".encode('utf-8'))
            self.wfile.flush()

    def save_to_history(self, query, source, entity_count):
        history_file = os.path.join(DIRECTORY, 'query_history.json')
        history_data = []
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r') as f:
                    history_data = json.load(f)
            except Exception:
                pass
        
        # Add new item
        history_data.insert(0, {
            'query': query,
            'source': source,
            'entities_found': entity_count,
            'timestamp': str(datetime.datetime.now())[:19]
        })
        
        # Cap history list
        history_data = history_data[:50]
        
        try:
            with open(history_file, 'w') as f:
                json.dump(history_data, f, indent=2)
        except Exception:
            pass

import datetime

def run():
    # Use ThreadingHTTPServer if available (Python 3.7+), otherwise standard HTTPServer
    server_class = getattr(http.server, 'ThreadingHTTPServer', http.server.HTTPServer)
    with server_class(("", PORT), DashboardHandler) as httpd:
        print(f"[+] TruthMachine Dashboard Web Server started at http://localhost:{PORT}")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[*] Shutting down dashboard server.")

if __name__ == '__main__':
    run()
