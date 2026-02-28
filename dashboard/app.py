"""
dashboard/app.py
─────────────────────────────────────────────────────────────
Streamlit analytics dashboard for the Weather Pipeline.
Designed with a dark, cinematic aesthetic – deep navy/slate
palette, Syne display font, glowing metric cards, and rich
Plotly charts. Feels like a premium SaaS product.
─────────────────────────────────────────────────────────────
"""

import os
import sys
import subprocess
from pathlib import Path
from datetime import datetime, date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from sqlalchemy import create_engine, text

# ── Path resolution so we can import config from src/ ────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

# ─────────────────────────────────────────────────────────────
#  Page configuration (must be first Streamlit call)
# ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="WeatherPulse · Local Explorer",
    page_icon="🌦",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────
#  Custom CSS  —  dark, cinematic, startup-grade
# ─────────────────────────────────────────────────────────────
CSS = """
    <link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap" rel="stylesheet">
    <style>
    /* ── Global reset ─────────────────────────────────────── */
    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
        background-color: #080d1a;
        color: #e2e8f0;
    }

    /* ── Hide Streamlit chrome ────────────────────────────── */
    #MainMenu, footer, header { visibility: hidden; }
    .block-container {
        padding: 2rem 2.5rem 3rem;
        max-width: 1400px;
    }

    /* ── Sidebar ──────────────────────────────────────────── */
    [data-testid="stSidebar"] {
        background: #0d1526;
        border-right: 1px solid rgba(99,179,237,0.12);
    }
    [data-testid="stSidebar"] .sidebar-content { padding-top: 2rem; }

    /* ── Page title ───────────────────────────────────────── */
    .hero-title {
        font-family: 'Syne', sans-serif;
        font-size: 2.6rem;
        font-weight: 800;
        background: linear-gradient(135deg, #63b3ed 0%, #4fd1c5 50%, #68d391 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        line-height: 1.1;
        letter-spacing: -0.02em;
        margin-bottom: 0.2rem;
    }
    .hero-subtitle {
        font-size: 0.9rem;
        color: #718096;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        margin-bottom: 2rem;
    }

    /* ── Divider ──────────────────────────────────────────── */
    .styled-divider {
        border: none;
        height: 1px;
        background: linear-gradient(90deg,
            transparent 0%,
            rgba(99,179,237,0.3) 30%,
            rgba(79,209,197,0.3) 70%,
            transparent 100%);
        margin: 1.5rem 0;
    }

    /* ── KPI cards ────────────────────────────────────────── */
    .kpi-card {
        background: linear-gradient(135deg, #0f1d35 0%, #132240 100%);
        border: 1px solid rgba(99,179,237,0.18);
        border-radius: 16px;
        padding: 1.4rem 1.6rem;
        position: relative;
        overflow: hidden;
        transition: border-color 0.3s, transform 0.2s;
    }
    .kpi-card::before {
        content: '';
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 2px;
        background: linear-gradient(90deg, #63b3ed, #4fd1c5);
        border-radius: 16px 16px 0 0;
    }
    .kpi-card:hover { border-color: rgba(99,179,237,0.4); }

    .kpi-icon {
        font-size: 1.5rem;
        margin-bottom: 0.5rem;
        display: block;
    }
    .kpi-label {
        font-size: 0.72rem;
        color: #718096;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        font-weight: 500;
        margin-bottom: 0.3rem;
    }
    .kpi-value {
        font-family: 'Syne', sans-serif;
        font-size: 2.2rem;
        font-weight: 700;
        color: #e2e8f0;
        line-height: 1;
    }
    .kpi-unit {
        font-size: 0.85rem;
        color: #718096;
        margin-left: 0.2rem;
    }
    .kpi-delta {
        font-size: 0.78rem;
        margin-top: 0.4rem;
        color: #68d391;
    }
    .kpi-delta.negative { color: #fc8181; }

    /* ── Section headers ──────────────────────────────────── */
    .section-header {
        font-family: 'Syne', sans-serif;
        font-size: 1.1rem;
        font-weight: 700;
        color: #a0aec0;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin: 2rem 0 1rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }
    .section-header::after {
        content: '';
        flex: 1;
        height: 1px;
        background: rgba(99,179,237,0.15);
    }

    /* ── Weather summary card ─────────────────────────────── */
    .summary-card {
        background: linear-gradient(135deg, #0f2042 0%, #0a2d1e 100%);
        border: 1px solid rgba(104, 211, 145, 0.2);
        border-radius: 20px;
        padding: 2rem;
        position: relative;
        overflow: hidden;
    }
    .summary-card::after {
        content: '';
        position: absolute;
        bottom: -40px;
        right: -40px;
        width: 150px;
        height: 150px;
        background: radial-gradient(circle, rgba(104,211,145,0.08) 0%, transparent 70%);
        border-radius: 50%;
    }
    .summary-city {
        font-family: 'Syne', sans-serif;
        font-size: 1.6rem;
        font-weight: 800;
        color: #f0fff4;
    }
    .summary-temp {
        font-family: 'Syne', sans-serif;
        font-size: 4rem;
        font-weight: 800;
        background: linear-gradient(135deg, #68d391, #4fd1c5);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        line-height: 1;
    }
    .summary-desc {
        font-size: 1rem;
        color: #9ae6b4;
        margin-top: 0.3rem;
    }
    .summary-meta {
        font-size: 0.82rem;
        color: #68d391;
        margin-top: 1rem;
        opacity: 0.7;
    }

    /* ── Chart containers ─────────────────────────────────── */
    .chart-container {
        background: #0d1526;
        border: 1px solid rgba(99,179,237,0.12);
        border-radius: 16px;
        padding: 1.2rem;
    }

    /* ── Status badge ─────────────────────────────────────── */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        background: rgba(104,211,145,0.1);
        border: 1px solid rgba(104,211,145,0.3);
        color: #68d391;
        padding: 0.25rem 0.75rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 500;
    }
    .status-badge::before {
        content: '●';
        animation: pulse 2s infinite;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.3; }
    }

    /* ── No-data state ────────────────────────────────────── */
    .no-data {
        text-align: center;
        padding: 4rem 2rem;
        color: #4a5568;
    }
    .no-data h2 { font-family: 'Syne', sans-serif; color: #4a5568; }

    /* ── Streamlit metric override ────────────────────────── */
    [data-testid="stMetric"] {
        background: #0f1d35;
        border: 1px solid rgba(99,179,237,0.15);
        border-radius: 12px;
        padding: 1rem;
    }

    /* ── Sidebar label ────────────────────────────────────── */
    .sidebar-logo {
        font-family: 'Syne', sans-serif;
        font-size: 1.3rem;
        font-weight: 800;
        background: linear-gradient(135deg, #63b3ed, #4fd1c5);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
        margin-bottom: 0.2rem;
    }
    .sidebar-tagline {
        font-size: 0.75rem;
        color: #4a5568;
        margin-bottom: 1.5rem;
    }
    </style>
    """
st.markdown(CSS.replace('\n\n', '\n'), unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────
#  Plotly theme
# ─────────────────────────────────────────────────────────────
PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="DM Sans", color="#a0aec0", size=12),
    margin=dict(l=10, r=10, t=40, b=10),
    xaxis=dict(
        gridcolor="rgba(99,179,237,0.08)",
        zerolinecolor="rgba(99,179,237,0.1)",
        tickfont=dict(color="#718096"),
    ),
    yaxis=dict(
        gridcolor="rgba(99,179,237,0.08)",
        zerolinecolor="rgba(99,179,237,0.1)",
        tickfont=dict(color="#718096"),
    ),
    legend=dict(
        bgcolor="rgba(0,0,0,0)",
        bordercolor="rgba(99,179,237,0.1)",
    ),
)

COLORS = {
    "primary": "#63b3ed",
    "teal": "#4fd1c5",
    "green": "#68d391",
    "amber": "#f6ad55",
    "rose": "#fc8181",
}

CATEGORY_COLORS = {
    "Sunny": "#f6e05e",
    "Cloudy": "#a0aec0",
    "Rainy": "#63b3ed",
    "Stormy": "#9f7aea",
    "Foggy": "#b2a4a4",
    "Snowy": "#bee3f8",
    "Other": "#4fd1c5",
}


# ─────────────────────────────────────────────────────────────
#  Database helpers
# ─────────────────────────────────────────────────────────────

@st.cache_resource
def get_engine():
    db_url = (
        f"postgresql+psycopg2://"
        f"{os.getenv('DB_USER', 'weather_user')}:"
        f"{os.getenv('DB_PASSWORD', 'weather_pass')}@"
        f"{os.getenv('DB_HOST', 'localhost')}:"
        f"{os.getenv('DB_PORT', '5432')}/"
        f"{os.getenv('DB_NAME', 'weather_db')}"
    )
    return create_engine(db_url, pool_pre_ping=True)


@st.cache_data(ttl=300)
def load_data(start_date: str, end_date: str, cities: list | None = None) -> pd.DataFrame:
    """Load weather_fact rows within the given date range, optionally filtered by city."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            if cities:
                placeholders = ", ".join(f"'{c}'" for c in cities)
                query = text(f"""
                    SELECT * FROM weather_fact
                    WHERE date BETWEEN :start AND :end
                    AND city IN ({placeholders})
                    ORDER BY timestamp ASC
                """)
            else:
                query = text("""
                    SELECT * FROM weather_fact
                    WHERE date BETWEEN :start AND :end
                    ORDER BY timestamp ASC
                """)
            df = pd.read_sql(query, conn, params={"start": start_date, "end": end_date})
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["date"] = pd.to_datetime(df["date"])
        return df
    except Exception as exc:
        st.error(f"Database connection failed: {exc}")
        return pd.DataFrame()


@st.cache_data(ttl=60)
def get_all_cities() -> list:
    """Return all distinct city names stored in the database."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text("SELECT DISTINCT city FROM weather_fact ORDER BY city"))
            return [row[0] for row in result.fetchall()]
    except Exception:
        return []


@st.cache_data(ttl=300)
def load_daily_avg() -> pd.DataFrame:
    """Load the pre-computed daily averages view."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            df = pd.read_sql("SELECT * FROM vw_daily_avg_temperature ORDER BY date DESC", conn)
        df["date"] = pd.to_datetime(df["date"])
        return df
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300)
def load_hottest_days() -> pd.DataFrame:
    try:
        engine = get_engine()
        with engine.connect() as conn:
            df = pd.read_sql("SELECT * FROM vw_hottest_days LIMIT 10", conn)
        df["date"] = pd.to_datetime(df["date"])
        return df
    except Exception:
        return pd.DataFrame()


# ─────────────────────────────────────────────────────────────
#  Chart builders
# ─────────────────────────────────────────────────────────────

def build_temperature_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["timestamp"], y=df["temperature_c"],
        name="Temp °C",
        line=dict(color=COLORS["primary"], width=2.5),
        fill="tozeroy",
        fillcolor="rgba(99,179,237,0.06)",
        mode="lines",
        hovertemplate="<b>%{y:.1f}°C</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df["timestamp"], y=df["feels_like_c"],
        name="Feels Like",
        line=dict(color=COLORS["teal"], width=1.5, dash="dot"),
        mode="lines",
        hovertemplate="<b>Feels %{y:.1f}°C</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(text="Temperature Trend", font=dict(family="Syne", size=15, color="#a0aec0")),
        height=320,
        hovermode="x unified",
    )
    return fig


def build_humidity_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["timestamp"], y=df["humidity"],
        name="Humidity %",
        marker=dict(
            color=df["humidity"],
            colorscale=[[0, "rgba(99,179,237,0.3)"], [1, "#4fd1c5"]],
            line=dict(width=0),
        ),
        hovertemplate="<b>%{y:.0f}%%</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(text="Humidity Over Time", font=dict(family="Syne", size=15, color="#a0aec0")),
        height=280,
    )
    return fig


def build_wind_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["timestamp"], y=df["wind_speed"],
        mode="lines+markers",
        name="Wind m/s",
        line=dict(color=COLORS["green"], width=2),
        marker=dict(size=4, color=COLORS["green"]),
        hovertemplate="<b>%{y:.1f} m/s</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(text="Wind Speed", font=dict(family="Syne", size=15, color="#a0aec0")),
        height=280,
    )
    return fig


def build_category_pie(df: pd.DataFrame) -> go.Figure:
    counts = df["weather_category"].value_counts().reset_index()
    counts.columns = ["category", "count"]
    colors = [CATEGORY_COLORS.get(c, "#718096") for c in counts["category"]]

    fig = go.Figure(go.Pie(
        labels=counts["category"],
        values=counts["count"],
        hole=0.6,
        marker=dict(colors=colors, line=dict(color="#080d1a", width=2)),
        textfont=dict(family="DM Sans", color="#e2e8f0"),
        hovertemplate="<b>%{label}</b><br>%{value} records (%{percent})<extra></extra>",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(
            text="Weather Categories",
            font=dict(family="Syne", size=15, color="#a0aec0"),
        ),
        height=320,
        showlegend=True,
        legend_orientation="v",
        legend_x=1,
        legend_y=0.5,
        legend_font_color="#a0aec0",
        legend_bgcolor="rgba(0,0,0,0)",
        annotations=[dict(
            text=f"<b>{len(df)}</b><br>records",
            x=0.5, y=0.5,
            font=dict(size=14, color="#e2e8f0", family="Syne"),
            showarrow=False,
        )],
    )
    return fig


def build_pressure_area_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["timestamp"], y=df["pressure"],
        fill="tozeroy",
        fillcolor="rgba(246,173,85,0.08)",
        line=dict(color=COLORS["amber"], width=2),
        mode="lines",
        name="Pressure hPa",
        hovertemplate="<b>%{y:.0f} hPa</b><br>%{x|%b %d %H:%M}<extra></extra>",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(text="Atmospheric Pressure", font=dict(family="Syne", size=15, color="#a0aec0")),
        height=280,
    )
    return fig


def build_daily_avg_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["avg_temp_c"],
        mode="lines+markers",
        line=dict(color=COLORS["primary"], width=2.5),
        marker=dict(
            size=8,
            color=df["avg_temp_c"],
            colorscale="RdYlBu_r",
            line=dict(color="#080d1a", width=1.5),
        ),
        name="Avg Temp °C",
        hovertemplate="<b>%{y:.1f}°C avg</b><br>%{x|%B %d, %Y}<extra></extra>",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title=dict(text="Daily Average Temperature", font=dict(family="Syne", size=15, color="#a0aec0")),
        height=300,
    )
    return fig


# ─────────────────────────────────────────────────────────────
#  Sidebar
# ─────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown('<div class="sidebar-logo">🌦 WeatherPulse</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-tagline">Real-time Multi-City Weather Analytics</div>', unsafe_allow_html=True)

    # ── Location Mode ─────────────────────────────────────────
    st.markdown("---")
    st.markdown("**📍 Location Mode**")

    location_mode = st.radio(
        label="mode",
        options=["🛰 Auto-Detect (IP)", "✏️ Manual Cities"],
        label_visibility="collapsed",
    )

    manual_cities_input = ""
    if location_mode == "✏️ Manual Cities":
        manual_cities_input = st.text_area(
            "City names (one per line or comma-separated)",
            placeholder="e.g.\nMumbai\nDelhi\nTokyo",
            height=110,
        )

    fetch_clicked = st.button("🌐 Fetch Latest Data", use_container_width=True)
    if fetch_clicked:
        with st.spinner("Running pipeline…"):
            cmd = [sys.executable, str(ROOT / "src" / "main.py")]
            if location_mode == "✏️ Manual Cities" and manual_cities_input.strip():
                # Normalise: split by newline or comma, strip whitespace
                raw = manual_cities_input.replace("\n", ",")
                city_list = [c.strip() for c in raw.split(",") if c.strip()]
                cmd += ["--cities", ",".join(city_list)]
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                cwd=str(ROOT),
            )
        if result.returncode == 0:
            st.success("✅ Data fetched successfully!")
            st.cache_data.clear()
            st.rerun()
        else:
            st.error("Pipeline error — see details below.")
            with st.expander("Show error details"):
                st.code(result.stderr or result.stdout)

    # ── City Filter ───────────────────────────────────────────
    st.markdown("---")
    st.markdown("**🏙 City Filter**")
    all_cities = get_all_cities()
    selected_cities = st.multiselect(
        "Show data for",
        options=all_cities,
        default=all_cities,
        placeholder="Select cities…",
    )

    # ── Date Range ────────────────────────────────────────────
    st.markdown("---")
    st.markdown("**📅 Date Range Filter**")
    default_end   = date.today()
    default_start = default_end - timedelta(days=7)
    start_date = st.date_input("From", value=default_start)
    end_date   = st.date_input("To",   value=default_end)

    # ── Display Options ───────────────────────────────────────
    st.markdown("---")
    st.markdown("**🎛 Display Options**")
    show_raw   = st.checkbox("Show raw data table", value=False)
    show_bonus = st.checkbox("Show bonus analytics", value=True)

    st.markdown("---")
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")
    st.markdown(
        '<span class="status-badge">Live Pipeline Active</span>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div style='font-size:0.72rem;color:#4a5568;margin-top:0.5rem;'>"
        f"Dashboard as of {datetime.now().strftime('%b %d, %Y %H:%M')}</div>",
        unsafe_allow_html=True,
    )


# ─────────────────────────────────────────────────────────────
#  Main Content
# ─────────────────────────────────────────────────────────────

city_filter = selected_cities if selected_cities else None
df = load_data(str(start_date), str(end_date), cities=city_filter)

# ── Header ────────────────────────────────────────────────────
st.markdown('<div class="hero-title">WeatherPulse Analytics</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-subtitle">📍 Local ETL Data Pipeline Dashboard</div>', unsafe_allow_html=True)
st.markdown('<hr class="styled-divider">', unsafe_allow_html=True)

# ── Empty state ───────────────────────────────────────────────
if df.empty:
    st.markdown(
        """
        <div class="no-data">
            <h2>🌧 No Data Available</h2>
            <p>Run the ETL pipeline first, or adjust the date range filter.</p>
            <code style="background:#0d1526;padding:0.5rem 1rem;border-radius:8px;color:#63b3ed;">
                python src/main.py
            </code>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.stop()

# ── Latest record ─────────────────────────────────────────────
latest = df.iloc[-1]

# ── KPI Cards ────────────────────────────────────────────────
st.markdown('<div class="section-header">Current Conditions</div>', unsafe_allow_html=True)
k1, k2, k3, k4, k5 = st.columns(5)

def kpi_html(icon, label, value, unit, delta_txt="", neg=False):
    delta_class = "negative" if neg else ""
    delta_block = f'<div class="kpi-delta {delta_class}">{delta_txt}</div>' if delta_txt else ""
    return f"""
    <div class="kpi-card">
        <span class="kpi-icon">{icon}</span>
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}<span class="kpi-unit">{unit}</span></div>
        {delta_block}
    </div>
    """

with k1:
    st.markdown(kpi_html("🌡", "Temperature", f"{latest.temperature_c:.1f}", "°C",
                          f"Feels like {latest.feels_like_c:.1f}°C"), unsafe_allow_html=True)
with k2:
    st.markdown(kpi_html("💧", "Humidity", f"{latest.humidity:.0f}", "%"), unsafe_allow_html=True)
with k3:
    st.markdown(kpi_html("🌬", "Wind Speed", f"{latest.wind_speed:.1f}", "m/s"), unsafe_allow_html=True)
with k4:
    st.markdown(kpi_html("🔵", "Pressure", f"{latest.pressure:.0f}", "hPa"), unsafe_allow_html=True)
with k5:
    st.markdown(kpi_html("☁", "Cloudiness", f"{latest.cloudiness:.0f}", "%"), unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ── Latest summary + category pie ────────────────────────────
col_summary, col_pie = st.columns([1, 1.4])

with col_summary:
    st.markdown('<div class="section-header">Latest Reading</div>', unsafe_allow_html=True)
    ts_str = pd.to_datetime(latest.timestamp).strftime("%B %d, %Y  %H:%M UTC")
    st.markdown(
        f"""
        <div class="summary-card">
            <div class="summary-city">📍 {latest.city}, {latest.country}</div>
            <div class="summary-temp">{latest.temperature_c:.1f}°C</div>
            <div class="summary-desc">{latest.weather_description}</div>
            <hr style="border-color:rgba(104,211,145,0.15);margin:1rem 0;">
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.5rem;">
                <div>
                    <div style="font-size:0.72rem;color:#68d391;text-transform:uppercase;letter-spacing:0.08em;">Wind</div>
                    <div style="font-size:1.1rem;font-weight:600;">{latest.wind_speed} m/s</div>
                </div>
                <div>
                    <div style="font-size:0.72rem;color:#68d391;text-transform:uppercase;letter-spacing:0.08em;">Humidity</div>
                    <div style="font-size:1.1rem;font-weight:600;">{latest.humidity:.0f}%</div>
                </div>
                <div>
                    <div style="font-size:0.72rem;color:#68d391;text-transform:uppercase;letter-spacing:0.08em;">Pressure</div>
                    <div style="font-size:1.1rem;font-weight:600;">{latest.pressure:.0f} hPa</div>
                </div>
                <div>
                    <div style="font-size:0.72rem;color:#68d391;text-transform:uppercase;letter-spacing:0.08em;">Category</div>
                    <div style="font-size:1.1rem;font-weight:600;">{latest.weather_category}</div>
                </div>
            </div>
            <div class="summary-meta">🕐 {ts_str}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_pie:
    st.markdown('<div class="section-header">Weather Distribution</div>', unsafe_allow_html=True)
    st.plotly_chart(build_category_pie(df), use_container_width=True)

st.markdown('<hr class="styled-divider">', unsafe_allow_html=True)

# ── Temperature trend ─────────────────────────────────────────
st.markdown('<div class="section-header">Temperature Trends</div>', unsafe_allow_html=True)
st.plotly_chart(build_temperature_chart(df), use_container_width=True)

# ── Humidity & Wind ───────────────────────────────────────────
st.markdown('<div class="section-header">Atmospheric Metrics</div>', unsafe_allow_html=True)
col_hum, col_wind = st.columns(2)
with col_hum:
    st.plotly_chart(build_humidity_chart(df), use_container_width=True)
with col_wind:
    st.plotly_chart(build_wind_chart(df), use_container_width=True)

# ── Pressure ──────────────────────────────────────────────────
st.plotly_chart(build_pressure_area_chart(df), use_container_width=True)

# ── Bonus analytics ───────────────────────────────────────────
if show_bonus:
    st.markdown('<hr class="styled-divider">', unsafe_allow_html=True)
    st.markdown('<div class="section-header">Bonus Analytics</div>', unsafe_allow_html=True)

    daily_avg = load_daily_avg()
    hottest   = load_hottest_days()

    col_da, col_hot = st.columns(2)

    with col_da:
        if not daily_avg.empty:
            st.plotly_chart(build_daily_avg_chart(daily_avg), use_container_width=True)
        else:
            st.info("No daily average data available yet.")

    with col_hot:
        if not hottest.empty:
            st.markdown("**🔥 Hottest Days Recorded**")
            hottest_display = hottest.copy()
            hottest_display["date"] = hottest_display["date"].dt.strftime("%Y-%m-%d")
            st.dataframe(
                hottest_display[["date", "city", "max_temp_c"]].rename(
                    columns={"date": "Date", "city": "City", "max_temp_c": "Max Temp (°C)"}
                ),
                use_container_width=True,
                hide_index=True,
            )

# ── Raw data table ────────────────────────────────────────────
if show_raw:
    st.markdown('<hr class="styled-divider">', unsafe_allow_html=True)
    st.markdown('<div class="section-header">Raw Data Explorer</div>', unsafe_allow_html=True)

    display_cols = [
        "timestamp", "city", "temperature_c", "temperature_f",
        "feels_like_c", "humidity", "pressure", "wind_speed",
        "weather_description", "weather_category",
    ]
    st.dataframe(
        df[display_cols].sort_values("timestamp", ascending=False).reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )

    csv_data = df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇ Download CSV",
        data=csv_data,
        file_name=f"weather_kottayam_{date.today()}.csv",
        mime="text/csv",
    )

# ── Footer ────────────────────────────────────────────────────
st.markdown('<hr class="styled-divider">', unsafe_allow_html=True)
st.markdown(
    """
    <div style="text-align:center;color:#2d3748;font-size:0.78rem;padding:1rem 0;">
        WeatherPulse · Built with Python, PostgreSQL & Streamlit ·
        Data sourced from OpenWeather API
    </div>
    """,
    unsafe_allow_html=True,
)
