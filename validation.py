import pandas as pd
import numpy as np
import re
import warnings
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.filterwarnings('ignore', message='.*Parsing dates.*')

# ── Schema Templates ──────────────────────────────────────────────────────────
SCHEMA_SIGNATURES = {
    'transaction': {'order_id', 'product_id', 'amount', 'payment_mode', 'transaction_date'},
    'customer':    {'customer_id', 'full_name', 'email', 'phone', 'phone_number', 'city', 'signup_date'},
    'employee':    {'emp_id', 'employee_id', 'first_name', 'last_name', 'email', 'department', 'salary', 'join_date', 'joining_date'},
    'sales':       {'invoice_id', 'date', 'product', 'quantity', 'price', 'revenue'},
    'inventory':   {'item_id', 'product_id', 'item_name', 'stock', 'warehouse', 'restock_date', 'last_restock_date'},
    'finance':     {'account_id', 'debit', 'credit', 'balance', 'transaction_date'},
}

COLUMN_ROLES = ['UNIQUE_KEY', 'REFERENCE_KEY', 'EMAIL', 'PHONE', 'DATE', 'NUMERIC', 'LOCATION', 'GENERIC']

SEVERITY_WEIGHTS = {'CRITICAL': 10, 'ERROR': 5, 'WARNING': 1, 'INFO': 0}

# ── Step 1: Normalize column names ────────────────────────────────────────────
def normalize_column_names(df):
    mapping = {}
    for col in df.columns:
        cleaned = str(col).lower().strip()
        cleaned = re.sub(r'\s+', '_', cleaned)
        mapping[col] = cleaned
    return df.rename(columns=mapping)

# ── Step 2: Sanitize values ───────────────────────────────────────────────────
def sanitize_dataframe(df):
    df_out = df.copy()
    null_tokens = {'', ' ', 'na', 'n/a', 'null', 'none', 'nan', 'NaN', '<NA>'}
    for col in df_out.columns:
        s = df_out[col].astype(str).str.strip()
        s = s.where(~s.str.lower().isin(null_tokens), other=np.nan)
        df_out[col] = s
    return df_out

# ── Role Detection ────────────────────────────────────────────────────────────
def detect_column_roles(df, user_overrides=None):
    if user_overrides is None:
        user_overrides = {}
    roles = {}
    for col in df.columns:
        if col in user_overrides and user_overrides[col] in COLUMN_ROLES:
            roles[col] = user_overrides[col]
            continue

        name = str(col).lower()
        non_null = df[col].dropna()
        nn = len(non_null)
        uniq = non_null.nunique()
        ratio = uniq / nn if nn > 0 else 0

        is_id    = name.endswith('_id') or name == 'id'
        is_email = 'email' in name
        is_phone = 'phone' in name or 'mobile' in name or 'contact_number' in name
        is_date  = 'date' in name or name.endswith('_at') or 'joining' in name
        is_num   = any(kw in name for kw in ('amount', 'salary', 'price', 'cost', 'revenue', 'quantity', 'stock', 'debit', 'credit', 'balance'))
        is_loc   = any(kw in name for kw in ('city', 'state', 'country', 'region', 'warehouse'))

        if is_id:
            roles[col] = 'UNIQUE_KEY' if ratio >= 0.95 else ('REFERENCE_KEY' if ratio < 0.5 else 'UNIQUE_KEY')
        elif is_email:
            roles[col] = 'EMAIL'
        elif is_phone:
            roles[col] = 'PHONE'
        elif is_date:
            roles[col] = 'DATE'
        elif is_num:
            roles[col] = 'NUMERIC'
        elif is_loc:
            roles[col] = 'LOCATION'
        else:
            roles[col] = 'GENERIC'
    return roles

# ── Schema Detection ──────────────────────────────────────────────────────────
def detect_schema(df):
    cols = set(df.columns)
    best, best_score, best_matched = 'unknown', 0, []
    for name, sig in SCHEMA_SIGNATURES.items():
        overlap = cols & sig
        score = int(len(overlap) / len(sig) * 100) if sig else 0
        if score > best_score:
            best, best_score, best_matched = name, score, sorted(overlap)
    if best_score < 40:
        best = 'generic' if cols else 'unknown'
        best_matched = []
    return best, best_score, best_matched

# ── Data Profiling ────────────────────────────────────────────────────────────
def generate_data_profile(df, roles):
    rows = []
    n = len(df)
    for col in df.columns:
        s = df[col]
        nn = s.dropna()
        row = {
            'Column': col,
            'Role': roles.get(col, 'GENERIC'),
            'Null %': round(s.isna().sum() / n * 100, 1) if n else 0,
            'Unique %': round(nn.nunique() / len(nn) * 100, 1) if len(nn) else 0,
            'Distinct': int(nn.nunique()),
            'Top Values': ', '.join(nn.value_counts().head(3).index.astype(str).tolist()),
        }
        # Numeric extras
        if roles.get(col) == 'NUMERIC':
            nums = pd.to_numeric(nn.astype(str).str.replace(',', ''), errors='coerce').dropna()
            if not nums.empty:
                row['Min'] = round(float(nums.min()), 2)
                row['Max'] = round(float(nums.max()), 2)
                row['Average'] = round(float(nums.mean()), 2)
            else:
                row['Min'] = '–'
                row['Max'] = '–'
                row['Average'] = '–'
        else:
            row['Min'] = '–'
            row['Max'] = '–'
            row['Average'] = '–'
        rows.append(row)
    return pd.DataFrame(rows)

# ── Schema Drift ──────────────────────────────────────────────────────────────
def detect_schema_drift(df, prev_schema):
    if not prev_schema:
        return None
    cur = set(df.columns)
    prev = set(prev_schema.keys())
    return {'added': sorted(cur - prev), 'removed': sorted(prev - cur), 'type_changes': []}

# ── Find Best Business Identifier ─────────────────────────────────────────────
def _find_identifier_col(vdf, norm_roles):
    """Return the column name of the best UNIQUE_KEY for record traceability."""
    for c, r in norm_roles.items():
        if r == 'UNIQUE_KEY' and c in vdf.columns:
            return c
    for c, r in norm_roles.items():
        if r == 'REFERENCE_KEY' and c in vdf.columns:
            return c
    return None

# ── Core Validation Engine ────────────────────────────────────────────────────
def validate_dataset(df, roles, fallback_country='India'):
    df_norm = normalize_column_names(df)
    df_norm = sanitize_dataframe(df_norm)
    df_norm = df_norm.dropna(how='all').reset_index(drop=True)

    empty_metrics = {
        'Total Records': 0, 'Valid Records': 0, 'Invalid Records': 0,
        'Warnings Only Records': 0, 'Validation Events': 0, 'Data Quality Score': 0
    }
    if df_norm.empty:
        return pd.DataFrame(), pd.DataFrame(), empty_metrics, {}, 'generic', 0, [], pd.DataFrame()

    norm_roles = detect_column_roles(df_norm, roles)
    total = len(df_norm)
    vdf = df_norm.copy()

    # Identifier column for traceability
    id_col = _find_identifier_col(vdf, norm_roles)

    row_events = [[] for _ in range(total)]
    error_summary = {}

    def add(idx, col, rule, expected, actual, fix, sev):
        row_events[idx].append({
            'column': col, 'rule': rule, 'expected': expected,
            'actual': str(actual)[:200], 'suggested_fix': fix, 'severity': sev
        })
        key = f"{sev}: {col} – {rule}"
        error_summary[key] = error_summary.get(key, 0) + 1

    # ── 1. UNIQUE_KEY ──
    for col in (c for c, r in norm_roles.items() if r == 'UNIQUE_KEY' and c in vdf.columns):
        nulls = vdf[col].isna()
        for i in nulls[nulls].index:
            add(i, col, 'Missing Unique Key', 'Non-null', 'Null', 'Provide a unique identifier', 'CRITICAL')
        duped = vdf.loc[~nulls].duplicated(subset=[col], keep=False)
        for i in duped[duped].index:
            add(i, col, 'Duplicate Value', 'Unique', vdf.at[i, col], 'Remove or fix duplicate', 'CRITICAL')

    # ── 2. REFERENCE_KEY ──
    for col in (c for c, r in norm_roles.items() if r == 'REFERENCE_KEY' and c in vdf.columns):
        for i in vdf[col].isna()[vdf[col].isna()].index:
            add(i, col, 'Missing Reference Key', 'Non-null', 'Null', 'Provide a reference value', 'WARNING')

    # ── 3. EMAIL ──
    email_re = re.compile(r'^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$')
    for col in (c for c, r in norm_roles.items() if r == 'EMAIL' and c in vdf.columns):
        for i in range(total):
            v = vdf.at[i, col]
            if pd.isna(v):
                add(i, col, 'Missing Email', 'Non-null', 'Null', 'Provide an email', 'WARNING')
            elif not email_re.match(str(v)):
                add(i, col, 'Invalid Email Format', 'user@domain.tld', v, 'Fix email format', 'ERROR')

    # ── 4. PHONE ──
    junk = {'123', '999', '1111', '98765', '12345'}
    for col in (c for c, r in norm_roles.items() if r == 'PHONE' and c in vdf.columns):
        for i in range(total):
            v = vdf.at[i, col]
            if pd.isna(v):
                add(i, col, 'Missing Phone', 'Non-null', 'Null', 'Provide a phone number', 'WARNING')
                continue
            digits = re.sub(r'\D', '', str(v))
            if digits in junk or (len(digits) > 0 and len(set(digits)) == 1):
                add(i, col, 'Placeholder Phone', 'Valid number', digits, 'Provide a real number', 'ERROR')
                continue
            cc = fallback_country.upper()
            if 'country_code' in vdf.columns and pd.notna(vdf.at[i, 'country_code']):
                cc = str(vdf.at[i, 'country_code']).upper().strip()
            is_in = 'IN' in cc or 'INDIA' in cc
            is_us = 'US' in cc or 'UNITED' in cc
            is_sg = 'SG' in cc or 'SINGAPORE' in cc
            if not (is_in or is_us or is_sg):
                add(i, col, 'Unvalidated Phone', 'Known country', cc, 'Country not recognised', 'INFO')
                continue
            if is_in and digits.startswith('91') and len(digits) == 12:
                digits = digits[2:]
            elif is_us and digits.startswith('1') and len(digits) == 11:
                digits = digits[1:]
            elif is_sg and digits.startswith('65') and len(digits) == 10:
                digits = digits[2:]
            req = 10 if (is_in or is_us) else 8
            if len(digits) != req:
                add(i, col, 'Invalid Phone Length', f'{req} digits', f'{len(digits)} digits', f'Phone must be {req} digits', 'ERROR')

    # ── 5. DATE ──
    for col in (c for c, r in norm_roles.items() if r == 'DATE' and c in vdf.columns):
        for i in range(total):
            v = vdf.at[i, col]
            if pd.isna(v):
                add(i, col, 'Missing Date', 'Non-null', 'Null', 'Provide a date', 'WARNING')
                continue
            try:
                parsed = pd.to_datetime(str(v), dayfirst=True)
                if parsed is pd.NaT:
                    raise ValueError
            except Exception:
                add(i, col, 'Invalid Date', 'Valid date', v, 'Provide a valid date (YYYY-MM-DD)', 'ERROR')

    # ── 6. NUMERIC ──
    for col in (c for c, r in norm_roles.items() if r == 'NUMERIC' and c in vdf.columns):
        for i in range(total):
            v = vdf.at[i, col]
            if pd.isna(v):
                add(i, col, 'Missing Numeric', 'Non-null', 'Null', 'Provide a number', 'WARNING')
                continue
            try:
                val = float(str(v).replace(',', '').strip())
                if val < 0 and any(kw in col for kw in ('amount', 'price', 'revenue', 'salary', 'stock')):
                    add(i, col, 'Negative Value', 'Non-negative', v, 'Value should not be negative', 'WARNING')
            except ValueError:
                add(i, col, 'Invalid Numeric', 'Number', v, 'Enter a valid number', 'ERROR')

    # ── 7. LOCATION + GENERIC ──
    for col in (c for c, r in norm_roles.items() if r in ('LOCATION', 'GENERIC') and c in vdf.columns):
        for i in vdf[col].isna()[vdf[col].isna()].index:
            add(i, col, 'Missing Value', 'Non-null', 'Null', 'Provide a value', 'WARNING')

    # ── Aggregate ──
    is_invalid = np.zeros(total, dtype=bool)
    has_warn   = np.zeros(total, dtype=bool)
    explain_rows = []

    for idx, evts in enumerate(row_events):
        # Build record_identifier
        if id_col and pd.notna(vdf.at[idx, id_col]):
            rec_id = str(vdf.at[idx, id_col])
        else:
            rec_id = f"Row {idx + 1}"

        for ev in evts:
            ev['row_index'] = idx
            ev['record_identifier'] = rec_id
            explain_rows.append(ev)
            if ev['severity'] in ('CRITICAL', 'ERROR'):
                is_invalid[idx] = True
            else:
                has_warn[idx] = True

    clean_df   = vdf[~is_invalid].copy()
    invalid_df = vdf[is_invalid].copy()

    # Error column on invalid rows
    error_texts = {}
    for ev in explain_rows:
        if ev['severity'] in ('CRITICAL', 'ERROR'):
            idx = ev['row_index']
            msg = f"[{ev['column']}] {ev['rule']}: expected {ev['expected']}, got {ev['actual']}. Fix: {ev['suggested_fix']}"
            error_texts.setdefault(idx, []).append(msg)
    invalid_df['Validation Errors'] = ''
    for idx, msgs in error_texts.items():
        if idx in invalid_df.index:
            invalid_df.at[idx, 'Validation Errors'] = ' | '.join(msgs)

    valid_n   = int((~is_invalid).sum())
    invalid_n = int(is_invalid.sum())
    warn_n    = int((~is_invalid & has_warn).sum())

    # ── Weighted Quality Score ──
    total_penalty = sum(SEVERITY_WEIGHTS.get(ev['severity'], 0) for ev in explain_rows)
    max_possible = total * 10  # worst case: every row has 1 CRITICAL
    if max_possible > 0:
        score = max(0, int(100 - (total_penalty / max_possible * 100)))
    else:
        score = 100
    # Score can never be 100 if any events exist
    if explain_rows and score == 100:
        score = 99

    explain_df = pd.DataFrame(explain_rows)
    if not explain_df.empty:
        smap = {'CRITICAL': 0, 'ERROR': 1, 'WARNING': 2, 'INFO': 3}
        explain_df['_s'] = explain_df['severity'].map(smap)
        explain_df = explain_df.sort_values(['_s', 'row_index']).drop(columns=['_s'])

    schema_type, confidence, matched = detect_schema(df_norm)

    metrics = {
        'Total Records': int(total),
        'Valid Records': int(valid_n),
        'Invalid Records': int(invalid_n),
        'Warnings Only Records': int(warn_n),
        'Validation Events': int(len(explain_rows)),
        'Data Quality Score': int(score),
    }
    return clean_df, invalid_df, metrics, error_summary, schema_type, confidence, matched, explain_df
