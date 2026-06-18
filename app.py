import streamlit as st
import pandas as pd
import zipfile
import importlib
import time

# --- HOT RELOAD SUB-MODULES ---
import validation
import ui_components
import analytics
import export

importlib.reload(validation)
importlib.reload(ui_components)
importlib.reload(analytics)
importlib.reload(export)

from ui_components import load_css, render_hero, render_kpi_dashboard, render_footer, status_box
from validation import validate_dataset, detect_column_roles, generate_data_profile, detect_schema_drift, COLUMN_ROLES, normalize_column_names
from analytics import render_analytics_dashboard
from export import generate_sample_data, convert_df_to_csv, create_zip_chunks, generate_validation_report

# --- PAGE CONFIG ---
st.set_page_config(
    page_title="XFlow",
    page_icon="xflow-icon.png",
    layout="wide",
    initial_sidebar_state="collapsed"
)

load_css()

# --- SESSION STATE ---
defaults = {
    'raw_df': None, 'clean_df': None, 'invalid_df': None,
    'warnings': [], 'schema_type': 'generic', 'confidence': 0,
    'matched_columns': [], 'error_summary': {}, 'explainability_df': None,
    'file_name': '', 'temp_df': None, 'column_roles': {},
    'previous_schemas': {}, 'schema_drift': None, 'processing_time': 0,
    'metrics': {
        'Total Records': 0, 'Valid Records': 0, 'Invalid Records': 0,
        'Warnings Only Records': 0, 'Validation Events': 0, 'Data Quality Score': 0
    },
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ── HELPER ────────────────────────────────────────────────────────────────────
def process_dataframe(df, fallback_country, file_name="Synthesized Dataset"):
    with st.spinner("Validating dataset…"):
        t0 = time.time()
        clean, invalid, metrics, errors, schema_type, confidence, matched, explain_df = validate_dataset(
            df, st.session_state.column_roles, fallback_country
        )
        elapsed = round(time.time() - t0, 2)

        st.session_state.raw_df = df
        st.session_state.clean_df = clean
        st.session_state.invalid_df = invalid
        st.session_state.schema_type = schema_type
        st.session_state.confidence = int(confidence)
        st.session_state.matched_columns = matched
        st.session_state.file_name = file_name
        st.session_state.metrics = metrics
        st.session_state.error_summary = errors
        st.session_state.explainability_df = explain_df
        st.session_state.processing_time = elapsed

        if file_name in st.session_state.previous_schemas:
            st.session_state.schema_drift = detect_schema_drift(df, st.session_state.previous_schemas[file_name])
        else:
            st.session_state.schema_drift = None
        st.session_state.previous_schemas[file_name] = {c: str(df[c].dtype) for c in df.columns}


def read_uploaded_dataset(uploaded_file):
    name = getattr(uploaded_file, "name", "file")
    size = getattr(uploaded_file, "size", None)
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    warn = None
    if size == 0:
        return None, "This file is empty.", None
    try:
        if ext == "csv":
            try:
                df = pd.read_csv(uploaded_file, dtype=str, encoding='utf-8-sig')
            except pd.errors.ParserError:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, dtype=str, engine='python', on_bad_lines='skip')
                warn = "Some malformed rows were skipped."
        elif ext == "xlsx":
            df = pd.read_excel(uploaded_file, engine="openpyxl", dtype=str)
        else:
            return None, "Unsupported file type. Please upload CSV or XLSX.", None
    except pd.errors.EmptyDataError:
        return None, "This file contains headers but no data rows.", None
    except zipfile.BadZipFile:
        return None, "This file could not be read.", None
    except Exception:
        return None, "This file could not be read.", None
    if df is None or df.empty or len(df.columns) == 0:
        return None, "This file contains no readable data.", None
    if df.dropna(how="all").empty:
        return None, "The file only contains empty rows.", None
    return df, None, warn


# ── SIDEBAR ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="sidebar-title">Global Configuration</div>', unsafe_allow_html=True)
    fallback_country = st.selectbox("Fallback Country (phone validation)", ['India', 'Singapore', 'United States'], index=0)
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-title">Export Settings</div>', unsafe_allow_html=True)
    chunk_size = st.selectbox("CSV Export Chunk Size", [100, 500, 1000, 5000, 10000], index=2)
    st.markdown("<br>", unsafe_allow_html=True)

    st.markdown("### Generate Sample Dataset")
    sample_schema = st.selectbox("Schema Type", ['transaction', 'customer', 'employee', 'sales', 'inventory', 'generic'])
    sample_rows = st.number_input("Row Count", min_value=50, max_value=100000, value=500, step=50)
    if st.button("Generate & Process", use_container_width=True):
        sample_df = generate_sample_data(schema=sample_schema, num_records=int(sample_rows))
        norm_df = normalize_column_names(sample_df)
        st.session_state.column_roles = detect_column_roles(norm_df)
        process_dataframe(sample_df, fallback_country, f"Generated_{sample_schema.title()}.csv")
        st.session_state.temp_df = None
        st.rerun()

    st.markdown("""
        <div style="color:#64748b; font-size:0.8rem; padding:10px; background:rgba(255,255,255,0.02); border-radius:8px; margin-top:20px;">
            <b>About XFlow</b><br>Powered by vectorized Pandas. Supports 100k+ rows.
        </div>
    """, unsafe_allow_html=True)

# ── MAIN ─────────────────────────────────────────────────────────────────────
render_hero()

if st.session_state.raw_df is not None:
    render_kpi_dashboard(st.session_state.metrics, st.session_state.schema_type.title() if st.session_state.schema_type != 'generic' else 'Adaptive')

tab1, tab2, tab3 = st.tabs(["UPLOAD & VALIDATE", "ANALYTICS", "EXPORT CENTER"])

# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1
# ═══════════════════════════════════════════════════════════════════════════════
with tab1:
    if st.session_state.warnings:
        for w in st.session_state.warnings:
            status_box(w, "warning")

    if st.session_state.raw_df is None:
        # ── Upload + Info ──
        c1, c2 = st.columns([2, 1])
        with c1:
            st.markdown('<div class="glass-card" style="padding:20px;">', unsafe_allow_html=True)
            st.markdown("### Upload Dataset")
            uploaded_file = st.file_uploader("Drop any CSV or Excel file here", type=['csv', 'xlsx'])
            if uploaded_file is not None:
                df, err, warn = read_uploaded_dataset(uploaded_file)
                if err:
                    status_box(err, "error")
                else:
                    st.session_state.warnings = [warn] if warn else []
                    norm_df = normalize_column_names(df)
                    if st.session_state.file_name != uploaded_file.name or not st.session_state.column_roles:
                        st.session_state.column_roles = detect_column_roles(norm_df)
                        st.session_state.file_name = uploaded_file.name
                    st.session_state.temp_df = df
            st.markdown('</div>', unsafe_allow_html=True)

            # Role Override
            if st.session_state.temp_df is not None and st.session_state.raw_df is None:
                st.markdown('<div class="glass-card" style="padding:20px;">', unsafe_allow_html=True)
                st.markdown("### Semantic Role Mapping")
                st.caption("Review and adjust column roles. Validation rules adapt automatically.")
                with st.form("role_form"):
                    norm_cols = list(normalize_column_names(st.session_state.temp_df).columns)
                    new_roles = {}
                    for i in range(0, len(norm_cols), 3):
                        row_c = st.columns(3)
                        for j, cname in enumerate(norm_cols[i:i+3]):
                            with row_c[j]:
                                cur = st.session_state.column_roles.get(cname, 'GENERIC')
                                idx = COLUMN_ROLES.index(cur) if cur in COLUMN_ROLES else len(COLUMN_ROLES) - 1
                                new_roles[cname] = st.selectbox(f"`{cname}`", COLUMN_ROLES, index=idx, key=f"r_{cname}")
                    if st.form_submit_button("Confirm Roles & Process", type="primary"):
                        st.session_state.column_roles = new_roles
                        process_dataframe(st.session_state.temp_df, fallback_country, st.session_state.file_name)
                        st.session_state.temp_df = None
                        st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)

        with c2:
            st.markdown('<div class="glass-card" style="padding:20px;">', unsafe_allow_html=True)
            st.markdown("#### How It Works")
            st.markdown("""
            <div style="font-size:0.85rem; color:#94a3b8; line-height:1.8;">
                <b>1.</b> Upload CSV or XLSX<br>
                <b>2.</b> XFlow profiles every column<br>
                <b>3.</b> Semantic roles assigned<br>
                <b>4.</b> You review & override roles<br>
                <b>5.</b> Validation, analytics & export
            </div>
            """, unsafe_allow_html=True)
            st.markdown("<hr style='border-color:rgba(255,255,255,0.1); margin:12px 0;'>", unsafe_allow_html=True)
            st.markdown("#### Supported Roles")
            st.markdown("""
            <div style="font-size:0.85rem; color:#94a3b8; line-height:1.6;">
                <b>Unique Key</b> – Null + duplicate checks<br>
                <b>Reference Key</b> – Null only<br>
                <b>Email</b> – Format validation<br>
                <b>Phone</b> – Country-aware length<br>
                <b>Date</b> – Calendar validation<br>
                <b>Numeric</b> – Type + range checks<br>
                <b>Location</b> – Null checks<br>
                <b>Generic</b> – Null checks
            </div>
            """, unsafe_allow_html=True)
            st.markdown('</div>', unsafe_allow_html=True)

    else:
        # ── DATASET LOADED ──
        metrics = st.session_state.metrics
        schema_display = st.session_state.schema_type.title()
        conf = int(st.session_state.confidence)
        tot = int(metrics.get('Total Records', 0))
        inv = int(metrics.get('Invalid Records', 0))
        val = int(metrics.get('Valid Records', 0))
        events = int(metrics.get('Validation Events', 0))
        score = int(metrics.get('Data Quality Score', 0))
        warn_n = int(metrics.get('Warnings Only Records', 0))
        raw = st.session_state.raw_df

        matched_str = ", ".join(st.session_state.matched_columns) if st.session_state.matched_columns else "N/A"
        if st.session_state.schema_type in ('generic', 'unknown'):
            reasoning = "Columns did not match known templates. Adaptive processing applied."
        else:
            reasoning = f"Matched {len(st.session_state.matched_columns)} indicator columns for {schema_display} schema."

        # ── Detection Banner ──
        b1, b2 = st.columns([4, 1])
        with b1:
            st.markdown(f"""
            <div class='status-box status-success' style='font-size:1.05rem; padding:12px 16px; margin-bottom:12px;'>
                <div style='display:flex; justify-content:space-between; flex-wrap:wrap;'>
                    <span><strong>{schema_display} Dataset</strong></span>
                    <span>Confidence: <strong>{conf}%</strong></span>
                </div>
                <div style='font-size:0.85rem; color:#cbd5e1; border-top:1px solid rgba(255,255,255,0.1); padding-top:6px; margin-top:4px;'>
                    <b>Matched:</b> {matched_str} &nbsp;|&nbsp; <b>Reasoning:</b> {reasoning}
                </div>
            </div>""", unsafe_allow_html=True)
        with b2:
            if st.button("Upload New Dataset", use_container_width=True, type="secondary"):
                for k in list(st.session_state.keys()):
                    del st.session_state[k]
                st.rerun()

        # ── Validation Result ──
        if inv == 0 and events == 0:
            status_box(f"✅ {tot:,} records validated — zero issues detected.", "success")
        elif inv == 0:
            status_box(f"✅ {tot:,} records validated. {events:,} minor warnings (no critical/error issues).", "success")
        else:
            status_box(f"⚠ {tot:,} records processed. {inv:,} rows failed validation ({events:,} total events).", "error")

        # ── Data Profile ──
        st.markdown("### Data Profile")
        st.markdown('<div class="glass-card" style="padding:16px; margin-bottom:20px;">', unsafe_allow_html=True)
        norm_raw = normalize_column_names(raw)
        profile_df = generate_data_profile(norm_raw, st.session_state.column_roles)
        st.dataframe(profile_df, use_container_width=True, hide_index=True)
        st.markdown('</div>', unsafe_allow_html=True)

        # ── Validation Summary ──
        st.markdown("### Validation Summary")
        st.markdown('<div class="glass-card" style="padding:16px; margin-bottom:20px;">', unsafe_allow_html=True)

        sev_counts = {'CRITICAL': 0, 'ERROR': 0, 'WARNING': 0, 'INFO': 0}
        for k, v in st.session_state.error_summary.items():
            sev = k.split(":")[0] if ":" in k else "INFO"
            if sev in sev_counts:
                sev_counts[sev] += int(v)

        sc1, sc2, sc3, sc4 = st.columns(4)
        with sc1:
            st.metric("Critical", f"{sev_counts['CRITICAL']:,}")
        with sc2:
            st.metric("Errors", f"{sev_counts['ERROR']:,}")
        with sc3:
            st.metric("Warnings", f"{sev_counts['WARNING']:,}")
        with sc4:
            st.metric("Info", f"{sev_counts['INFO']:,}")

        active = {k: int(v) for k, v in st.session_state.error_summary.items() if int(v) > 0}
        
        st.markdown("<hr style='border-color:rgba(255,255,255,0.1); margin:12px 0;'>", unsafe_allow_html=True)
        ins_col1, ins_col2 = st.columns([1, 1])
        with ins_col1:
            st.markdown("**Executive Insights**")
            if active:
                # Most affected column
                col_counts = {}
                for k, v in active.items():
                    parts = k.split(" – ")
                    if len(parts) >= 2:
                        cname = parts[0].split(": ")[-1].strip()
                        col_counts[cname] = col_counts.get(cname, 0) + v
                if col_counts:
                    worst_col = max(col_counts, key=col_counts.get)
                    st.markdown(f"- **Most Affected Column**: `{worst_col}` ({col_counts[worst_col]:,} events)")

                # Most frequent issue
                top_k = max(active, key=active.get)
                top_v = active[top_k]
                label = top_k.split(" – ", 1)[1] if " – " in top_k else top_k
                st.markdown(f"- **Most Frequent Issue**: {label} ({top_v:,} occurrences)")
                st.markdown(f"- **Rows Impacted**: {inv:,} of {tot:,} ({(inv/tot*100):.1f}%)")

                # Impact level
                if score >= 90:
                    st.markdown("- **Business Impact**: Low — data is largely usable")
                elif score >= 70:
                    st.markdown("- **Business Impact**: Medium — targeted cleanup recommended")
                else:
                    st.markdown("- **Business Impact**: High — significant remediation needed")
            else:
                st.info("No active validation issues. Data is clean.")
                
        with ins_col2:
            st.markdown("**Event Breakdown**")
            if active:
                for k, v in sorted(active.items(), key=lambda x: x[1], reverse=True):
                    st.markdown(f"<div style='font-size:0.85rem;'>- <b>{k}</b>: {v:,}</div>", unsafe_allow_html=True)
            else:
                st.info("No events to break down.")
                
        st.markdown('</div>', unsafe_allow_html=True)

        # ── Explainability Preview ──
        st.markdown("### Record-Level Traceability (Preview)")
        st.markdown('<div class="glass-card" style="padding:16px; margin-bottom:20px;">', unsafe_allow_html=True)
        edf = st.session_state.explainability_df
        if edf is not None and not edf.empty:
            show_cols = [c for c in ['record_identifier', 'row_index', 'severity', 'column', 'rule', 'expected', 'actual', 'suggested_fix'] if c in edf.columns]
            st.dataframe(edf[show_cols].head(100), use_container_width=True, hide_index=True)
            total_events = len(edf)
            if total_events > 100:
                st.caption(f"Showing 100 of {total_events:,} events. Download full validation_report.csv from Export Center.")
        else:
            st.info("No validation events to preview. Dataset is completely clean.")
        st.markdown('</div>', unsafe_allow_html=True)

        # ── Dataset Preview ──
        st.markdown("### Dataset Preview (First 10 Rows)")
        st.markdown('<div class="glass-card" style="padding:16px; margin-bottom:20px;">', unsafe_allow_html=True)
        st.dataframe(raw.head(10), use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

        # Schema Drift
        st.markdown("### Schema Drift Detection")
        st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
        drift = st.session_state.schema_drift
        if drift and (drift.get('added') or drift.get('removed') or drift.get('type_changes')):
            if drift.get('added'):
                st.markdown(f"**New columns:** {', '.join(drift['added'])}")
            if drift.get('removed'):
                st.markdown(f"**Removed columns:** {', '.join(drift['removed'])}")
        else:
            st.info("No schema drift detected compared to previous upload.")
        st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2: ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════
with tab2:
    if st.session_state.raw_df is not None:
        try:
            render_analytics_dashboard(
                st.session_state.clean_df,
                st.session_state.invalid_df,
                st.session_state.error_summary,
                st.session_state.metrics.get('Total Records', 0),
                st.session_state.schema_type,
                st.session_state.column_roles
            )
        except Exception as e:
            st.error(f"Analytics error: {e}")
    else:
        st.info("Upload or generate a dataset to view analytics.")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3: EXPORT CENTER
# ═══════════════════════════════════════════════════════════════════════════════
with tab3:
    if st.session_state.raw_df is not None:
        metrics = st.session_state.metrics
        tot = int(metrics.get('Total Records', 0))
        val = int(metrics.get('Valid Records', 0))
        inv = int(metrics.get('Invalid Records', 0))
        score = int(metrics.get('Data Quality Score', 0))
        events = int(metrics.get('Validation Events', 0))

        # ── Summary Grid ──
        st.markdown(f"""
        <div class="glass-card" style="padding:16px; margin-bottom:20px;">
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(120px,1fr)); gap:10px;">
                <div style="background:rgba(255,255,255,0.02); padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.05);">
                    <div style="font-size:0.7rem; color:#94a3b8; text-transform:uppercase;">File</div>
                    <div style="font-size:0.95rem; font-weight:600; word-break:break-word;">{st.session_state.file_name}</div>
                </div>
                <div style="background:rgba(255,255,255,0.02); padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.05);">
                    <div style="font-size:0.7rem; color:#94a3b8; text-transform:uppercase;">Schema</div>
                    <div style="font-size:0.95rem; font-weight:600;">{st.session_state.schema_type.title()}</div>
                </div>
                <div style="background:rgba(255,255,255,0.02); padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.05);">
                    <div style="font-size:0.7rem; color:#94a3b8; text-transform:uppercase;">Rows</div>
                    <div style="font-size:0.95rem; font-weight:600;">{tot:,}</div>
                </div>
                <div style="background:rgba(255,255,255,0.02); padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.05);">
                    <div style="font-size:0.7rem; color:#94a3b8; text-transform:uppercase;">Columns</div>
                    <div style="font-size:0.95rem; font-weight:600;">{len(st.session_state.raw_df.columns)}</div>
                </div>
                <div style="background:rgba(255,255,255,0.02); padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.05);">
                    <div style="font-size:0.7rem; color:#94a3b8; text-transform:uppercase;">Quality</div>
                    <div style="font-size:0.95rem; font-weight:600; color:#6366f1;">{score}%</div>
                </div>
                <div style="background:rgba(255,255,255,0.02); padding:10px; border-radius:8px; border:1px solid rgba(255,255,255,0.05);">
                    <div style="font-size:0.7rem; color:#94a3b8; text-transform:uppercase;">Time</div>
                    <div style="font-size:0.95rem; font-weight:600;">{st.session_state.processing_time}s</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # ── 4 Export Columns ──
        ec1, ec2, ec3, ec4 = st.columns(4)

        with ec1:
            st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
            st.markdown("#### ✅ Clean Data")
            if val > 0:
                st.write(f"{val:,} valid records.")
                if val > int(chunk_size):
                    chunks = (val + int(chunk_size) - 1) // int(chunk_size)
                    st.caption(f"Split into {chunks} chunks.")
                    st.download_button("Download ZIP", create_zip_chunks(st.session_state.clean_df, int(chunk_size)),
                                       "xflow_clean_data.zip", "application/zip", type="primary", key="dl_clean")
                else:
                    st.download_button("Download CSV", convert_df_to_csv(st.session_state.clean_df),
                                       "xflow_clean_data.csv", "text/csv", type="primary", key="dl_clean")
            else:
                st.info("No clean records to export.")
            st.markdown('</div>', unsafe_allow_html=True)
                                   
        with ec2:
            st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
            st.markdown("#### ❌ Invalid Data")
            if inv > 0:
                st.write(f"{inv:,} failed records.")
                st.download_button("Download CSV", convert_df_to_csv(st.session_state.invalid_df),
                                   "xflow_invalid_data.csv", "text/csv", type="primary", key="dl_inv")
            else:
                st.info("No invalid records found.")
            st.markdown('</div>', unsafe_allow_html=True)
                                   
        with ec3:
            st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
            st.markdown("#### 📋 Validation Report")
            edf = st.session_state.explainability_df
            if edf is not None and not edf.empty:
                st.write(f"{len(edf):,} detailed events.")
                report_cols = [c for c in ['record_identifier', 'row_index', 'severity', 'column', 'rule', 'expected', 'actual', 'suggested_fix'] if c in edf.columns]
                csv_report = edf[report_cols].to_csv(index=False).encode('utf-8')
                st.download_button("Download CSV", csv_report,
                                   "xflow_validation_report.csv", "text/csv", type="primary", key="dl_report")
            else:
                st.info("No events to report.")
            st.markdown('</div>', unsafe_allow_html=True)
                                   
        with ec4:
            st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
            st.markdown("#### 📄 Audit Report")
            st.write("Executive summary text.")
            report = generate_validation_report(
                metrics, st.session_state.error_summary, tot,
                file_name=st.session_state.file_name,
                schema_type=st.session_state.schema_type
            )
            st.download_button("Download TXT", report, "xflow_audit_report.txt", "text/plain", type="primary", key="dl_audit")
            st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.info("Upload or generate a dataset to access exports.")

render_footer()
