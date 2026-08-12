#!/usr/bin/env python3
"""
TruthMachine — Anomaly & Outlier Detector
Analyses ingested document vectors and text patterns for statistical anomalies.
"""
try:
    import pandas as pd
    from clickhouse_driver import Client
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.ensemble import IsolationForest
except ImportError as err:
    pd = None
    Client = None

# --- CONFIGURATION ---
DB_NAME = 'truth_machine'
TABLE_NAME = 'court_filings'

def run_analysis():
    if not pd or not Client:
        print("[!] Note: pandas, scikit-learn, or clickhouse_driver not installed in current environment.")
        print("[!] Install dependencies using: pip install -r requirements.txt")
        return

    print(f"[*] Connecting to database: {DB_NAME}...")

    try:
        client = Client('localhost', database=DB_NAME)
        
        # Pull the data
        query = f"SELECT case_id, raw_text FROM {TABLE_NAME}"
        data = client.execute(query)
        
        # Manually define columns to avoid library version errors
        df = pd.DataFrame(data, columns=['case_id', 'raw_text'])
    except Exception as e:
        print(f"[!] Connection or Query Error: {e}")
        return

    if df.empty:
        print("[!] The database is empty. Run processor.py first.")
        return

    print(f"[*] Analyzing {len(df)} documents for patterns...")

    # 1. TF-IDF Vectorization (Turning words into mathematical weights)
    # This identifies the "heavy" words in those 372k characters
    tfidf = TfidfVectorizer(stop_words='english', max_features=1000)
    matrix = tfidf.fit_transform(df['raw_text'])

    # 2. Isolation Forest (The Outlier Detector)
    # It looks for documents that are 'statistically distant' from the group
    model = IsolationForest(contamination=0.2, random_state=42)
    df['anomaly_score'] = model.fit_predict(matrix.toarray())

    # Map: -1 is an anomaly, 1 is normal
    df['result'] = df['anomaly_score'].map({1: 'Normal', -1: 'ANOMALY'})

    print("\n" + "="*30)
    print("      TRUTH MACHINE RESULTS")
    print("="*30)
    print(df[['case_id', 'result']])
    
    anomalies = df[df['result'] == 'ANOMALY']
    if not anomalies.empty:
        print("\n[!] HIGH-PRIORITY TARGETS DETECTED:")
        for cid in anomalies['case_id']:
            print(f"  -> {cid}")
    else:
        print("\n[+] All documents match the baseline pattern.")

if __name__ == "__main__":
    run_analysis()
