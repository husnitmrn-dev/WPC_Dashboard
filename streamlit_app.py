import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import duckdb
from datetime import timedelta

st.set_page_config(page_title="4G WPC Dashboard - Final Fix", layout="wide")
st.title("📡 4G WPC Dashboard - Final Version")

# ========== 1. KPI SESUAI REQUEST AWAL KAMU (DENGAN NUM/DEN YANG BENAR) ==========
KPI_FORMULA = {
    "Payload": "Total_Payload(GB)",
    "RRC Connected User": "SQM_RRC_Conn_User",
    "CQI": "CQI_Num_MOCN / CQI_Denum_MOCN",  # pakai Num/Den biar weighted
    "SE": "SQM_DL_SE_Num / SQM_DL_SE_Den",
    "DL User Throughput": "SQM_User_DL_Thp_Mbps_Num / SQM_User_DL_Thp_Mbps_Den",
    "UL User Throughput": "SQM_User_UL_Thp_Mbps_Num / SQM_User_UL_Thp_Mbps_Den",
    "TA Average": "SQM_Avg_TA_Num / SQM_Avg_TA_Den",
}

# Fallback jika kolom Num/Den tidak ada, pakai kolom langsung
KPI_FALLBACK = {
    "Payload": ["Total_Payload(GB)", "SQM_DL_Traffic_GB"],
    "RRC Connected User": ["SQM_RRC_Conn_User", "L.Traffic.User.Avg"],
    "CQI": ["SQM_CQI", "CQI_Num_MOCN"],
    "SE": ["SQM_DL_SE", "SQM_DL_SE_Num"],
    "DL User Throughput": ["DL_User_Thp", "SQM_User_DL_Thp_Mbps_Num"],
    "UL User Throughput": ["UL_User_Thp", "SQM_User_UL_Thp_Mbps_Num"],
    "TA Average": ["SQM_Avg_TA", "SQM_Avg_TA_Num"]
}

# ========== 2. LOAD DATA (FIX UNTUK FILE >200MB) ==========
st.sidebar.header("📂 Data Source")
source = st.sidebar.radio("Source", ["Upload Parquet", "Upload CSV", "Google Drive"])

@st.cache_data(show_spinner=True)
def load_and_calc(file_path, is_parquet):
    if is_parquet:
        df = pd.read_parquet(file_path)
    else:
        df = pd.read_csv(file_path, low_memory=False)
    
    # auto detect date column
    date_col = next((c for c in df.columns if c.lower() == 'date'), None)
    if date_col:
        df['date'] = pd.to_datetime(df[date_col])
    else:
        df['date'] = pd.to_datetime(df.iloc[:,0])

    # HITUNG SEMUA KPI NUM/DEN - INI YANG KURANG TADI
    for kpi_label, formula in KPI_FORMULA.items():
        if "/" in formula:
            num, den = [x.strip() for x in formula.split("/")]
            if num in df.columns and den in df.columns:
                df[kpi_label] = df[num] / df[den].replace(0, pd.NA)
            else:
                # fallback
                for fb in KPI_FALLBACK.get(kpi_label, []):
                    if fb in df.columns:
                        df[kpi_label] = df[fb]
                        break
        else:
            if formula in df.columns:
                df[kpi_label] = df[formula]
            else:
                for fb in KPI_FALLBACK.get(kpi_label, []):
                    if fb in df.columns:
                        df[kpi_label] = df[fb]
                        break
    return df

df = None
if source == "Upload Parquet":
    up = st.file_uploader("Upload .parquet", type=["parquet"])
    if up:
        with open("temp.parquet","wb") as f: f.write(up.getbuffer())
        df = load_and_calc("temp.parquet", True)
elif source == "Upload CSV":
    up = st.file_uploader("Upload .csv", type=["csv"])
    if up:
        with open("temp.csv","wb") as f: f.write(up.getbuffer())
        df = load_and_calc("temp.csv", False)
else:
    link = st.text_input("GDrive Link (parquet)")
    if link:
        import gdown
        fid = link.split('/d/')[1].split('/')[0] if '/d/' in link else link.split('id=')[1].split('&')[0]
        gdown.download(f"https://drive.google.com/uc?id={fid}", "gdrive.parquet", quiet=False)
        df = load_and_calc("gdrive.parquet", True)

if df is None:
    st.info("Upload file dulu. Dashboard ini sudah fix untuk semua KPI request kamu.")
    st.stop()

con = duckdb.connect()
con.register('t', df)

# ========== 3. SLICER LENGKAP SESUAI REQUEST ==========
st.sidebar.header("🎛️ Slicer Filter")
# FIX: handling single tuple bug
def make_filter(col_name, selected):
    if not selected:
        return None
    if len(selected) == 1:
        if isinstance(selected[0], (int, float)):
            return f'"{col_name}" = {selected[0]}'
        else:
            return f'"{col_name}" = \'{selected[0]}\''
    else:
        # duckdb needs list
        vals = ", ".join([f"'{x}'" if isinstance(x, str) else str(x) for x in selected])
        return f'"{col_name}" IN ({vals})'

tower_opts = sorted(df['tower'].dropna().unique().tolist()) if 'tower' in df.columns else []
band_opts = sorted(df['Band'].dropna().unique().tolist()) if 'Band' in df.columns else []
sector_opts = sorted(df['Sector'].dropna().unique().tolist()) if 'Sector' in df.columns else []
cellname_opts = sorted(df['cellname'].dropna().unique().tolist())[:500] if 'cellname' in df.columns else []
lcell_opts = sorted(df['Local Cell ID'].dropna().unique().tolist()) if 'Local Cell ID' in df.columns else []

tower_sel = st.sidebar.multiselect("Tower ID", tower_opts)
sector_sel = st.sidebar.multiselect("Sector", sector_opts)
band_sel = st.sidebar.multiselect("Band", band_opts)
cellname_sel = st.sidebar.multiselect("Cellname", cellname_opts)
lcell_sel = st.sidebar.multiselect("Local Cell ID", lcell_opts)

kpi_selected = st.sidebar.selectbox("Pilih KPI Chart", list(KPI_FORMULA.keys()), index=0)

filters = []
for col, sel in [("tower", tower_sel), ("Sector", sector_sel), ("Band", band_sel), ("cellname", cellname_sel), ("Local Cell ID", lcell_sel)]:
    f = make_filter(col, sel)
    if f: filters.append(f)

where_sql = f"WHERE {' AND '.join(filters)}" if filters else ""

# ========== 4. CHART LINE/AREA DINAMIS ==========
st.subheader(f"📈 Trend Harian - {kpi_selected}")

chart_type = st.radio("Chart Type", ["Line", "Area", "Line + Area"], horizontal=True)

daily = con.execute(f'SELECT date::DATE as d, AVG("{kpi_selected}") as val FROM t {where_sql} GROUP BY d ORDER BY d').df()

fig = go.Figure()
if chart_type in ["Line", "Line + Area"]:
    fig.add_trace(go.Scatter(x=daily['d'], y=daily['val'], mode='lines+markers', name=kpi_selected, line=dict(width=3)))
if chart_type in ["Area", "Line + Area"]:
    fig.add_trace(go.Scatter(x=daily['d'], y=daily['val'], fill='tozeroy', name=f"{kpi_selected} Area", opacity=0.35))

fig.update_layout(template="plotly_white", hovermode="x unified", height=450, title=f"{kpi_selected} - Filter: {len(daily)} hari")
st.plotly_chart(fig, use_container_width=True)

# ========== 5. TABEL PERBANDINGAN FIX - D-7 WPC VS WPC & D-7 VS LAST ==========
st.subheader("📊 Tabel Perbandingan (D-7 WPC vs WPC Date, D-7 vs Date Terakhir)")

c1, c2 = st.columns(2)
with c1:
    wpc_date = st.date_input("WPC Date", df['date'].max() - timedelta(days=7))
with c2:
    last_date = st.date_input("Date Terakhir", df['date'].max())

def get_val(target):
    q = f'SELECT AVG("{kpi_selected}") FROM t WHERE date::DATE = \'{target}\''
    if where_sql:
        q = f'SELECT AVG("{kpi_selected}") FROM t {where_sql} AND date::DATE = \'{target}\''
    try:
        return con.execute(q).fetchone()[0]
    except:
        return 0

wpc_d7 = pd.to_datetime(wpc_date) - timedelta(days=7)
last_d7 = pd.to_datetime(last_date) - timedelta(days=7)

v_wpc_d7 = get_val(wpc_d7.date()) or 0
v_wpc = get_val(wpc_date) or 0
v_last_d7 = get_val(last_d7.date()) or 0
v_last = get_val(last_date) or 0

def calc_delta(a,b):
    delta = b - a
    pct = (delta / a * 100) if a != 0 else 0
    return delta, pct

d1, p1 = calc_delta(v_wpc_d7, v_wpc)
d2, p2 = calc_delta(v_last_d7, v_last)

comp = pd.DataFrame([
    {"Perbandingan": "D-7 WPC vs WPC Date", "Date A": str(wpc_d7.date()), "Value A": round(v_wpc_d7,3), "Date B": str(wpc_date), "Value B": round(v_wpc,3), "Delta": round(d1,3), "Delta %": round(p1,2)},
    {"Perbandingan": "D-7 vs Date Terakhir", "Date A": str(last_d7.date()), "Value A": round(v_last_d7,3), "Date B": str(last_date), "Value B": round(v_last,3), "Delta": round(d2,3), "Delta %": round(p2,2)},
])

st.dataframe(comp, use_container_width=True, hide_index=True)

m1, m2 = st.columns(2)
m1.metric(f"{kpi_selected} WPC", f"{round(v_wpc,2)}", f"{round(d1,2)} ({round(p1,2)}%)")
m2.metric(f"{kpi_selected} Last", f"{round(v_last,2)}", f"{round(d2,2)} ({round(p2,2)}%)")

st.download_button("Download Comparison CSV", comp.to_csv(index=False), "wpc_comparison.csv")
