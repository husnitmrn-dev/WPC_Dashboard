import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import timedelta
import io

st.set_page_config(page_title="4G KPI Dashboard", layout="wide")

st.title("📡 4G Cell Performance Dashboard - Online")
st.markdown("Upload file CSV/Excel atau pakai file dari GitHub `data/` folder")

# ========== KPI MAP ==========
KPI_MAP = {
    "Payload": "Total_Payload(GB)",
    "RRC Connected User": "SQM_RRC_Conn_User",
    "CQI": "SQM_CQI",
    "SE": "SQM_DL_SE",
    "DL User Throughput": "DL_User_Thp",
    "UL User Throughput": "UL_User_Thp",
    "TA Average": "SQM_Avg_TA"
}

# ========== SIDEBAR - DATA SOURCE ==========
st.sidebar.header("📂 Data Source")

# Cek apakah ada file default di repo
import os, glob
default_files = glob.glob("data/*")
data_option = st.sidebar.radio("Pilih sumber data", ["Upload File", "File dari GitHub repo"] if default_files else ["Upload File"])

df = None

if data_option == "File dari GitHub repo" and default_files:
    selected_file = st.sidebar.selectbox("Pilih file di /data", default_files)
    if selected_file:
        if selected_file.endswith('.csv'):
            df = pd.read_csv(selected_file)
        else:
            df = pd.read_excel(selected_file)
        st.sidebar.success(f"Loaded: {selected_file} - {len(df)} rows")
else:
    uploaded = st.sidebar.file_uploader("Upload CSV / Excel", type=["csv","xlsx","xls"])
    if uploaded:
        if uploaded.name.endswith('.csv'):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)
        st.sidebar.success(f"Loaded: {uploaded.name}")

if df is None:
    st.info("👆 Upload file dulu di sidebar untuk melihat dashboard. Format header harus sama seperti yang kamu punya.")
    st.code("""
date,kab,Cluster,cellname,Local Cell ID,tower,Band,Sector,Total_Payload(GB),SQM_RRC_Conn_User,SQM_CQI,SQM_DL_SE,DL_User_Thp,UL_User_Thp,SQM_Avg_TA,...
2026-07-20,JAKARTA,Cluster_A,CELL_A_1,1,TOWER001,B3,1,120.5,45,10.2,2.1,25.3,8.1,1.2
    """)
    st.stop()

# ========== PREPROCESS ==========
# auto rename date column case-insensitive
for c in df.columns:
    if c.lower() == 'date':
        df = df.rename(columns={c:'date'})
        break

df['date'] = pd.to_datetime(df['date'])
df = df.sort_values('date')

# ========== FILTERS ==========
st.sidebar.header("🎛️ Filters")

kpi_label = st.sidebar.selectbox("Pilih KPI", list(KPI_MAP.keys()), index=0)
kpi_col = KPI_MAP[kpi_label]
# fallback if column missing
if kpi_col not in df.columns:
    # try find similar
    for col in df.columns:
        if kpi_label.split()[0].lower() in col.lower():
            kpi_col = col
            break

col1, col2, col3, col4 = st.columns(4)
with col1:
    tower_opts = sorted(df['tower'].dropna().unique()) if 'tower' in df.columns else []
    tower_sel = st.multiselect("Tower ID", tower_opts)
with col2:
    band_opts = sorted(df['Band'].dropna().unique()) if 'Band' in df.columns else []
    band_sel = st.multiselect("Band", band_opts)
with col3:
    sector_opts = sorted(df['Sector'].dropna().unique()) if 'Sector' in df.columns else []
    sector_sel = st.multiselect("Sector", sector_opts)
with col4:
    cell_opts = sorted(df['cellname'].dropna().unique()) if 'cellname' in df.columns else []
    cell_sel = st.multiselect("Cellname", cell_opts, max_selections=10)

# apply filter
dff = df.copy()
if tower_sel and 'tower' in dff.columns:
    dff = dff[dff['tower'].isin(tower_sel)]
if band_sel and 'Band' in dff.columns:
    dff = dff[dff['Band'].isin(band_sel)]
if sector_sel and 'Sector' in dff.columns:
    dff = dff[dff['Sector'].isin(sector_sel)]
if cell_sel and 'cellname' in dff.columns:
    dff = dff[dff['cellname'].isin(cell_sel)]

# ========== DATES FOR COMPARISON ==========
st.sidebar.header("📅 WPC Comparison")
wpc_date = st.sidebar.date_input("WPC Date", df['date'].max() - timedelta(days=7))
last_date = st.sidebar.date_input("Last Date", df['date'].max())

# ========== MAIN CHARTS ==========
daily = dff.groupby('date')[kpi_col].mean().reset_index()

st.subheader(f"Trend Harian - {kpi_label} ({kpi_col})")
fig_line = px.line(daily, x='date', y=kpi_col, markers=True, template="plotly_white")
fig_line.update_layout(hovermode="x unified", height=400)
st.plotly_chart(fig_line, use_container_width=True)

st.subheader(f"Area Chart - {kpi_label}")
fig_area = px.area(daily, x='date', y=kpi_col, template="plotly_white")
fig_area.update_layout(height=350)
st.plotly_chart(fig_area, use_container_width=True)

# ========== COMPARISON TABLE ==========
st.subheader("📊 Tabel Perbandingan")

def get_val(target_date):
    target = pd.to_datetime(target_date).date()
    val = dff[dff['date'].dt.date == target][kpi_col].mean()
    if pd.isna(val):
        # cari +-1 hari
        val = dff[(dff['date'].dt.date >= target - timedelta(days=1)) & (dff['date'].dt.date <= target + timedelta(days=1))][kpi_col].mean()
    return val

wpc_d7 = pd.to_datetime(wpc_date) - timedelta(days=7)
last_d7 = pd.to_datetime(last_date) - timedelta(days=7)

vals = {
    "WPC D-7": get_val(wpc_d7),
    "WPC": get_val(wpc_date),
    "Last D-7": get_val(last_d7),
    "Last": get_val(last_date)
}

comp_data = [
    {
        "Periode": "WPC D-7 vs WPC Date",
        "Date A": str(wpc_d7.date()),
        "Val A": round(vals["WPC D-7"],2) if pd.notna(vals["WPC D-7"]) else 0,
        "Date B": str(pd.to_datetime(wpc_date).date()),
        "Val B": round(vals["WPC"],2) if pd.notna(vals["WPC"]) else 0,
        "Delta": round(vals["WPC"]-vals["WPC D-7"],2) if pd.notna(vals["WPC"]) and pd.notna(vals["WPC D-7"]) else 0,
        "Delta %": round((vals["WPC"]-vals["WPC D-7"])/vals["WPC D-7"]*100,2) if vals["WPC D-7"] else 0
    },
    {
        "Periode": "D-7 vs Last Date",
        "Date A": str(last_d7.date()),
        "Val A": round(vals["Last D-7"],2) if pd.notna(vals["Last D-7"]) else 0,
        "Date B": str(pd.to_datetime(last_date).date()),
        "Val B": round(vals["Last"],2) if pd.notna(vals["Last"]) else 0,
        "Delta": round(vals["Last"]-vals["Last D-7"],2) if pd.notna(vals["Last"]) and pd.notna(vals["Last D-7"]) else 0,
        "Delta %": round((vals["Last"]-vals["Last D-7"])/vals["Last D-7"]*100,2) if vals["Last D-7"] else 0
    }
]

df_comp = pd.DataFrame(comp_data)
st.dataframe(df_comp, use_container_width=True)

# styled metrics
c1, c2 = st.columns(2)
with c1:
    st.metric(f"WPC {kpi_label}", f"{comp_data[0]['Val B']}", f"{comp_data[0]['Delta']} ({comp_data[0]['Delta %']}%)")
with c2:
    st.metric(f"Last {kpi_label}", f"{comp_data[1]['Val B']}", f"{comp_data[1]['Delta']} ({comp_data[1]['Delta %']}%)")

# download
st.download_button("Download Comparison CSV", df_comp.to_csv(index=False), "comparison.csv", "text/csv")
