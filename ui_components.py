import streamlit as st
import os
import base64

def load_css(file_name="style.css"):
    if os.path.exists(file_name):
        with open(file_name) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def render_hero():
    logo_b64 = ""
    if os.path.exists("xflow-logo.png"):
        with open("xflow-logo.png", "rb") as f:
            logo_b64 = base64.b64encode(f.read()).decode('utf-8')

    logo_html = f'<img src="data:image/png;base64,{logo_b64}" style="max-height:60px; margin-bottom:0;" />' if logo_b64 else ''

    # Tighter layout for Hero to eliminate dead space
    st.markdown(f"""
        <div class="hero-container" style="padding: 30px 20px; margin-bottom: 20px;">
            {logo_html}
            <h1 class="hero-title" style="margin-top:0; font-size:2.2rem; font-weight:800; background:linear-gradient(135deg, #a5b4fc, #818cf8); -webkit-background-clip:text; -webkit-text-fill-color:transparent; margin-bottom:2px;">
                XFLOW
            </h1>
            <p style="font-size:0.95rem; color:#e2e8f0; font-weight:500; margin-bottom:2px;">Enterprise Data Validation Platform</p>
            <div style="display:flex; justify-content:center; gap:10px; margin-top:10px; flex-wrap:wrap;">
                <span style="background:rgba(165,180,252,0.1); color:#a5b4fc; padding:4px 10px; border-radius:12px; font-size:0.75rem; border:1px solid rgba(165,180,252,0.2);">Adaptive Schema</span>
                <span style="background:rgba(165,180,252,0.1); color:#a5b4fc; padding:4px 10px; border-radius:12px; font-size:0.75rem; border:1px solid rgba(165,180,252,0.2);">Explainable Output</span>
            </div>
        </div>
    """, unsafe_allow_html=True)


def render_kpi_dashboard(metrics, schema_display="Generic"):
    # Extremely compact KPI grid, removing old large cards
    st.markdown(f"""
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(130px,1fr)); gap:10px; margin-bottom:15px;">
            <div class="glass-card" style="text-align:center; padding:12px; margin-bottom:0; border-top:2px solid #818cf8;">
                <div style="font-size:0.65rem; color:#94a3b8; text-transform:uppercase; letter-spacing:0.05em;">Schema</div>
                <div style="font-size:1.05rem; font-weight:700; color:#f8fafc; word-break:break-word;">{schema_display}</div>
            </div>
            <div class="glass-card" style="text-align:center; padding:12px; margin-bottom:0; border-top:2px solid #a5b4fc;">
                <div style="font-size:0.65rem; color:#94a3b8; text-transform:uppercase;">Rows</div>
                <div style="font-size:1.05rem; font-weight:700;">{int(metrics.get('Total Records', 0)):,}</div>
            </div>
            <div class="glass-card" style="text-align:center; padding:12px; margin-bottom:0; border-top:2px solid #10b981;">
                <div style="font-size:0.65rem; color:#94a3b8; text-transform:uppercase;">Valid</div>
                <div style="font-size:1.05rem; font-weight:700; color:#10b981;">{int(metrics.get('Valid Records', 0)):,}</div>
            </div>
            <div class="glass-card" style="text-align:center; padding:12px; margin-bottom:0; border-top:2px solid #ef4444;">
                <div style="font-size:0.65rem; color:#94a3b8; text-transform:uppercase;">Failed</div>
                <div style="font-size:1.05rem; font-weight:700; color:#ef4444;">{int(metrics.get('Invalid Records', 0)):,}</div>
            </div>
            <div class="glass-card" style="text-align:center; padding:12px; margin-bottom:0; border-top:2px solid #f59e0b;">
                <div style="font-size:0.65rem; color:#94a3b8; text-transform:uppercase;">Events</div>
                <div style="font-size:1.05rem; font-weight:700; color:#fcd34d;">{int(metrics.get('Validation Events', 0)):,}</div>
            </div>
            <div class="glass-card" style="text-align:center; padding:12px; margin-bottom:0; border-top:2px solid #6366f1;">
                <div style="font-size:0.65rem; color:#94a3b8; text-transform:uppercase;">Quality Score</div>
                <div style="font-size:1.05rem; font-weight:700; color:#6366f1;">{int(metrics.get('Data Quality Score', 0))}%</div>
            </div>
        </div>
    """, unsafe_allow_html=True)


def render_footer():
    st.markdown("""
        <div style="text-align:center; color:#64748b; font-size:0.75rem; padding:10px 0; margin-top:20px; border-top:1px solid rgba(255,255,255,0.05);">
            XFlow Enterprise Global Validation Platform
        </div>
    """, unsafe_allow_html=True)


def status_box(message, status_type="warning"):
    st.markdown(f"""
        <div class="status-box status-{status_type}" style="padding:12px; margin-bottom:12px;">
            {message}
        </div>
    """, unsafe_allow_html=True)
