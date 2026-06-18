import pandas as pd
import numpy as np
import io
import zipfile
import datetime
import random

def generate_sample_data(schema='transaction', num_records=500):
    """Generates a deterministic sample dataset with common validation issues."""
    num_records = max(int(num_records), 0)
    if num_records == 0:
        return pd.DataFrame()

    rng = np.random.default_rng(random.randint(0, 10000))
    
    # Common Generators
    def gen_ids(prefix, count):
        return [f"{prefix}-{i:05d}" for i in range(1, count + 1)]
    
    def gen_dates(count):
        base_date = datetime.datetime.now()
        return [(base_date - datetime.timedelta(days=int(offset))).strftime("%Y-%m-%d") for offset in rng.integers(0, 365, size=count)]
        
    def gen_phones(count):
        digits = np.array(list("0123456789"))
        countries = rng.choice(['IN', 'SG', 'US'], count, p=[0.6, 0.2, 0.2])
        phones = []
        for c in countries:
            if c in ['IN', 'US']:
                phones.append("".join(rng.choice(digits, 10)))
            else:
                phones.append("".join(rng.choice(digits, 8)))
        return phones, countries

    def issue_count(rate):
        return min(num_records, max(1, int(num_records * rate)))
        
    # --- SCHEMA SPECIFIC DATA ---
    if schema == 'customer':
        customer_ids = gen_ids("CUST", num_records)
        dates = gen_dates(num_records)
        phones, _ = gen_phones(num_records)
        df = pd.DataFrame({
            'customer_id': customer_ids,
            'full_name': [f"User {i}" for i in range(num_records)],
            'email': [f"user{i}@example.com" for i in range(num_records)],
            'phone': phones,
            'city': rng.choice(['New York', 'London', 'Mumbai', 'Singapore', 'Sydney'], num_records),
            'signup_date': dates
        })
    elif schema == 'transaction':
        order_ids = gen_ids("ORD", num_records)
        dates = gen_dates(num_records)
        phones, countries = gen_phones(num_records)
        # REFERENCE_KEY with heavy repetition
        product_ids = rng.choice([f"PRD-{i:03d}" for i in range(1, 20)], num_records) 
        df = pd.DataFrame({
            'order_id': order_ids,
            'product_id': product_ids,
            'amount': np.round(rng.uniform(10, 5000, num_records), 2),
            'payment_mode': rng.choice(['UPI', 'CARD', 'NETBANKING', 'WALLET', 'CASH'], num_records),
            'phone_number': phones,
            'country_code': countries,
            'transaction_date': dates
        })
    elif schema == 'employee':
        emp_ids = gen_ids("EMP", num_records)
        dates = gen_dates(num_records)
        df = pd.DataFrame({
            'emp_id': emp_ids,
            'first_name': [f"FN_{i}" for i in range(num_records)],
            'last_name': [f"LN_{i}" for i in range(num_records)],
            'email': [f"emp{i}@company.com" for i in range(num_records)],
            'department': rng.choice(['Engineering', 'HR', 'Sales', 'Marketing', 'Finance'], num_records),
            'salary': np.round(rng.uniform(40000, 150000, num_records), 2),
            'join_date': dates
        })
    elif schema == 'sales':
        invoice_ids = gen_ids("INV", num_records)
        dates = gen_dates(num_records)
        df = pd.DataFrame({
            'invoice_id': invoice_ids,
            'date': dates,
            'product': rng.choice(['Laptop', 'Mouse', 'Keyboard', 'Monitor', 'Headset'], num_records),
            'quantity': rng.integers(1, 10, num_records),
            'price': np.round(rng.uniform(10, 1000, num_records), 2),
            'revenue': np.round(rng.uniform(10, 10000, num_records), 2)
        })
    elif schema == 'inventory':
        item_ids = gen_ids("ITM", num_records)
        dates = gen_dates(num_records)
        df = pd.DataFrame({
            'item_id': item_ids,
            'item_name': [f"Item {i}" for i in range(num_records)],
            'stock': rng.integers(0, 1000, num_records),
            'warehouse': rng.choice(['WH_North', 'WH_South', 'WH_East', 'WH_West'], num_records),
            'restock_date': dates
        })
    else: # generic
        ids = gen_ids("ID", num_records)
        df = pd.DataFrame({
            'record_id': ids,
            'category': rng.choice(['A', 'B', 'C', 'D'], num_records),
            'value1': np.round(rng.uniform(0, 100, num_records), 2),
            'value2': np.round(rng.uniform(0, 1000, num_records), 2),
            'status': rng.choice(['Active', 'Inactive', 'Pending'], num_records)
        })

    # --- Inject Errors ---
    
    # 1. Invalid Phones (Placeholder)
    phone_col = next((c for c in df.columns if 'phone' in c), None)
    if phone_col:
        invalid_phone_idx = rng.choice(df.index, issue_count(0.05), replace=False)
        df.loc[invalid_phone_idx, phone_col] = rng.choice(["0000000000", "12345", "9999999999"], len(invalid_phone_idx))
        
        # Missing Country Code
        if 'country_code' in df.columns:
            missing_cc_idx = rng.choice(df.index, issue_count(0.02), replace=False)
            df.loc[missing_cc_idx, 'country_code'] = np.nan
            
        # Wrong length
        wrong_len_idx = rng.choice(df.index, issue_count(0.03), replace=False)
        df.loc[wrong_len_idx, phone_col] = "1234567"
        
    # 2. Invalid Dates
    date_col = next((c for c in df.columns if 'date' in c), None)
    if date_col:
        invalid_date_idx = rng.choice(df.index, issue_count(0.03), replace=False)
        df.loc[invalid_date_idx, date_col] = "32-01-2025" # impossible date
        
    # 3. Invalid Email Format
    email_col = next((c for c in df.columns if 'email' in c), None)
    if email_col:
        invalid_email_idx = rng.choice(df.index, issue_count(0.04), replace=False)
        df.loc[invalid_email_idx, email_col] = "user@@domain.com"
        
    # 4. Missing Values (Random column)
    if len(df.columns) > 2:
        target_cols = [c for c in df.columns if not c.endswith('_id')]
        if target_cols:
            col_to_miss = rng.choice(target_cols)
            missing_idx = rng.choice(df.index, issue_count(0.02), replace=False)
            df.loc[missing_idx, col_to_miss] = np.nan

    # 5. Duplicates (UNIQUE_KEY)
    id_col = df.columns[0] # assuming first col is UNIQUE_KEY
    dup_idx = rng.choice(df.index, issue_count(0.01), replace=False)
    if len(dup_idx) > 0:
        duplicates = df.loc[dup_idx].copy()
        df = pd.concat([df, duplicates], ignore_index=True)
        
    # Shuffle
    df = df.sample(frac=1, random_state=42).reset_index(drop=True)
    return df

def convert_df_to_csv(df):
    if df is None:
        return b""
    return df.to_csv(index=False).encode('utf-8')

def create_zip_chunks(df, chunk_size):
    if df is None:
        df = pd.DataFrame()
    chunk_size = max(int(chunk_size), 1)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED, False) as zip_file:
        num_chunks = max(1, (len(df) + chunk_size - 1) // chunk_size)
        for i in range(num_chunks):
            chunk = df.iloc[i*chunk_size : (i+1)*chunk_size]
            csv_str = chunk.to_csv(index=False)
            zip_file.writestr(f"xflow_clean_data_part_{i+1:03d}.csv", csv_str)
    return zip_buffer.getvalue()

def generate_validation_report(metrics, error_summary, total_records, file_name="Dataset", schema_type="generic"):
    metrics = metrics or {}
    error_summary = error_summary or {}

    valid_records = int(metrics.get('Valid Records', 0) or 0)
    invalid_records = int(metrics.get('Invalid Records', 0) or 0)
    warnings_only = int(metrics.get('Warnings Only Records', 0) or 0)
    total_records = int(total_records or metrics.get('Total Records', valid_records + invalid_records) or 0)
    quality_score = int(metrics.get('Data Quality Score', 0) or 0)
    
    success_rate = (valid_records / total_records * 100) if total_records else 0
    error_rate = (invalid_records / total_records * 100) if total_records else 0

    active_errors = {err: int(count) for err, count in error_summary.items() if int(count or 0) > 0}
    duplicate_records = sum(count for err, count in active_errors.items() if "Duplicate" in err)

    if active_errors:
        top_issue, top_issue_count = max(active_errors.items(), key=lambda item: item[1])
        top_issue_line = f"The most frequent validation issue was '{top_issue}' with {top_issue_count:,} events."
    else:
        top_issue_line = "No validation issues were detected in this run."

    if quality_score >= 95:
        quality_observation = "Data quality is excellent and ready for downstream operational use."
    elif quality_score >= 80:
        quality_observation = "Data quality is usable, with targeted cleanup recommended before large-scale processing."
    else:
        quality_observation = "Data quality is below the recommended threshold and requires remediation before processing."

    lines = [
        "============================================================",
        "                 XFLOW VALIDATION REPORT                    ",
        "============================================================",
        f"Generated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"Dataset: {file_name}",
        f"Detected schema: {str(schema_type).upper()}",
        "",
        "METRICS",
        "------------------------------------------------------------",
        f"Total Records Processed: {total_records:,}",
        f"Perfectly Valid Records: {valid_records - warnings_only:,}",
        f"Valid (with Warnings):   {warnings_only:,}",
        f"Invalid Records:         {invalid_records:,}",
        f"Duplicate Events:        {duplicate_records:,}",
        f"Data Quality Score:      {quality_score} / 100",
        f"Validation Success Rate: {success_rate:.2f}%",
        f"Error Rate:              {error_rate:.2f}%",
        "",
        "EVENT BREAKDOWN BY SEVERITY",
        "------------------------------------------------------------"
    ]
    
    # Group by severity
    sev_groups = {'CRITICAL': [], 'ERROR': [], 'WARNING': [], 'INFO': []}
    for err, count in sorted(active_errors.items(), key=lambda item: item[1], reverse=True):
        sev = err.split(":")[0] if ":" in err else "INFO"
        if sev in sev_groups:
            sev_groups[sev].append(f"  - {err}: {count:,}")
            
    for sev in ['CRITICAL', 'ERROR', 'WARNING', 'INFO']:
        if sev_groups[sev]:
            lines.append(f"[{sev}]")
            lines.extend(sev_groups[sev])
            
    if not active_errors:
        lines.append("- No events found.")
        
    lines.extend([
        "",
        "EXECUTIVE SUMMARY",
        "------------------------------------------------------------",
        (
            f"Out of {total_records:,} records, {valid_records:,} passed validation "
            f"and {invalid_records:,} contained critical/error issues."
        ),
        top_issue_line,
        quality_observation,
        "",
        "NOTES",
        "------------------------------------------------------------",
        "Files are processed securely in-memory and are never permanently stored.",
        "Clean exports exclude records with critical or error validation issues.",
        "Invalid exports retain 'Validation Errors' column for audit and remediation.",
        "",
        "============================================================",
        "XFlow Enterprise Global Validation Platform"
    ])
    
    return "\n".join(lines).encode('utf-8')
