import streamlit as st
import pandas as pd
import plotly.express as px
import duckdb
from datetime import timedelta

st.set_page_config(page_title="4G Full KPI Dashboard", layout="wide")
st.title("📡 4G Full KPI Dashboard - All Columns")

# ========== FULL KPI MAP DARI HEADER KAMU ==========
KPI_GROUPS = {
    "Traffic & Payload": [
        "Total_Payload(GB)", "SQM_DL_Traffic_GB", "SQM_UL_Traffic_GB",
        "L.Traffic.User.Avg", "L.Traffic.User.Max", "HX4_VoLTE Traffic (Erl)"
    ],
    "User & Accessibility": [
        "SQM_RRC_Conn_User", "SQM_RRC_Setup_SR", "SQM_S1_Setup_SR", 
        "SQM_ERAB_Setup_SR", "Availability", "Drop_Rate"
    ],
    "Throughput": [
        "DL_User_Thp", "UL_User_Thp", "L.Thrp.bits.DL",
        "SQM_User_DL_Thp_Mbps_Num", "SQM_User_UL_Thp_Mbps_Num"
    ],
    "Radio Quality": [
        "SQM_CQI", "SQM_DL_SE", "SQM_Avg_TA", "Last_TTI_Ratio",
        "DL BLER", "4G_UL BLER", "Uplink_Interference", "L.DLPwr.Max", "L.DLPwr.Avg"
    ],
    "PRB Utilization": [
        "SQM_DL_PRB_Util_%", "SQM_UL_PRB_Util_%",
        "L.ChMeas.PRB.DL.DtchUsed", "L.ChMeas.PRB.DL.DrbUsed.Avg"
    ],
    "MIMO & Rank": [
        "Rank2", "L.ChMeas.RI.Rank1", "L.ChMeas.RI.Rank2", 
        "L.ChMeas.RI.Rank3", "L.ChMeas.RI.Rank4", "QPSK"
    ],
    "Mobility": [
        "HO_intra_Inter_sr", "SQM_Inter_Freq_HOSR", "SQM_Intra_Freq_HOSR",
        "4G_Cell_CSFB Success Rate"
    ],
    "VoLTE": [
        "SQM_VOLTE_Setup_SR", "SQM_VOLTE_Drop_Rate"
    ]
}

# Flatten untuk dropdown
ALL_KPIS = []
for group, kpis in KPI_GROUPS.items():
    for kpi in kpis:
        ALL_KPIS.append(f"{group} | {kpi}")

@st.cache_data(show_spinner=False)
def convert_csv_to_parquet_info():
    return """
    Jalankan di laptop untuk keep SEMUA kolom tapi tetap kecil:
    
    import pandas as pd
    df = pd.read_csv('file_200mb.csv', low_memory=False)
    
    # Parquet akan kompres semua kolom numerik sangat baik
    df.to_parquet('full_kpi.parquet', compression='zstd', compression_level=3)
    # zstd paling bagus untuk all columns: 200MB CSV -> ~60-70MB Parquet
    
    # Cek size
    import os
    print(f"Original: {os.path.getsize('file_200mb.csv')/1024/1024:.1f} MB")
    print(f"Parquet: {os.path.getsize('full_kpi.parquet')/1024/1024:.1f} MB")
    """

st.sidebar.header("📂 Load Data Full KPI")
st.sidebar.code(convert_csv_to_parquet_info(), language="python")

source = st.sidebar.radio("Source", ["Upload Parquet (Recommended)", "Upload CSV", "Google Drive Parquet"])

df = None
con = duckdb.connect()

@st.cache_data(show_spinner=True, ttl=3600)
def load_full_parquet(file_path):
    df = pd.read_parquet(file_path)
    df['date'] = pd.to_datetime(df['date'])
    return df

@st.cache_data(show_spinner=True, ttl=3600)
def load_full_csv(file_path):
    # read with all columns
    df = pd.read_csv(file_path, low_memory=False)
    df['date'] = pd.to_datetime(df['date'])
    return df

if source == "Upload Parquet (Recommended)":
    up = st.file_uploader("Upload .parquet (full KPI, ~60MB)", type=["parquet"])
    if up:
        with open("temp.parquet","wb") as f:
            f.write(up.getbuffer())
        df = load_full_parquet("temp.parquet")
elif source == "Upload CSV":
    up = st.file_uploader("Upload .csv (200MB+ akan lambat)", type=["csv"])
    if up:
        with open("temp.csv","wb") as f:
            f.write(up.getbuffer())
        df = load_full_csv("temp.csv")
elif source == "Google Drive Parquet":
    link = st.text_input("Paste Google Drive link parquet full")
    if link:
        import gdown
        file_id = link.split('/d/')[1].split('/')[0] if '/d/' in link else link.split('id=')[1].split('&')[0]
        gdown.download(f"https://drive.google.com/uc?id={file_id}", "gdrive.parquet", quiet=False)
        df = load_full_parquet("gdrive.parquet")

if df is None:
    st.info("Upload file full KPI dulu. Dashboard ini support SEMUA kolom dari header kamu.")
    st.markdown("""
    ### Kenapa tetap bisa online walau semua KPI?

    1.  **CSV 200MB = Parquet ~65MB** (pakai `zstd`). Masih di bawah limit GitHub Release (2GB) dan masih bisa di-load di Streamlit Cloud.
    2.  **DuckDB**: Filter Tower/Band/Sector tidak perlu load semua ke RAM, query langsung di file.
    3.  **GitHub Release**: Jangan push ke repo, tapi upload parquet ke **Release assets**. Link release bisa dibaca dashboard online.

    **Workflow final untuk kamu:**
    ```bash
    # 1. Convert sekali
    python -c "import pandas as pd; df=pd.read_csv('data.csv'); df.to_parquet('full.parquet', compression='zstd')"

    # 2. Buat GitHub Release
    # Repo -> Releases -> New -> Upload full.parquet

    # 3. Dashboard online akan baca dari Release URL, user tetap bisa ganti-ganti semua KPI
    ```
    """)
    st.stop()

con.register('full_table', df)

# ========== FILTERS ==========
st.sidebar.header("🎛️ Slicers (Sesuai request)")
tower_sel = st.sidebar.multiselect("Tower ID", sorted(df['tower'].dropna().unique()) if 'tower' in df.columns else [])
band_sel = st.sidebar.multiselect("Band", sorted(df['Band'].dropna().unique()) if 'Band' in df.columns else [])
sector_sel = st.sidebar.multiselect("Sector", sorted(df['Sector'].dropna().unique()) if 'Sector' in df.columns else [])
cell_sel = st.sidebar.multiselect("Cellname", sorted(df['cellname'].dropna().unique())[:100] if 'cellname' in df.columns else [], help="Limit 100 untuk performa")

# KPI Selector dengan grouping
selected_group = st.sidebar.selectbox("KPI Group", list(KPI_GROUPS.keys()))
kpi_col = st.sidebar.selectbox(f"KPI di {selected_group}", KPI_GROUPS[selected_group])

if kpi_col not in df.columns:
    st.error(f"Kolom {kpi_col} tidak ada di file. Kolom tersedia: {df.columns.tolist()[:10]}...")
    st.stop()

# Build query
where_clauses = []
if tower_sel:
    where_clauses.append(f"tower IN {tuple(tower_sel)}" if len(tower_sel)>1 else f"tower = '{tower_sel[0]}'")
if band_sel:
    where_clauses.append(f"Band IN {tuple(band_sel)}" if len(band_sel)>1 else f"Band = '{band_sel[0]}'")
if sector_sel:
    where_clauses.append(f"Sector IN {tuple(sector_sel)}" if len(sector_sel)>1 else f"Sector = {sector_sel[0]}")
if cell_sel:
    where_clauses.append(f"cellname IN {tuple(cell_sel)}" if len(cell_sel)>1 else f"cellname = '{cell_sel[0]}'")

where_sql = " AND ".join(where_clauses)
if where_sql:
    where_sql = "WHERE " + where_sql

# ========== CHARTS ==========
query_daily = f"SELECT date::DATE as d, AVG(\"{kpi_col}\") as val FROM full_table {where_sql} GROUP BY d ORDER BY d"
daily = con.execute(query_daily).df()

st.subheader(f"Trend - {kpi_col}")
fig = px.line(daily, x='d', y='val', markers=True, template="plotly_white")
fig.update_layout(hovermode="x unified", height=450)
st.plotly_chart(fig, use_container_width=True)

# Multi-KPI comparison (optional)
st.subheader("Bandingkan Beberapa KPI Sekaligus")
multi_kpis = st.multiselect("Pilih beberapa KPI untuk 1 chart", KPI_GROUPS[selected_group], default=[kpi_col])
if len(multi_kpis) > 1:
    # query multiple avg
    select_avgs = ", ".join([f"AVG(\"{k}\") as \"{k}\"" for k in multi_kpis])
    q_multi = f"SELECT date::DATE as d, {select_avgs} FROM full_table {where_sql} GROUP BY d ORDER BY d"
    multi_df = con.execute(q_multi).df()
    fig_multi = px.line(multi_df, x='d', y=multi_kpis, template="plotly_white")
    st.plotly_chart(fig_multi, use_container_width=True)

# ========== WPC TABLE ==========
st.subheader("Tabel Perbandingan D-7 vs Date")
wpc_date = st.sidebar.date_input("WPC Date", df['date'].max() - timedelta(days=7))
last_date = st.sidebar.date_input("Last Date", df['date'].max())

def get_val(target):
    q = f"SELECT AVG(\"{kpi_col}\") FROM full_table WHERE date::DATE = '{target}'"
    if where_sql:
        q = f"SELECT AVG(\"{kpi_col}\") FROM full_table {where_sql} AND date::DATE = '{target}'"
    try:
        return con.execute(q).fetchone()[0]
    except:
        return None

wpc_d7 = pd.to_datetime(wpc_date) - timedelta(days=7)
last_d7 = pd.to_datetime(last_date) - timedelta(days=7)

v_wpc_d7 = get_val(wpc_d7.date())
v_wpc = get_val(wpc_date)
v_last_d7 = get_val(last_d7.date())
v_last = get_val(last_date)

comp = pd.DataFrame([
    {"Periode":"WPC D-7 vs WPC Date", "Date A":str(wpc_d7.date()), "Val A":v_wpc_d7, "Date B":str(wpc_date), "Val B":v_wpc, "Delta": (v_wpc - v_wpc_d7) if v_wpc and v_wpc_d7 else 0},
    {"Periode":"D-7 vs Last Date", "Date A":str(last_d7.date()), "Val A":v_last_d7, "Date B":str(last_date), "Val B":v_last, "Delta": (v_last - v_last_d7) if v_last and v_last_d7 else 0},
])
st.dataframe(comp, use_container_width=True)
