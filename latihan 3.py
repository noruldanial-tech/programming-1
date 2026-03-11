import streamlit as st
import pandas as pd
import numpy as np
import geopandas as gpd
from shapely.geometry import Polygon, Point, LineString
import folium
from streamlit_folium import folium_static

# 1. KONFIGURASI HALAMAN
st.set_page_config(page_title="PUO Lot Survey System", layout="wide")

# --- INISIALISASI DATABASE PENGGUNA ---
if "user_db" not in st.session_state:
    st.session_state["user_db"] = {
        "F1058": {"nama": "HAZIQ", "pwd": "admin123"},
        "F1061": {"nama": "ASYRAFF", "pwd": "admin123"},
        "F1050": {"nama": "DANIAL", "pwd": "admin123"}
    }

# --- FUNGSI LOGIN ---
def login():
    if 'logged_in' not in st.session_state:
        st.session_state['logged_in'] = False

    if not st.session_state['logged_in']:
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.image("https://www.puo.edu.my/webportal/wp-content/uploads/2023/12/Poli_Logo1-1024x599.png", width=300)
            st.markdown("### 🔑 Log Masuk Sistem")
            
            username = st.text_input("Username (No. Pendaftaran)")
            password = st.text_input("Password", type="password")
            
            if st.button("Masuk"):
                db = st.session_state["user_db"]
                if username in db and db[username]["pwd"] == password:
                    st.session_state['logged_in'] = True
                    st.session_state['user_name'] = db[username]["nama"]
                    st.rerun()
                else:
                    st.error("Username atau Password salah!")
        return False
    return True

# Jalankan fungsi login
if login():
    # Papar Nama Pengguna di Sidebar
    st.sidebar.markdown(f"👤 **Selamat Datang, {st.session_state['user_name']}**")
    if st.sidebar.button("Log Keluar"):
        st.session_state['logged_in'] = False
        st.rerun()

    # --- CUSTOM CSS ---
    st.markdown("""
        <style>
        .header-box {
            background-color: white;
            padding: 25px;
            border-radius: 10px;
            border-left: 10px solid #dc3545;
            color: black;
            box-shadow: 2px 2px 15px rgba(0,0,0,0.3);
            margin-bottom: 20px;
        }
        .stMetric { background-color: #1e1e1e; padding: 15px; border-radius: 10px; color: white; }
        </style>
        """, unsafe_allow_html=True)

    # --- HEADER ---
    col_logo, col_title = st.columns([1, 3])
    with col_logo:
        st.image("https://www.puo.edu.my/webportal/wp-content/uploads/2023/12/Poli_Logo1-1024x599.png", width=220)

    with col_title:
        st.markdown("""
            <div class="header-box">
                <h1 style='margin:0; font-family: sans-serif; font-size: 32pt;'>LOT SURVEY</h1>
                <p style='margin:0; font-size: 14pt; color: #555;'>Politeknik Ungku Omar | Jabatan Kejuruteraan Awam</p>
            </div>
        """, unsafe_allow_html=True)

    # --- SIDEBAR ---
    st.sidebar.header("⚙️ Kawalan Paparan")
    sz_marker = st.sidebar.slider("Saiz Marker Stesen", 5, 40, 22)
    sz_font = st.sidebar.slider("Saiz Bearing/Jarak", 8, 25, 12)
    zoom_lvl = st.sidebar.slider("Tahap Zoom Awal", 10, 25, 19)
    poly_color = st.sidebar.color_picker("Warna Poligon", "#FFFF00")

    st.sidebar.markdown("---")
    uploaded_file = st.sidebar.file_uploader("Muat naik fail CSV (STN, E, N)", type=["csv"])
    base_map = st.sidebar.radio("Pilihan Peta:", ["Google Hybrid (Satelit)", "Peta Jalan (OSM)"], index=0)

    if uploaded_file is not None:
        df = pd.read_csv(uploaded_file)
        
        if 'E' in df.columns and 'N' in df.columns:
            try:
                # --- PROSES DATA ---
                gdf_pts_rso = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.E, df.N), crs="EPSG:4390")
                gdf_pts_wgs = gdf_pts_rso.to_crs("EPSG:4326")
                
                df['lat'], df['lon'] = gdf_pts_wgs.geometry.y, gdf_pts_wgs.geometry.x
                coords_meter = df[['E', 'N']].values.tolist()

                lines_list = []
                for i in range(len(coords_meter)):
                    p1, p2 = coords_meter[i], coords_meter[(i+1) % len(coords_meter)]
                    de, dn = p2[0]-p1[0], p2[1]-p1[1]
                    dist = np.sqrt(de**2 + dn**2)
                    brg_raw = np.degrees(np.arctan2(de, dn)) % 360
                    
                    deg = int(brg_raw); mnt = int((brg_raw - deg) * 60)
                    sec = round(((brg_raw - deg) * 60 - mnt) * 60)
                    if sec == 60: sec = 0; mnt += 1
                    brg_dms = f"{deg}°{mnt:02d}'{sec:02d}\""

                    line_geom = LineString([Point(p1), Point(p2)])
                    lines_list.append({
                        'geometry': line_geom,
                        'Dari_STN': int(df.STN.iloc[i]),
                        'Ke_STN': int(df.STN.iloc[(i+1)%len(df)]),
                        'Bearing': brg_dms,
                        'Jarak_m': round(dist, 3)
                    })
                
                gdf_lines_rso = gpd.GeoDataFrame(lines_list, crs="EPSG:4390")
                gdf_lines_wgs = gdf_lines_rso.to_crs("EPSG:4326")

                poly_geom = Polygon(coords_meter)
                area_val = poly_geom.area
                perim_val = poly_geom.length
                gdf_poly_wgs = gpd.GeoDataFrame([{
                    'geometry': poly_geom, 
                    'Luas_m2': round(area_val, 3), 
                    'Perim_m': round(perim_val, 3)
                }], crs="EPSG:4390").to_crs("EPSG:4326")

                # --- PETA ---
                m = folium.Map(location=[df['lat'].mean(), df['lon'].mean()], zoom_start=zoom_lvl, max_zoom=25)
                
                if "Google Hybrid" in base_map:
                    folium.TileLayer(
                        tiles='https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
                        attr='Google', name='Google Hybrid', max_zoom=25, max_native_zoom=22, overlay=False
                    ).add_to(m)

                # --- POPUP MAKLUMAT LOT (GAYA KAD BERSIH) ---
                surveyor_name = "NORUL DANIAL AFIQ"
                popup_html = f"""
                <div style="font-family: 'Arial', sans-serif; min-width: 180px; padding: 5px;">
                    <b style="color: #007bff; font-size: 11pt; display: block; margin-bottom: 10px;">MAKLUMAT LOT</b>
                    <div style="font-size: 10pt; line-height: 1.5;">
                        <b>Surveyor:</b> {surveyor_name}<br>
                        <b>Luas:</b> {area_val:.3f} m²<br>
                        <b>Perimeter:</b> {perim_val:.3f} m
                    </div>
                </div>
                """
                
                folium.GeoJson(
                    gdf_poly_wgs,
                    style_function=lambda x: {
                        'fillColor': poly_color, 'color': poly_color, 'weight': 3, 'fillOpacity': 0.3
                    },
                    tooltip="Klik untuk Maklumat Lot",
                    popup=folium.Popup(popup_html, max_width=300)
                ).add_to(m)

                # Label Bearing & Jarak
                for i in range(len(coords_meter)):
                    w1, w2 = (df.lat.iloc[i], df.lon.iloc[i]), (df.lat.iloc[(i+1)%len(df)], df.lon.iloc[(i+1)%len(df)])
                    angle = np.degrees(np.arctan2(w2[0]-w1[0], w2[1]-w1[1]))
                    if angle > 90: angle -= 180
                    if angle < -90: angle += 180
                    
                    label = f"{lines_list[i]['Bearing']}<br>{lines_list[i]['Jarak_m']}m"
                    
                    folium.Marker(
                        location=[(w1[0]+w2[0])/2, (w1[1]+w2[1])/2],
                        icon=folium.DivIcon(html=f'''
                            <div style="font-size:{sz_font}pt; color:{poly_color}; font-weight:bold; 
                            text-align:center; text-shadow:2px 2px 2px #000; 
                            transform:translate(-50%,-50%) rotate({-angle}deg); width:150px;">
                                {label}
                            </div>''')
                    ).add_to(m)

                # --- POPUP MAKLUMAT STESEN (GAYA KAD DENGAN TAJUK MERAH) ---
                for i, row in df.iterrows():
                    popup_stn_content = f"""
                    <div style="font-family: 'Arial', sans-serif; min-width: 140px; padding: 5px;">
                        <b style="color: #d9534f; font-size: 11pt; display: block; margin-bottom: 10px;">STESEN {int(row['STN'])}</b>
                        <div style="font-size: 10pt; line-height: 1.5;">
                            <b>E:</b> {row['E']:.3f}<br>
                            <b>N:</b> {row['N']:.3f}
                        </div>
                    </div>
                    """
                    
                    folium.CircleMarker(
                        [row['lat'], row['lon']], 
                        radius=sz_marker/3, color='white', weight=2, fill=True, fill_color='red', fill_opacity=1,
                        popup=folium.Popup(popup_stn_content, max_width=250),
                        tooltip=f"Klik Stesen {int(row['STN'])}"
                    ).add_to(m)
                    
                    folium.Marker(
                        [row['lat'], row['lon']], 
                        icon=folium.DivIcon(html=f'''
                            <b style="color:white; font-size:{sz_font}pt; transform:translate(-50%,-130%); 
                            display:block; text-align:center; width:30px; text-shadow: 2px 2px 2px #000;">
                                {int(row["STN"])}
                            </b>''')
                    ).add_to(m)

                # --- OUTPUT STREAMLIT ---
                col_map, col_info = st.columns([3, 1])
                with col_map:
                    folium_static(m, width=950, height=600)
                with col_info:
                    st.metric("Luas (m²)", f"{area_val:.3f}")
                    st.metric("Perimeter (m)", f"{perim_val:.3f}")
                    st.markdown(f"**Surveyor:** \n{surveyor_name}")
                    st.markdown("---")
                    combined_gdf = pd.concat([gdf_pts_wgs, gdf_lines_wgs, gdf_poly_wgs], ignore_index=True)
                    st.download_button("🚀 Export GeoJSON", data=combined_gdf.to_json(), file_name="lot_survey.geojson")

            except Exception as e:
                st.error(f"Ralat: {e}")
    else:
        st.info("Sila muat naik fail CSV.")