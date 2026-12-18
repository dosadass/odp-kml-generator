import base64
import html
import io
import zipfile
from datetime import datetime

import pandas as pd
import requests
import simplekml
import streamlit as st
from simplekml import Snippet


# =========================================================
# KONFIGURASI APLIKASI
# =========================================================

st.set_page_config(
    page_title="ODP Tools - KML / KMZ Generator",
    page_icon="📍",
    layout="wide",
)

TODAY = datetime.now().strftime("%d %b %Y")

IDLE_ICON = "https://maps.google.com/mapfiles/kml/paddle/blu-blank.png"
FULL_ICON = "https://maps.google.com/mapfiles/kml/paddle/red-blank.png"

CST_ICONS = {
    "🏠 Rumah": "https://maps.google.com/mapfiles/kml/shapes/homegardenbusiness.png",
    "👤 Orang": "https://maps.google.com/mapfiles/kml/pal2/icon18.png",
    "📍 Penanda Customer": "https://maps.google.com/mapfiles/kml/pal2/icon19.png",
}

# Session state untuk mempertahankan pilihan ikon CST saat Streamlit rerun.
# Pulihkan pilihan ikon jika session lama masih menyimpan nama ikon versi sebelumnya.
DEFAULT_CST_ICON = "🏠 Rumah"

if st.session_state.get("cst_icon_name") not in CST_ICONS:
    st.session_state.cst_icon_name = DEFAULT_CST_ICON

# Selalu sinkronkan URL dengan nama ikon yang valid.
st.session_state.cst_icon_url = CST_ICONS[st.session_state.cst_icon_name]

# Selectbox dialog juga bisa menyimpan pilihan lama setelah aplikasi di-update.
if st.session_state.get("pilihan_icon_cst") not in CST_ICONS:
    st.session_state.pilihan_icon_cst = st.session_state.cst_icon_name


# =========================================================
# CSS / TAMPILAN
# =========================================================

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 25px;
        max-width: 1400px;
    }

    section[data-testid="stSidebar"] {
        background: #f8fafc;
        border-right: 1px solid #e5e7eb;
    }

    div[data-testid="stVerticalBlock"] > div {
        gap: 1rem;
    }

    .hero {
        background: linear-gradient(135deg, #0f172a, #1d4ed8);
        border-radius: 18px;
        padding: 40px 30px;
        color: white;
        margin-bottom: 18px;
        box-shadow: 0 8px 20px rgba(0, 0, 0, .12);
    }

    .hero h1 {
        font-size: 34px;
        margin: 0 0 6px;
    }

    .hero p {
        font-size: 14px;
        margin: 0;
        color: #dbeafe;
    }

    .section-card {
        background: white;
        padding: 14px 18px;
        border-radius: 12px;
        border: 1px solid #e5e7eb;
        box-shadow: 0 3px 10px rgba(0, 0, 0, .04);
        margin-bottom: 12px;
    }

    .metric-card {
        background: white;
        padding: 18px 12px;
        border-radius: 16px;
        border: 1px solid #ececec;
        text-align: center;
        box-shadow: 0 5px 12px rgba(0, 0, 0, .04);
    }

    .metric-card h1 {
        font-size: 38px;
        margin: 0;
        color: #2563eb;
    }

    .metric-card p {
        margin: 0;
        color: #64748b;
        font-size: 14px;
    }

    .stButton > button {
        width: 100%;
        min-height: 56px;
        border: none;
        border-radius: 14px;
        background: linear-gradient(135deg, #2563eb, #1d4ed8);
        color: white;
        font-size: 16px;
        font-weight: 700;
        transition: .25s;
        box-shadow: 0 8px 20px rgba(37, 99, 235, .20);
    }

    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 28px rgba(37, 99, 235, .30);
        color: white;
    }

    hr {
        margin: 25px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# SIDEBAR NAVIGASI
# =========================================================

with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center; padding: 8px 0 12px;">
            <h2 style="margin-bottom:2px;">📍 ODP TOOLS</h2>
            <div style="font-size:14px; color:#64748B;">
                District Management
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("---")
    st.caption("MENU CONVERTER")

    halaman = st.radio(
        "Pilih converter",
        ["Converter ODP", "Converter CST"],
        key="halaman_converter",
        label_visibility="collapsed",
    )

    st.markdown("---")

    if halaman == "Converter ODP":
        st.info("🔵 IDLE = Biru  |  🔴 FULL = Merah")
    else:
        st.info(f"Ikon CST aktif: {st.session_state.cst_icon_name}")


# =========================================================
# HEADER HALAMAN
# =========================================================

if halaman == "Converter ODP":
    page_title = "ODP KML / KMZ Generator"
    page_description = (
        "Converter khusus data ODP. Mengubah Excel ODP menjadi file "
        "KML / KMZ siap digunakan di Google Earth."
    )
    section_title = "1. Upload File Excel ODP"
    upload_label = "Upload file Excel ODP terbaru"
    output_prefix = "ODP_Master"
    point_type_label = "ODP"
else:
    page_title = "CST KML / KMZ Generator"
    page_description = (
        "Converter khusus data Customer / CST. Mengubah Excel Customer "
        "menjadi file KML / KMZ siap digunakan di Google Earth."
    )
    section_title = "1. Upload File Excel CST"
    upload_label = "Upload file Excel Customer / CST terbaru"
    output_prefix = "CST_Master"
    point_type_label = "Customer / CST"

st.markdown(
    f"""
    <div class="hero">
        <h1>{page_title}</h1>
        <p>{page_description}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f"""
    <div class="section-card">
        <h3 style="margin:0;">{section_title}</h3>
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# DIALOG PILIH ICON CST
# =========================================================

@st.dialog("🎨 Pilih Icon Customer")
def pilih_icon_cst():
    st.write("Pilih ikon yang akan digunakan untuk semua titik Customer / CST.")

    icon_options = list(CST_ICONS.keys())

    # Pengaman tambahan agar nama ikon lama tidak menyebabkan ValueError.
    current_icon = st.session_state.get("cst_icon_name")
    if current_icon not in icon_options:
        current_icon = DEFAULT_CST_ICON
        st.session_state.cst_icon_name = current_icon
        st.session_state.cst_icon_url = CST_ICONS[current_icon]

    pilihan = st.selectbox(
        "Icon Customer",
        icon_options,
        index=icon_options.index(current_icon),
        key="pilihan_icon_cst",
    )

    st.markdown(
        f"""
        <div style="
            text-align:center;
            padding:20px;
            border:1px solid #e5e7eb;
            border-radius:12px;
            margin-top:10px;
        ">
            <p style="margin-bottom:8px;color:#64748b;">Preview Icon</p>
            <img src="{CST_ICONS[pilihan]}" width="50">
            <br>
            <b>{html.escape(pilihan)}</b>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("✅ Gunakan Icon Ini", use_container_width=True):
        st.session_state.cst_icon_name = pilihan
        st.session_state.cst_icon_url = CST_ICONS[pilihan]
        st.rerun()


# =========================================================
# FUNGSI PEMBACAAN EXCEL DAN KOORDINAT
# =========================================================

def read_excel_auto_header(uploaded):
    """Mencari header ODP/CST secara otomatis, lalu membaca Excel."""
    uploaded.seek(0)
    raw = pd.read_excel(uploaded, header=None)

    header_index = None
    for i in range(min(15, len(raw))):
        row_values = raw.iloc[i].astype(str).str.strip().tolist()

        # Kenali format header ODP maupun CST.
        row_set = set(row_values)
        odp_header = {"Code", "Kelurahan", "Kecamatan"}.issubset(row_set)
        cst_header = {"Account No", "Lat", "Long"}.issubset(row_set)
        if odp_header or cst_header:
            header_index = i
            break

    uploaded.seek(0)
    if header_index is not None:
        df_read = pd.read_excel(uploaded, header=header_index)
    else:
        df_read = pd.read_excel(uploaded)

    df_read.columns = df_read.columns.astype(str).str.strip()
    return df_read


def is_valid_coordinate(value):
    """Memastikan isi kolom memiliki format latitude,longitude."""
    try:
        parts = str(value).strip().split(",")
        if len(parts) != 2:
            return False

        lat = float(parts[0].strip())
        lon = float(parts[1].strip())

        return -90 <= lat <= 90 and -180 <= lon <= 180
    except (ValueError, TypeError):
        return False


def find_coordinate_columns(df_read):
    """
    Mendukung dua format:
    1. Satu kolom gabungan berisi latitude,longitude.
    2. Dua kolom terpisah bernama Lat dan Long.
    """
    normalized = {str(col).strip().lower(): col for col in df_read.columns}

    lat_col = normalized.get("lat") or normalized.get("latitude")
    lon_col = normalized.get("long") or normalized.get("lon") or normalized.get("longitude")

    if lat_col is not None and lon_col is not None:
        lat_sample = pd.to_numeric(df_read[lat_col], errors="coerce")
        lon_sample = pd.to_numeric(df_read[lon_col], errors="coerce")
        valid = (
            lat_sample.between(-90, 90)
            & lon_sample.between(-180, 180)
        )
        if valid.any():
            return {"type": "separate", "lat_col": lat_col, "lon_col": lon_col}

    for col in df_read.columns:
        sample = df_read[col].dropna().astype(str).head(100)
        if any(is_valid_coordinate(value) for value in sample):
            return {"type": "combined", "coord_col": col}

    return None


def clean_folder_value(value):
    if pd.isna(value):
        return "(Kosong)"
    return str(value).strip() or "(Kosong)"


def make_balloon_description(point_name, status, lat, lon, header_color, row, coord_cols):
    """Membuat tabel informasi yang tampil saat marker diklik di Google Earth."""
    table_rows = ""

    for col in row.index:
        if col in coord_cols:
            continue

        value = row[col]
        if pd.isna(value):
            value = "-"
        else:
            value = str(value)

        table_rows += (
            "<tr>"
            f"<td><b>{html.escape(str(col))}</b></td>"
            f"<td>{html.escape(value)}</td>"
            "</tr>"
        )

    safe_name = html.escape(str(point_name))

    return f"""
    <div style="font-family:Arial; font-size:12px;">
        <table border="1" cellpadding="5" cellspacing="0" width="300">
            <tr>
                <th colspan="2" bgcolor="{header_color}">
                    <font color="white">{safe_name}</font>
                </th>
            </tr>
            {table_rows}
            <tr><td><b>Status</b></td><td>{html.escape(str(status))}</td></tr>
            <tr><td><b>Lat</b></td><td>{lat}</td></tr>
            <tr><td><b>Long</b></td><td>{lon}</td></tr>
        </table>
    </div>
    """


# =========================================================
# UPLOAD FILE
# =========================================================

uploaded_file = st.file_uploader(
    upload_label,
    type=["xlsx", "xls"],
    key="excel_upload",
)

if uploaded_file is None:
    st.info(f"Silakan upload file Excel untuk membuka pengaturan {point_type_label}.")

    with st.sidebar:
        st.caption("PENGATURAN FOLDER")
        for level in range(1, 4):
            st.selectbox(
                f"Folder Level {level}",
                ["Upload Excel dulu"],
                disabled=True,
                key=f"disabled_folder_{level}",
            )

else:
    try:
        df = read_excel_auto_header(uploaded_file)
    except Exception as exc:
        st.error(f"Gagal membaca file Excel: {exc}")
        st.stop()

    if df.empty:
        st.error("File Excel tidak memiliki data.")
        st.stop()

    coordinate_info = find_coordinate_columns(df)

    if coordinate_info is None:
        st.error(
            "Koordinat tidak ditemukan. Untuk CST, pastikan tersedia kolom "
            "'Lat' dan 'Long'. Untuk ODP, bisa menggunakan satu kolom "
            "gabungan dengan format latitude,longitude."
        )
        st.stop()

    if coordinate_info["type"] == "separate":
        coord_cols = {
            coordinate_info["lat_col"],
            coordinate_info["lon_col"],
        }
        coordinate_label = (
            f"{coordinate_info['lat_col']} + {coordinate_info['lon_col']}"
        )
    else:
        coord_cols = {coordinate_info["coord_col"]}
        coordinate_label = str(coordinate_info["coord_col"])

    # Semua kolom data selain koordinat tetap bisa dijadikan folder.
    folder_columns = [col for col in df.columns if col not in coord_cols]

    if not folder_columns:
        st.error("Tidak ada kolom yang dapat digunakan sebagai folder.")
        st.stop()

    # =====================================================
    # PENGATURAN CST
    # =====================================================

    if halaman == "Converter CST":
        col_info, col_button = st.columns([3, 1])

        with col_info:
            st.info(f"👤 Ikon CST saat ini: **{st.session_state.cst_icon_name}**")

        with col_button:
            if st.button("🎨 Pilih Icon", use_container_width=True):
                pilih_icon_cst()

    # =====================================================
    # PENGATURAN FOLDER DI SIDEBAR
    # =====================================================

    with st.sidebar:
        st.markdown("---")
        st.caption("PENGATURAN FOLDER")

        if halaman == "Converter ODP":
            default_folder_1 = (
                "Region" if "Region" in folder_columns else folder_columns[0]
            )
            default_folder_2 = (
                "District Name" if "District Name" in folder_columns
                else "Tidak dipisah"
            )
            default_folder_3 = "Tidak dipisah"
        else:
            # Default CST: kelompokkan berdasarkan ODP, lalu district,
            # kemudian kelurahan. Semua pilihan tetap bisa diubah user.
            default_folder_1 = next(
                (
                    col for col in ["ODP Code", "District Name", "Kecamatan"]
                    if col in folder_columns
                ),
                folder_columns[0],
            )
            default_folder_2 = (
                "District Name"
                if "District Name" in folder_columns
                and default_folder_1 != "District Name"
                else "Tidak dipisah"
            )
            default_folder_3 = (
                "Kelurahan"
                if "Kelurahan" in folder_columns
                and "Kelurahan" not in [default_folder_1, default_folder_2]
                else "Tidak dipisah"
            )

        folder1 = st.selectbox(
            "Folder Level 1",
            folder_columns,
            index=folder_columns.index(default_folder_1),
            key=f"{halaman}_folder1",
        )

        folder2_options = ["Tidak dipisah"] + folder_columns
        folder2 = st.selectbox(
            "Folder Level 2",
            folder2_options,
            index=folder2_options.index(default_folder_2),
            key=f"{halaman}_folder2",
        )

        folder3_options = ["Tidak dipisah"] + folder_columns
        folder3 = st.selectbox(
            "Folder Level 3",
            folder3_options,
            index=folder3_options.index(default_folder_3),
            key=f"{halaman}_folder3",
        )

        st.markdown("---")
        st.markdown("### 👁 Preview Struktur")

        preview_lines = [str(folder1)]
        if folder2 != "Tidak dipisah":
            preview_lines.append(f"└── {folder2}")
        if folder3 != "Tidak dipisah":
            preview_lines.append(f"    └── {folder3}")
        preview_lines.append(f"        └── {point_type_label}")

        st.code("\n".join(preview_lines), language=None)

    # Peringatan jika pengguna memilih kolom folder yang sama berulang.
    selected_folder_columns = [folder1]
    if folder2 != "Tidak dipisah":
        selected_folder_columns.append(folder2)
    if folder3 != "Tidak dipisah":
        selected_folder_columns.append(folder3)

    if len(selected_folder_columns) != len(set(selected_folder_columns)):
        st.warning(
            "Ada kolom folder yang dipilih lebih dari satu kali. "
            "Pilih kolom yang berbeda atau ubah level tersebut menjadi "
            "'Tidak dipisah'."
        )

    # =====================================================
    # INFORMASI DATA DAN TOMBOL AKSI
    # =====================================================

    st.success(f"📍 Koordinat terdeteksi di kolom: **{coordinate_label}**")
    st.info(f"📊 Total data yang terbaca: **{len(df):,} baris**")

    if halaman == "Converter ODP":
        st.info("🔵 IDLE = Biru  |  🔴 FULL = Merah")

    col_generate, col_publish = st.columns(2)

    with col_generate:
        generate = st.button(
            "🚀 Generate Buat file KML & KMZ",
            use_container_width=True,
            key=f"{halaman}_generate",
        )

    with col_publish:
        publish = st.button(
            "☁️ Publish ke GitHub",
            use_container_width=True,
            key=f"{halaman}_publish",
        )

    st.divider()

    # =====================================================
    # PROSES GENERATE / PUBLISH
    # =====================================================

    if generate or publish:
        if len(selected_folder_columns) != len(set(selected_folder_columns)):
            st.error("Perbaiki pilihan folder yang duplikat sebelum melanjutkan.")
            st.stop()

        kml_path = f"{output_prefix}.kml"
        kmz_path = f"{output_prefix}.kmz"

        kml = simplekml.Kml(name=f"{point_type_label} Update {TODAY}")
        stats = {"total": 0, "skipped": 0, "idle": 0, "full": 0}

        def create_point(target_folder, row):
            try:
                if coordinate_info["type"] == "separate":
                    lat = float(pd.to_numeric(
                        row[coordinate_info["lat_col"]], errors="raise"
                    ))
                    lon = float(pd.to_numeric(
                        row[coordinate_info["lon_col"]], errors="raise"
                    ))
                else:
                    coord = str(row[coordinate_info["coord_col"]]).strip()
                    lat_text, lon_text = coord.split(",")
                    lat = float(lat_text.strip())
                    lon = float(lon_text.strip())

                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError("Koordinat di luar rentang")
            except (ValueError, TypeError):
                stats["skipped"] += 1
                return

            # ---------------------------------------------
            # STATUS DAN ICON
            # ---------------------------------------------

            if halaman == "Converter ODP":
                if "Capacity" in df.columns and "Active" in df.columns:
                    capacity = pd.to_numeric(row["Capacity"], errors="coerce")
                    active = pd.to_numeric(row["Active"], errors="coerce")

                    capacity = 0 if pd.isna(capacity) else int(capacity)
                    active = 0 if pd.isna(active) else int(active)

                    status = (
                        "FULL"
                        if capacity > 0 and active >= capacity
                        else "IDLE"
                    )
                else:
                    status = "IDLE"

                if status == "FULL":
                    icon_url = FULL_ICON
                    header_color = "#E53935"
                    stats["full"] += 1
                else:
                    icon_url = IDLE_ICON
                    header_color = "#4285F4"
                    stats["idle"] += 1

            else:
                status = "CUSTOMER"
                icon_url = st.session_state.cst_icon_url
                header_color = "#16A34A"

            # ---------------------------------------------
            # NAMA TITIK
            # ---------------------------------------------

            if halaman == "Converter ODP":
                preferred_names = ["Code", "Name", "ID"]
            else:
                # Sesuai format Excel CST: nama titik diambil dari Account No.
                preferred_names = ["Account No"]

            point_name = None
            for name_col in preferred_names:
                if name_col in df.columns and pd.notna(row[name_col]):
                    candidate = str(row[name_col]).strip()
                    if candidate and candidate.lower() != "nan":
                        point_name = candidate
                        break

            if not point_name:
                point_name = f"{point_type_label} {stats['total'] + 1}"

            # ---------------------------------------------
            # POPUP / BALLOON
            # ---------------------------------------------

            desc = make_balloon_description(
                point_name=point_name,
                status=status,
                lat=lat,
                lon=lon,
                header_color=header_color,
                row=row,
                coord_cols=coord_cols,
            )

            # KML menggunakan urutan longitude, latitude.
            point = target_folder.newpoint(
                name=point_name,
                coords=[(lon, lat)],
            )

            point.description = ""
            point.snippet = Snippet("", maxlines=0)
            point.style.balloonstyle.text = desc
            point.style.iconstyle.icon.href = icon_url
            point.style.iconstyle.scale = 1.2

            stats["total"] += 1

        # ---------------------------------------------
        # PEMBUATAN STRUKTUR FOLDER
        # ---------------------------------------------

        try:
            grouped_level_1 = df.groupby(folder1, dropna=False, sort=True)

            for value1, df1 in grouped_level_1:
                folder_a = kml.newfolder(name=clean_folder_value(value1))

                if folder2 == "Tidak dipisah":
                    for _, row in df1.iterrows():
                        create_point(folder_a, row)
                    continue

                for value2, df2 in df1.groupby(folder2, dropna=False, sort=True):
                    folder_b = folder_a.newfolder(name=clean_folder_value(value2))

                    if folder3 == "Tidak dipisah":
                        for _, row in df2.iterrows():
                            create_point(folder_b, row)
                        continue

                    for value3, df3 in df2.groupby(
                        folder3, dropna=False, sort=True
                    ):
                        folder_c = folder_b.newfolder(
                            name=clean_folder_value(value3)
                        )

                        for _, row in df3.iterrows():
                            create_point(folder_c, row)

            # Simpan KML ke memori, kemudian masukkan sebagai doc.kml ke KMZ.
            kml_buffer = io.BytesIO()
            kml_bytes = kml.kml().encode("utf-8")
            kml_buffer.write(kml_bytes)

            with open(kml_path, "wb") as kml_file:
                kml_file.write(kml_bytes)

            with zipfile.ZipFile(
                kmz_path, "w", compression=zipfile.ZIP_DEFLATED
            ) as kmz:
                kmz.writestr("doc.kml", kml_bytes)

        except Exception as exc:
            st.error(f"Terjadi kesalahan saat membuat KML/KMZ: {exc}")
            st.stop()

        # =================================================
        # HASIL GENERATE DAN DOWNLOAD
        # =================================================

        left, right = st.columns([1.05, 1])

        with left:
            st.subheader("2. Hasil Generate")
            st.success("Generate selesai!")

            metric1, metric2, metric3 = st.columns(3)

            with metric1:
                st.markdown(
                    f"""
                    <div class="metric-card">
                        <p>Total {point_type_label}</p>
                        <h1>{stats['total']:,}</h1>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with metric2:
                st.markdown(
                    f"""
                    <div class="metric-card">
                        <p>Skipped</p>
                        <h1>{stats['skipped']:,}</h1>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with metric3:
                st.markdown(
                    """
                    <div class="metric-card">
                        <p>Status</p>
                        <h1 style="font-size:30px;">Success</h1>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.success(
                f"File berhasil dibuat! Total titik: {stats['total']:,}, "
                f"dilewati: {stats['skipped']:,}."
            )

            if halaman == "Converter ODP":
                st.caption(
                    f"Rincian status: {stats['idle']:,} IDLE dan "
                    f"{stats['full']:,} FULL."
                )

            download_col1, download_col2 = st.columns(2)

            with download_col1:
                st.markdown("### 📄 Download KML")
                with open(kml_path, "rb") as file:
                    st.download_button(
                        "Download File KML",
                        data=file.read(),
                        file_name=kml_path,
                        mime="application/vnd.google-earth.kml+xml",
                        use_container_width=True,
                        key=f"{halaman}_download_kml",
                    )

            with download_col2:
                st.markdown("### 📦 Download KMZ")
                with open(kmz_path, "rb") as file:
                    st.download_button(
                        "Download File KMZ",
                        data=file.read(),
                        file_name=kmz_path,
                        mime="application/vnd.google-earth.kmz",
                        use_container_width=True,
                        key=f"{halaman}_download_kmz",
                    )

        # =================================================
        # PUBLISH KE GITHUB
        # =================================================

        with right:
            st.subheader("3. Informasi Publish")

            if publish:
                try:
                    token = st.secrets["GITHUB_TOKEN"]
                    repo = st.secrets["GITHUB_REPO"]
                    branch = st.secrets["GITHUB_BRANCH"]

                    with open(kmz_path, "rb") as file:
                        content = base64.b64encode(file.read()).decode("utf-8")

                    github_path = f"{output_prefix}.kmz"
                    url = (
                        f"https://api.github.com/repos/{repo}/contents/"
                        f"{github_path}"
                    )

                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github+json",
                        "X-GitHub-Api-Version": "2022-11-28",
                    }

                    current_file = requests.get(
                        url,
                        headers=headers,
                        params={"ref": branch},
                        timeout=30,
                    )

                    sha = None
                    if current_file.status_code == 200:
                        sha = current_file.json().get("sha")
                    elif current_file.status_code != 404:
                        st.error(
                            "Gagal memeriksa file di GitHub: "
                            f"{current_file.status_code} - {current_file.text}"
                        )
                        st.stop()

                    payload = {
                        "message": f"Update {github_path} - {TODAY}",
                        "content": content,
                        "branch": branch,
                    }

                    if sha:
                        payload["sha"] = sha

                    response = requests.put(
                        url,
                        headers=headers,
                        json=payload,
                        timeout=60,
                    )

                    if response.status_code in (200, 201):
                        st.success("✔ Publish berhasil!")

                        st.markdown(
                            f"""
                            <table style="
                                width:100%;
                                border-collapse:collapse;
                                font-size:14px;
                                line-height:1.4;
                            ">
                                <tr style="background:#F8FAFC;">
                                    <th align="left" style="padding:12px;border:1px solid #E5E7EB;">Informasi</th>
                                    <th align="left" style="padding:12px;border:1px solid #E5E7EB;">Nilai</th>
                                </tr>
                                <tr>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">📅 Update</td>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">{TODAY}</td>
                                </tr>
                                <tr>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">📍 Total Titik</td>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">{stats['total']:,}</td>
                                </tr>
                                <tr>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">📁 File</td>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">{github_path}</td>
                                </tr>
                                <tr>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">☁️ Status</td>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">GitHub berhasil diperbarui</td>
                                </tr>
                                <tr>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">🌿 Branch</td>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">{html.escape(str(branch))}</td>
                                </tr>
                                <tr>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">📂 Repository</td>
                                    <td style="padding:12px;border:1px solid #E5E7EB;">{html.escape(str(repo))}</td>
                                </tr>
                            </table>
                            """,
                            unsafe_allow_html=True,
                        )
                    else:
                        st.error(
                            f"Publish gagal: {response.status_code} - "
                            f"{response.text}"
                        )

                except KeyError as exc:
                    st.error(
                        f"Secret GitHub {exc} belum tersedia. "
                        "Periksa pengaturan Secrets di Streamlit."
                    )
                except requests.RequestException as exc:
                    st.error(f"Koneksi ke GitHub bermasalah: {exc}")
                except Exception as exc:
                    st.error(f"Terjadi kesalahan saat publish: {exc}")
            else:
                st.info(
                    "File sudah berhasil dibuat. Klik tombol **Publish ke GitHub** "
                    "jika ingin memperbarui file di repository."
                )
