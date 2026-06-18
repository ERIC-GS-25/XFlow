import streamlit as st
import pandas as pd
import altair as alt

def render_analytics_dashboard(clean_df, invalid_df, error_summary, total_records, schema_type, column_roles):
    """Renders the Analytics tab content dynamically based on detected roles."""
    total_records = int(total_records or 0)
    if total_records == 0:
        return

    # ── Dynamic Visualizations ────────────────────────────────────────────────
    st.markdown("### Dataset Visualizations")
    
    if clean_df.empty:
        st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
        st.info("Not enough clean data to generate visualizations.")
        st.markdown('</div>', unsafe_allow_html=True)
        return

    # Helpers
    def safe_cols(role_list):
        return [c for c, r in column_roles.items() if r in role_list and c in clean_df.columns]

    def plot_cat(col_name, is_arc=False):
        counts = clean_df[col_name].dropna().value_counts().reset_index()
        counts.columns = [col_name, 'Count']
        counts = counts.head(20)
        if is_arc:
            return alt.Chart(counts).mark_arc(innerRadius=50).encode(
                theta='Count:Q', color=alt.Color(f'{col_name}:N', scale=alt.Scale(scheme='category20b')),
                tooltip=[col_name, 'Count']
            ).properties(height=280).configure_view(strokeOpacity=0)
        return alt.Chart(counts).mark_bar(color='#6366f1', cornerRadiusEnd=4).encode(
            x=alt.X('Count:Q', title='Volume'), y=alt.Y(f'{col_name}:N', sort='-x', title=None),
            tooltip=[col_name, 'Count']
        ).properties(height=max(200, len(counts) * 22)).configure_view(strokeOpacity=0).configure_axis(grid=False, domain=False, labelColor='#94a3b8')

    pairs = []

    # 1. Categorical: LOCATION + REFERENCE_KEY
    cat_cols = safe_cols(['LOCATION', 'REFERENCE_KEY'])
    if not cat_cols:
        cat_cols = [c for c in safe_cols(['GENERIC']) if 1 < clean_df[c].nunique() < 20]
    for i, col in enumerate(cat_cols[:2]):
        if clean_df[col].nunique() > 1:
            pairs.append((f"{col.replace('_',' ').title()} Distribution", plot_cat(col, is_arc=(i % 2 == 0))))

    # 2. DATE trends
    for col in safe_cols(['DATE'])[:2]:
        try:
            parsed = pd.to_datetime(clean_df[col], dayfirst=True, errors='coerce').dropna()
            if not parsed.empty:
                months = parsed.dt.to_period('M').astype(str).value_counts().reset_index()
                months.columns = ['Month', 'Count']
                months = months.sort_values('Month')
                ch = alt.Chart(months).mark_line(color='#10b981', point=True).encode(
                    x='Month:N', y=alt.Y('Count:Q', title='Volume'), tooltip=['Month', 'Count']
                ).properties(height=280).configure_view(strokeOpacity=0).configure_axis(grid=False, domain=False, labelColor='#94a3b8')
                pairs.append((f"{col.replace('_',' ').title()} Trend", ch))
        except Exception:
            pass

    # 3. NUMERIC averages by first categorical
    num_cols = safe_cols(['NUMERIC'])
    if num_cols and cat_cols:
        for col in num_cols[:2]:
            try:
                nums = pd.to_numeric(clean_df[col].astype(str).str.replace(',', ''), errors='coerce')
                grp = pd.DataFrame({'cat': clean_df[cat_cols[0]], 'val': nums}).dropna()
                if not grp.empty:
                    avg = grp.groupby('cat')['val'].mean().reset_index()
                    avg.columns = [cat_cols[0], f'Avg {col}']
                    ch = alt.Chart(avg).mark_bar(color='#818cf8', cornerRadiusEnd=4).encode(
                        x=alt.X(f'Avg {col}:Q'), y=alt.Y(f'{cat_cols[0]}:N', sort='-x', title=None),
                        tooltip=[cat_cols[0], f'Avg {col}']
                    ).properties(height=max(200, len(avg) * 22)).configure_view(strokeOpacity=0).configure_axis(grid=False, domain=False, labelColor='#94a3b8')
                    pairs.append((f"Avg {col.replace('_',' ').title()} by {cat_cols[0].replace('_',' ').title()}", ch))
            except Exception:
                pass

    if pairs:
        # Render pairs side-by-side
        for i in range(0, len(pairs), 2):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown(f'<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
                st.markdown(f"#### {pairs[i][0]}")
                st.altair_chart(pairs[i][1], use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)
            with c2:
                st.markdown(f'<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
                if i + 1 < len(pairs):
                    st.markdown(f"#### {pairs[i+1][0]}")
                    st.altair_chart(pairs[i+1][1], use_container_width=True)
                else:
                    st.markdown("#### Additional Visualizations")
                    st.info("No further categorical, date, or numeric trends available for this dataset schema.")
                st.markdown('</div>', unsafe_allow_html=True)
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
            st.markdown("#### Categorical Distribution")
            st.info("No categorical data available.")
            st.markdown('</div>', unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
            st.markdown("#### Trend Analysis")
            st.info("No date or numeric trends available.")
            st.markdown('</div>', unsafe_allow_html=True)

    # ── Completeness Profile ──────────────────────────────────────────────────
    st.markdown("### Dataset Completeness Profile")
    st.markdown('<div class="glass-card" style="padding:16px;">', unsafe_allow_html=True)
    comp = (1 - clean_df.isna().sum() / len(clean_df)) * 100
    comp_df = comp.reset_index()
    comp_df.columns = ['Column', 'Completeness (%)']
    
    if not comp_df.empty:
        ch = alt.Chart(comp_df).mark_bar(color='#6366f1', cornerRadiusEnd=4).encode(
            x=alt.X('Completeness (%):Q', scale=alt.Scale(domain=[0, 100])),
            y=alt.Y('Column:N', sort='-x', title=None),
            tooltip=['Column', 'Completeness (%)']
        ).properties(height=max(150, len(comp_df) * 22)).configure_view(strokeOpacity=0).configure_axis(grid=False, domain=False, labelColor='#94a3b8')
        st.altair_chart(ch, use_container_width=True)
    else:
        st.info("No column data available to calculate completeness.")
    st.markdown('</div>', unsafe_allow_html=True)
