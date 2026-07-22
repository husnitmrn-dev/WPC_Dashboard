# 4G KPI Dashboard - GitHub Online

Dashboard interaktif untuk monitoring KPI 4G: Payload, RRC Connected User, CQI, SE, DL/UL Throughput, TA Average.

## Fitur
- Line chart & Area chart dinamis (Plotly)
- Filter slicer: Tower ID, Band, Sector, Cellname, Local Cell ID
- Tabel perbandingan: D-7 WPC vs WPC Date, D-7 vs Last Date dengan Delta & Delta %
- Import file langsung dari dashboard (CSV/Excel) atau dari folder `data/` di repo

## Struktur Repo
```
.
├── streamlit_app.py   # Main app
├── requirements.txt
├── README.md
└── data/              # Taruh file CSV/Excel kamu disini (opsional)
    └── kpi_sample.csv
```

## Cara Deploy Online (Gratis)

### Opsi 1: Streamlit Cloud (Rekomendasi - 2 menit jadi)
1. Push repo ini ke GitHub
2. Buka https://share.streamlit.io/
3. Login dengan GitHub -> New App -> Pilih repo kamu -> file `streamlit_app.py`
4. Deploy! Dapat link https://yourapp.streamlit.app
5. Upload file CSV/Excel langsung dari dashboard online

### Opsi 2: GitHub + Render (untuk Dash version)
Jika pakai Dash (`app_dashboard_upload.py`):
- Buat `render.yaml` atau deploy via Render dashboard
- Start command: `gunicorn app_dashboard_upload:server`

## Cara Pakai Lokal
```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## File Upload
Dashboard support 2 mode:
1. **Upload File** - user upload CSV/Excel dari browser
2. **File dari GitHub repo** - otomatis load file dari folder `data/` (cocok untuk data master)

Jika file besar (>200MB), pakai GitHub LFS atau simpan di Google Drive dan load via link.
