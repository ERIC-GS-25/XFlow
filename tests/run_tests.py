import os
import json
import pandas as pd
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from export import generate_sample_data
from validation import validate_dataset, detect_column_roles

SCHEMAS = ['customer', 'transaction', 'employee', 'inventory', 'sales', 'generic']
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
BASELINE_DIR = os.path.join(BASE_DIR, 'baselines')

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(BASELINE_DIR, exist_ok=True)

def create_datasets():
    print("Generating baseline datasets...")
    for schema in SCHEMAS:
        df = generate_sample_data(schema=schema, num_records=1000)
        
        csv_path = os.path.join(DATA_DIR, f"{schema}.csv")
        xlsx_path = os.path.join(DATA_DIR, f"{schema}.xlsx")
        
        df.to_csv(csv_path, index=False)
        df.to_excel(xlsx_path, index=False)
        
    # Create malformed file
    malformed_path = os.path.join(DATA_DIR, "malformed.csv")
    with open(malformed_path, "w") as f:
        f.write("col1,col2,col3\nval1,val2\nval1,val2,val3,val4\n")
        
    print("Datasets created.")

def generate_baselines():
    print("Generating baselines...")
    for schema in SCHEMAS:
        for ext in ['csv', 'xlsx']:
            file_path = os.path.join(DATA_DIR, f"{schema}.{ext}")
            
            # Simulate app.py ingestion
            if ext == 'csv':
                df = pd.read_csv(file_path, dtype=str)
            else:
                df = pd.read_excel(file_path, dtype=str, engine='openpyxl')
                
            roles = detect_column_roles(df)
            
            clean_df, invalid_df, metrics, error_summary, schema_type, confidence, matched_columns, explain_df = validate_dataset(df, roles)
            
            clean_metrics = {k: int(v) for k, v in metrics.items()}
            clean_errors = {k: int(v) for k, v in error_summary.items()}
            
            baseline = {
                'schema': schema,
                'extension': ext,
                'detected_schema': schema_type,
                'confidence': int(confidence),
                'metrics': clean_metrics,
                'error_summary': clean_errors,
                'roles': roles
            }
            
            base_path = os.path.join(BASELINE_DIR, f"{schema}_{ext}_baseline.json")
            with open(base_path, "w") as f:
                json.dump(baseline, f, indent=4)
                
    print("Baselines saved.")

if __name__ == "__main__":
    create_datasets()
    generate_baselines()
    print("Regression suite initialized successfully.")
