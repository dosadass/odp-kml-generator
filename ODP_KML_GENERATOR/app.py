import base64
import html
import hmac
import io
import json
import re
import zipfile
from datetime import datetime
from urllib.parse import urlsplit

import pandas as pd
import requests
import simplekml
import streamlit as st
import streamlit.components.v1 as components
from simplekml import Snippet


# =========================================================
# KONFIGURASI APLIKASI
# =========================================================

st.set_page_config(
    page_title="ODP & CST Management Tools",
    page_icon="📍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sembunyikan kontrol developer dari toolbar bawaan Streamlit.
# Akses tulis repository sendiri tetap diatur oleh permission GitHub.
st.set_option("client.toolbarMode", "minimal")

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

DM_BRAND_MARK = """
<div class="brand-mark" role="img" aria-label="Logo DM">
    <div style="position:relative;width:44px;height:44px;display:flex;align-items:center;justify-content:center;">
        <span style="position:relative;z-index:2;color:white;font-family:Arial,sans-serif;font-size:19px;font-weight:900;letter-spacing:-2px;">DM</span>
        <div style="position:absolute;width:44px;height:20px;border:3px solid #3b82f6;border-radius:50%;transform:rotate(-35deg);"></div>
        <div style="position:absolute;top:5px;right:3px;width:5px;height:5px;border-radius:50%;background:#60a5fa;"></div>
        <div style="position:absolute;bottom:7px;left:3px;width:4px;height:4px;border-radius:50%;background:#93c5fd;"></div>
    </div>
</div>
"""

if "sidebar_ringkas" not in st.session_state:
    st.session_state["sidebar_ringkas"] = False

sidebar_ringkas = st.session_state["sidebar_ringkas"]

st.markdown(
    """
    <style>
    :root {
        --primary: #1d4ed8;
        --navy: #14213d;
        --ink: #172033;
        --muted: #64748b;
        --line: #e2e8f0;
        --surface: #ffffff;
        --canvas: #f5f7fb;
        --dm-header-height: 76px;
        --dm-sidebar-width: 280px;
        --dm-rail-width: 76px;
    }

    /* Pakai skema terang, termasuk native browser controls. Tema widget
       dikonfigurasi melalui .streamlit/config.toml. */
    html, body, .stApp { color-scheme: light !important; }
    .stApp { background: var(--canvas); color: var(--ink); }
    .block-container {
    padding-top: 6rem;
    padding-bottom: 3rem;
    padding-left: 1,2rem !important;
    padding-right: 1,2rem !important;
    max-width: 100% !important;
    width: 100% !important;
    margin: 0 auto !important;
    box-sizing: border-box;
    }
    
    section[data-testid="stSidebar"] {
        background: #ffffff;
        border-right: 1px solid var(--line);
    }
    /* Header putih penuh, dengan satu identitas yang tetap sejajar di atas. */
    header[data-testid="stHeader"] {
        background: #ffffff !important;
        position: fixed !important;
        top: 0 !important;
        width: 100vw !important;
        height: var(--dm-header-height) !important;
        left: 0 !important;
        right: 0 !important;
        z-index: 999992 !important;
        border-bottom: 1px solid var(--line) !important;
    }
    /* Header tetap putih; toolbar/action bawaan (GitHub, edit, deploy,
       menu pengaturan/toggle tema) disembunyikan dari tampilan pengunjung.
       Ini bukan pengganti izin akses repository GitHub. */
    header[data-testid="stHeader"] > *,
    header.stAppHeader > *,
    [data-testid="stToolbar"],
    [data-testid="stToolbarActions"],
    [data-testid="stAppDeployButton"],
    [data-testid="stMainMenuButton"],
    [data-testid="stMainMenuPopover"],
    .stAppToolbar,
    #MainMenu {
        display: none !important;
        visibility: hidden !important;
        pointer-events: none !important;
    }
    /* Sembunyikan kotak tooltip saja (bukan tombol/target hover).
       Menu, popover interaktif, dropdown, dan dialog tetap bekerja. */
    [data-testid="stTooltipContent"]:not(:has([data-testid="stTooltipErrorContent"])),
    [role="tooltip"]:not([data-testid="stTooltipErrorContent"]):not(:has([data-testid="stTooltipErrorContent"])),
    [data-baseweb="tooltip"]:not([data-testid="stTooltipErrorContent"]):not(:has([data-testid="stTooltipErrorContent"])) {
        display: none !important;
        visibility: hidden !important;
        pointer-events: none !important;
        opacity: 0 !important;
    }
    .dm-topbar-brand {
        position: fixed;
        top: 0;
        left: 20px;
        height: var(--dm-header-height);
        display: flex;
        align-items: center;
        gap: 11px;
        z-index: 999993;
        pointer-events: none;
    }
    /* Informasi konteks halaman aktif di kanan; bukan tombol atau tautan. */
    .dm-topbar-context {
        position: fixed;
        top: 0;
        right: 24px;
        height: var(--dm-header-height);
        max-width: calc(100vw - 308px);
        display: flex;
        align-items: center;
        box-sizing: border-box;
        z-index: 999993;
        pointer-events: none;
    }
    .dm-context-domain {
        display: flex;
        align-items: center;
        gap: 7px;
        padding-right: 18px;
        color: #64748b;
        white-space: nowrap;
    }
    .dm-context-domain svg { width: 19px; height: 19px; flex: 0 0 19px; }
    .dm-context-domain span {
        font-size: 10px;
        font-weight: 650;
        letter-spacing: .15px;
        line-height: 1.35;
        color: #64748b;
    }
    .dm-context-copy {
        min-width: 0;
        max-width: 100%;
        padding-left: 22px;
        border-left: 1px solid var(--line);
        text-align: right;
    }
    .dm-context-group {
        font-size: 10px;
        font-weight: 650;
        line-height: 1.35;
        letter-spacing: .45px;
        color: var(--muted);
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }
    .dm-context-page {
        color: var(--navy);
        font-size: 14px;
        font-weight: 700;
        line-height: 1.4;
        margin-top: 4px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    /* Loader navigasi, dibuat hanya saat memilih halaman submenu lain.
       Topbar dan sidebar tetap dapat digunakan. Tidak mengubah layout konten. */
    .dm-navigation-loader {
        position: fixed;
        inset: var(--dm-header-height) 0 0 0;
        z-index: 999990;
        display: grid;
        place-items: center;
        box-sizing: border-box;
        padding: 20px;
        background: rgba(245, 247, 251, .94);
        opacity: 0;
        visibility: hidden;
        pointer-events: none;
        transition: opacity 130ms ease, visibility 0s linear 130ms;
    }
    .dm-navigation-loader.is-active {
        opacity: 1;
        visibility: visible;
        pointer-events: auto;
        transition: opacity 130ms ease, visibility 0s;
    }
    .dm-navigation-loader-card {
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 12px;
        min-width: min(240px, 100%);
        max-width: min(420px, 100%);
        padding: 26px 25px 24px;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        background: #ffffff;
        box-shadow: 0 12px 36px rgba(15,23,42,.075);
        text-align: center;
        font-family: inherit;
    }
    .dm-navigation-loader-spinner {
        display: block;
        box-sizing: border-box;
        width: 36px;
        height: 36px;
        border: 3px solid #dbeafe;
        border-top-color: #2563eb;
        border-right-color: #2563eb;
        border-radius: 50%;
        animation: dm-nav-spin 780ms linear infinite;
    }
    .dm-navigation-loader-heading {
        color: #14213d;
        font-size: 14px;
        font-weight: 750;
        line-height: 1.35;
    }
    .dm-navigation-loader-page {
        color: #64748b;
        font-size: 11px;
        line-height: 1.4;
        overflow-wrap: anywhere;
    }
    @keyframes dm-nav-spin { to { transform: rotate(360deg); } }
    @media (max-width: 640px) {
        /* Rail lebar adalah overlay di HP, jadi loader berada di atasnya
           supaya spinner tidak tertutup. Header tetap pada lapisan teratas. */
        .dm-navigation-loader { z-index: 999992; }
    }
    @media (prefers-reduced-motion: reduce) {
        .dm-navigation-loader, .dm-navigation-loader.is-active { transition: none; }
        .dm-navigation-loader-spinner { animation-duration: 1800ms; }
    }


    /* Loader tindakan: spinner berada di dalam tombol tanpa mengubah
       ukuran, tata letak, animasi sidebar, maupun callback Streamlit. */
    button[data-dm-action-busy], a[data-dm-action-busy] {
        position: relative !important;
        color: transparent !important;
    }
    :is(button, a)[data-dm-action-busy] > * {
        opacity: 0 !important;
    }
    :is(button, a)[data-dm-action-busy]::after {
        content: "";
        position: absolute;
        z-index: 2;
        inset: 0;
        margin: auto;
        width: 19px;
        height: 19px;
        box-sizing: border-box;
        border: 2px solid var(--dm-action-spinner-color, #2563eb);
        border-right-color: transparent;
        border-radius: 50%;
        pointer-events: none;
        animation: dm-nav-spin 720ms linear infinite;
    }
    /* Status cadangan saat Streamlit mengganti node tombol selama rerun. */
    .dm-action-status {
        position: fixed;
        right: 20px;
        bottom: 20px;
        z-index: 999989;
        max-width: calc(100vw - 40px);
        display: flex;
        align-items: center;
        gap: 9px;
        padding: 11px 15px;
        border: 1px solid #dbe5f2;
        border-radius: 10px;
        background: #ffffff;
        box-shadow: 0 5px 20px rgba(15,23,42,.09);
        color: #14213d;
        font-size: 13px;
        font-weight: 600;
        pointer-events: none;
    }
    .dm-action-status[hidden] { display: none !important; }
    .dm-action-status .dm-navigation-loader-spinner {
        width: 17px;
        height: 17px;
        border-width: 2px;
        flex: 0 0 17px;
    }
    @media (prefers-reduced-motion: reduce) {
        :is(button, a)[data-dm-action-busy]::after { animation-duration: 1800ms; }
    }

    /* Elemen identitas fixed tidak boleh mengambil ruang pada isi halaman. */
    div[data-testid="stElementContainer"]:has(.dm-topbar-brand),
    div.element-container:has(.dm-topbar-brand) {
        position: fixed !important;
        top: 0;
        left: 0;
        width: 0 !important;
        height: 0 !important;
        z-index: 999993;
        overflow: visible !important;
        pointer-events: none;
    }

    /* Sidebar: panel luar bergerak, isi panel memakai lebar yang stabil.
       Nilai --dm-native-width mengikuti lebar resizer Streamlit (bukan 520px tetap). */
    section[data-testid="stSidebar"] {
        --dm-panel-width: clamp(220px, var(--dm-native-width, 300px), min(520px, 48vw));
        box-sizing: border-box !important;
        position: relative !important;
        top: 0 !important;
        left: 0 !important;
        width: var(--dm-panel-width) !important;
        min-width: var(--dm-rail-width) !important;
        max-width: none !important;
        flex: 0 0 auto !important;
        margin-left: 0 !important;
        padding-top: var(--dm-header-height) !important;
        height: 100vh !important;
        height: 100dvh !important;
        transform: none !important;
        visibility: visible !important;
        overflow: hidden !important;
        transition: width 360ms cubic-bezier(.25,.85,.25,1) !important;
    }
    section[data-testid="stSidebar"][data-dm-resizing] {
        transition: none !important;
    }
    section[data-testid="stSidebar"]:is([data-dm-mode="compact"], :not([data-dm-mode]):has(.dm-sidebar-compact)) {
        width: var(--dm-rail-width) !important;
    }
    /* Hanya content wrapper, jangan ubah div resizer bawaan Streamlit. */
    section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        box-sizing: border-box !important;
        display: block !important;
        width: var(--dm-panel-width) !important;
        min-width: var(--dm-panel-width) !important;
        max-width: none !important;
        height: 100% !important;
        padding: 0 !important;
        overflow-x: hidden !important;
        scrollbar-gutter: auto !important;
        visibility: visible !important;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        box-sizing: border-box !important;
        position: relative !important;
        width: 100% !important;
        min-width: 0 !important;
        max-width: none !important;
        margin: 0 !important;
        padding: 14px 14px !important;
        visibility: visible !important;
        align-items: stretch !important;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] > div {
        width: 100% !important;
        min-width: 0 !important;
    }
    section[data-testid="stSidebar"] .stButton [data-testid="stTooltipIcon"],
    section[data-testid="stSidebar"] .stButton [data-testid="stTooltipHoverTarget"] {
        width: 100% !important;
        justify-content: center !important;
    }
    /* Cegah tombol collapse bawaan yang dapat menghilangkan sidebar seluruhnya. */
    [data-testid="stSidebarHeader"],
    [data-testid="stSidebarCollapseButton"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] {
        display: none !important;
    }
    [data-testid="stSidebarResizer"],
    [data-testid="stSidebarResizeHandle"] {
        display: block !important;
        visibility: visible !important;
        opacity: .45 !important;
        width: 8px !important;
        cursor: col-resize !important;
        z-index: 20 !important;
        transition: opacity 160ms ease !important;
    }
    [data-testid="stSidebarResizer"]:hover,
    [data-testid="stSidebarResizeHandle"]:hover {
        opacity: 1 !important;
        background: rgba(37,99,235,.14) !important;
    }

    /* Area utama mengikuti perubahan lebar sidebar secara native.
       Jangan animasikan margin/width konten utama: itu menyebabkan reflow
       berulang dan efek visual seperti lag saat panel bergerak. */
    [data-testid="stMain"] {
        min-width: 0;
        transition: none !important;
    }

    /* Label tidak boleh membungkus ketika panel sedang melewati lebar kecil.
       Ini mencegah tinggi tombol berubah-ubah selama transisi sidebar. */
    section[data-testid="stSidebar"] .stButton button,
    section[data-testid="stSidebar"] .stButton button p,
    section[data-testid="stSidebar"] .stButton button [data-testid="stMarkdownContainer"],
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
    }

    /* Marker state tidak memakan ruang; sidebar tidak lagi memuat logo DM. */
    section[data-testid="stSidebar"] [data-testid="stElementContainer"]:has(.dm-sidebar-state),
    section[data-testid="stSidebar"] .element-container:has(.dm-sidebar-state) {
        display: none !important;
    }
    .brand-mark {
        width: 44px;
        height: 44px;
        min-width: 44px;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: 14px;
        background: linear-gradient(145deg, #14213d 0%, #1d4ed8 100%);
        box-shadow: 0 5px 13px rgba(29,78,216,.22), inset 0 1px 0 rgba(255,255,255,.2);
    }
    .brand-mark svg { width: 38px; height: 38px; }
    .brand-copy {
        min-width: 0;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-self: center;
        gap: 4px;
    }
    .brand-kicker {
        color: #64748b;
        font-size: 9px;
        line-height: 1.3;
        font-weight: 750;
        letter-spacing: 1.35px;
        margin: 0;
    }
    .brand-name {
        color: #14213d;
        font-size: 16px;
        line-height: 1.2;
        font-weight: 850;
        letter-spacing: -.35px;
        white-space: nowrap;
    }
    .brand-name span { color: #1d4ed8; }
    @media (max-width: 640px) {
        .dm-topbar-brand { left: 10px; gap: 9px; }
        .dm-topbar-brand .brand-mark {
            width: 38px;
            min-width: 38px;
            height: 38px;
            border-radius: 11px;
        }
        .dm-topbar-brand .brand-mark > div { transform: scale(.86); }
        .dm-topbar-brand .brand-kicker { font-size: 8px; }
        .dm-topbar-brand .brand-name { font-size: 12px; }
        .dm-topbar-context {
            right: 10px;
            max-width: max(0px, calc(100vw - 216px));
            flex-direction: column;
            justify-content: center;
            align-items: flex-end;
            gap: 3px;
        }
        .dm-context-domain {
            gap: 4px;
            padding-right: 0;
            white-space: normal;
            text-align: right;
            justify-content: flex-end;
        }
        .dm-context-domain span { font-size: 8px; letter-spacing: 0; line-height: 1.2; }
        .dm-context-domain svg { width: 12px; height: 12px; flex-basis: 12px; }
        .dm-context-copy { padding-left: 0; border-left: 0; }
        .dm-context-group { font-size: 8px; letter-spacing: 0; }
        .dm-context-page { font-size: 10px; margin-top: 1px; }
        .block-container { padding-left: .85rem; padding-right: .85rem; }
    }
    /* Di layar sangat sempit, identitas DM tetap menjadi prioritas. */
    @media (max-width: 350px) {
        .dm-topbar-context { display: none !important; }
    }
    div[data-testid="stVerticalBlock"] > div { gap: .85rem; }

    .hero {
        background: linear-gradient(120deg, #14213d 0%, #1e40af 65%, #2563eb 100%);
        border: 1px solid rgba(255,255,255,.12);
        border-radius: 16px;
        padding: 32px 34px;
        color: #ffffff;
        margin-bottom: 18px;
        box-shadow: 0 10px 28px rgba(15, 23, 42, .12);
    }
    .hero h1 {
        font-size: 30px;
        line-height: 1.2;
        letter-spacing: -.45px;
        font-weight: 700;
        margin: 0 0 9px;
    }
    .hero p { font-size: 14px; line-height: 1.65; margin: 0; color: #dbeafe; }

    .section-card {
        background: var(--surface);
        padding: 16px 20px;
        border-radius: 12px;
        border: 1px solid var(--line);
        box-shadow: 0 2px 8px rgba(15, 23, 42, .035);
        margin: 12px 0;
    }
    .section-card h3 { color: var(--ink); font-size: 18px; font-weight: 650; }
    .section-card p { color: var(--muted); font-size: 13px; line-height: 1.6; }
    .section-card h3, .section-card h4, .section-card p {
        overflow-wrap: anywhere;
    }
    /* Heading turunan memakai bahasa visual yang sama, dengan hierarki
       lebih ringkas untuk pratinjau dan kelompok tombol unduh. */
    .section-card.section-card--compact {
        padding: 11px 14px;
        margin: 6px 0;
        border-radius: 10px;
    }
    .section-card.section-card--compact h4 {
        color: var(--ink);
        font-size: 15px;
        font-weight: 650;
        line-height: 1.4;
        padding: 0;
    }

    /* Arsip: daftar tautan ringkas, bukan pratinjau isi Google Sheets. */
    .st-key-activity-archive-list [class*="st-key-activity-period-"] {
        background: #ffffff;
        border-color: var(--line) !important;
        border-radius: 12px !important;
    }
    .st-key-activity-archive-list [data-testid="stLinkButton"] a {
        min-height: 42px;
        border: 1px solid #dbe5f2;
        border-radius: 9px;
        color: #1d4ed8;
        background: #ffffff;
        font-size: 13px;
        font-weight: 650;
        text-decoration: none;
    }
    .st-key-activity-archive-list [data-testid="stLinkButton"] a:hover {
        background: #eff6ff;
        border-color: #bfdbfe;
    }
    .activity-period {
        color: var(--ink);
        font-size: 14px;
        font-weight: 650;
        overflow-wrap: anywhere;
    }
    .activity-period-sub {
        color: var(--muted);
        font-size: 12px;
        margin-top: 3px;
    }

    .metric-card {
        background: #ffffff;
        padding: 18px 14px;
        border-radius: 12px;
        border: 1px solid var(--line);
        text-align: center;
        box-shadow: 0 2px 8px rgba(15, 23, 42, .035);
    }
    .metric-card h1 { font-size: 34px; font-weight: 700; margin: 4px 0 0; color: var(--primary); }
    .metric-card p { margin: 0; color: var(--muted); font-size: 13px; }

        /* HASIL KONVERSI - CENTER ALIGN */
    .metric-card {
        text-align: center !important;
    }
    
    [data-testid="stAlert"] {
        text-align: center !important;
    }
    
    [data-testid="stCaptionContainer"] {
        text-align: center !important;
    }
    
    .section-card--compact {
        text-align: center !important;
    }
    
    .section-card--compact h4 {
        text-align: center !important;
    }
    
    .stDownloadButton > button {
        display: flex;
        justify-content: center;
        align-items: center;
        text-align: center;
        width: 100%;
    }

    h2, h3 { color: var(--ink); letter-spacing: -.2px; }
    [data-testid="stCaptionContainer"] { color: var(--muted); }
    [data-testid="stFileUploader"] section {
        border: 1px dashed #cbd5e1;
        border-radius: 11px;
        background: #ffffff;
    }
    [data-testid="stTextArea"] textarea,
    [data-testid="stTextInput"] input,
    [data-testid="stSelectbox"] div[data-baseweb="select"] > div {
        border-radius: 9px;
    }
    .stButton > button, .stDownloadButton > button {
        min-height: 44px;
        border-radius: 9px;
        font-size: 14px;
        font-weight: 600;
        transition: background .15s ease, box-shadow .15s ease, transform .15s ease;
    }
    .stButton > button[kind="primary"] {
        background: #1d4ed8;
        border: 1px solid #1d4ed8;
        color: #ffffff;
        box-shadow: 0 3px 9px rgba(29, 78, 216, .15);
    }
    .stButton > button[kind="primary"]:hover {
        background: #1e40af;
        border-color: #1e40af;
        box-shadow: 0 5px 14px rgba(29, 78, 216, .2);
        transform: translateY(-1px);
    }
    .stDownloadButton > button {
        border: 1px solid #cbd5e1;
        background: #ffffff;
        color: #1e3a8a;
    }
    .stDownloadButton > button:hover { border-color: #1d4ed8; color: #1d4ed8; }
    [data-testid="stAlert"] { border-radius: 10px; }
    [data-testid="stExpander"] {
        border: 1px solid var(--line);
        border-radius: 10px;
        background: #ffffff;
    }
    hr { border-color: var(--line); margin: 22px 0; }
    code { border-radius: 5px; }
    
    /* =====================================================
       GLOBAL TYPOGRAPHY - PROFESSIONAL DASHBOARD
       ===================================================== */
    
    .stApp,
    .stApp input,
    .stApp textarea,
    .stApp button,
    .stApp select,
    .stApp label,
    .stApp [data-testid="stMarkdownContainer"],
    .stApp [data-testid="stCaptionContainer"] {
        font-family: Inter, "Segoe UI", Arial, sans-serif;
    }
    
    /* Teks utama */
    .stApp {
        font-size: 14px;
        line-height: 1.55;
    }
    
    /* Heading halaman */
    h1 {
        font-size: 30px;
        font-weight: 700;
        line-height: 1.25;
        letter-spacing: -0.5px;
    }
    
    h2 {
        font-size: 22px;
        font-weight: 650;
        line-height: 1.35;
    }
    
    h3 {
        font-size: 18px;
        font-weight: 650;
        line-height: 1.4;
    }
    
    /* Hero */
    .hero h1 {
        font-size: 30px;
        font-weight: 700;
    }
    
    .hero p {
        font-size: 14px;
        line-height: 1.65;
    }
    
    /* Section */
    .section-card h3 {
        font-size: 18px;
        font-weight: 650;
    }
    
    .section-card p {
        font-size: 13px;
    }
    
    /* Statistik */
    .metric-card h1 {
        font-size: 32px;
        font-weight: 700;
    }
    
    .metric-card p {
        font-size: 12px;
        font-weight: 500;
    }
    
    /* Sidebar */
    section[data-testid="stSidebar"] {
        font-size: 13px;
    }
    
    section[data-testid="stSidebar"] label {
        font-size: 13px;
        font-weight: 500;
    }
    
    /* Input dan pilihan */
    .stTextInput label,
    .stTextArea label,
    .stSelectbox label,
    .stFileUploader label,
    .stSlider label {
        font-size: 13px;
        font-weight: 600;
    }
    
    .stTextInput input,
    .stTextArea textarea,
    .stSelectbox,
    .stRadio {
        font-size: 14px;
    }
    
    /* Tombol */
    .stButton button,
    .stDownloadButton button {
        font-size: 13px;
        font-weight: 600;
    }
    
    /* Keterangan */
    [data-testid="stCaptionContainer"] {
        font-size: 12px;
        line-height: 1.5;
    }
    
    /* Tabel */
    [data-testid="stDataFrame"],
    [data-testid="stTable"] {
        font-size: 13px;
    }

    /* Sidebar: menu utama dan submenu bertingkat */
    section[data-testid="stSidebar"] {
        background: #ffffff;
        border-right: 1px solid #e2e8f0;
    }
    section[data-testid="stSidebar"] [data-testid="stExpander"] {
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        margin: 8px 0;
        background: #ffffff;
    }
    section[data-testid="stSidebar"] [data-testid="stExpander"] summary {
        font-weight: 700;
        color: #14213d;
        padding: 10px 12px;
    }
    section[data-testid="stSidebar"] .stButton button {
        width: 100% !important;
        min-width: 0 !important;
        min-height: 38px;
        text-align: left;
        justify-content: flex-start;
        border-radius: 8px;
        border: 1px solid transparent;
        background: transparent;
        color: #334155;
        padding: 7px 12px;
        font-weight: 500;
    }
    section[data-testid="stSidebar"] .stButton button:hover {
        background: #eff6ff;
        border-color: #bfdbfe;
        color: #1d4ed8;
    }
    section[data-testid="stSidebar"] .stButton button[kind="primary"] {
        background: #eaf1ff;
        color: #1d4ed8;
        border: 1px solid #bfdbfe;
        font-weight: 700;
        box-shadow: none;
    }

    /* Dua layer independen: posisi semua tombol tetap saat width bertransisi.
       Rail tidak mengambil ruang layout; panel penuh tidak pernah menyusut. */
    section[data-testid="stSidebar"] .st-key-dm-expanded-panel {
        width: 100% !important;
        min-width: 0 !important;
        gap: 14px !important;
        opacity: 1;
        visibility: visible;
        transition: opacity 160ms ease 70ms, visibility 0ms !important;
    }

    section[data-testid="stSidebar"] .st-key-dm-menu-caption {
    margin-top: -18px !important;
    margin-bottom: -5px !important;
    }
    section[data-testid="stSidebar"] :is([data-testid="stLayoutWrapper"]:has(> .st-key-dm-rail), .st-key-dm-rail:not([data-testid="stLayoutWrapper"] > .st-key-dm-rail)) {
        position: absolute !important;
        top: 14px !important;
        left: 0 !important;
        width: var(--dm-rail-width) !important;
        max-width: var(--dm-rail-width) !important;
        padding: 0 !important;
        margin: 0 !important;
        z-index: 5;
    }
    section[data-testid="stSidebar"] .st-key-dm-rail {
        width: var(--dm-rail-width) !important;
        gap: 14px !important;
        align-items: center !important;
        opacity: 0;
        visibility: hidden;
        pointer-events: none;
        transition: opacity 100ms ease, visibility 0ms linear 100ms !important;
    }
    section[data-testid="stSidebar"]:is([data-dm-mode="compact"], :not([data-dm-mode]):has(.dm-sidebar-compact)) .st-key-dm-expanded-panel {
        opacity: 0;
        visibility: hidden;
        pointer-events: none;
        transition: opacity 100ms ease, visibility 0ms linear 100ms !important;
    }
    section[data-testid="stSidebar"]:is([data-dm-mode="compact"], :not([data-dm-mode]):has(.dm-sidebar-compact)) .st-key-dm-rail {
        opacity: 1;
        visibility: visible;
        pointer-events: auto;
        transition: opacity 150ms ease 110ms, visibility 0ms linear 110ms !important;
    }

    /* Kotak menu: border lengkap, termasuk di sisi kanan; tidak ada clip
       setelah panel mencapai lebar akhirnya. */
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data, .st-key-nav-main-network, .st-key-nav-main-archive) {
        width: 100% !important;
        min-width: 0 !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
        padding: 0 !important;
        margin: 0 !important;
        border: 0 !important;
        gap: 0 !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data, .st-key-nav-main-network, .st-key-nav-main-archive) .stButton button {
        width: 100% !important;
        min-height: 42px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        text-align: left !important;
        padding: 7px 12px !important;
        border: 1px solid #e2e8f0 !important;
        border-radius: 9px !important;
        background: #ffffff !important;
        color: #1e293b !important;
        font-size: 13px !important;
        font-weight: 650 !important;
        box-shadow: none !important;
        box-sizing: border-box !important;
        transition: background 140ms ease, border-color 140ms ease, color 140ms ease !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data, .st-key-nav-main-network, .st-key-nav-main-archive) .stButton button:hover {
        background: #f1f5f9 !important;
        border-color: #bfdbfe !important;
        color: #1d4ed8 !important;
        transform: none !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data, .st-key-nav-main-network, .st-key-nav-main-archive) .stButton button p {
        width: 100% !important;
        text-align: left !important;
        margin: 0 !important;
        white-space: nowrap !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-nav-menu-list {
        width: 100% !important;
        min-width: 0 !important;
        gap: 6px !important;
    }

    /* Accordion hanya berubah tinggi saat grup diklik. Collapse rail tidak
       mengubah display, grid-template-rows, atau marginnya. */
    section[data-testid="stSidebar"] :is(.st-key-nav-motion-data, .st-key-nav-motion-network, .st-key-nav-motion-archive) {
        display: grid !important;
        grid-template-rows: 0fr;
        min-height: 0 !important;
        gap: 0 !important;
        overflow: hidden !important;
        opacity: 0;
        pointer-events: none;
        visibility: hidden;
        transition: grid-template-rows 300ms cubic-bezier(.22,.75,.25,1),
                    opacity 180ms ease, visibility 0s linear 300ms !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-motion-data, .st-key-nav-motion-network, .st-key-nav-motion-archive) > * {
        min-height: 0 !important;
        overflow: hidden !important;
        gap: 0 !important;
    }
    section[data-testid="stSidebar"]:is([data-dm-group="data"], :not([data-dm-group]):has(.dm-menu-data-open)) .st-key-nav-motion-data,
    section[data-testid="stSidebar"]:is([data-dm-group="network"], :not([data-dm-group]):has(.dm-menu-network-open)) .st-key-nav-motion-network,
    section[data-testid="stSidebar"]:is([data-dm-group="archive"], :not([data-dm-group]):has(.dm-menu-archive-open)) .st-key-nav-motion-archive {
        grid-template-rows: 1fr;
        opacity: 1;
        visibility: visible;
        pointer-events: auto;
        transition: grid-template-rows 300ms cubic-bezier(.22,.75,.25,1),
                    opacity 180ms ease, visibility 0s !important;
    }
    section[data-testid="stSidebar"][data-dm-suspend-accordion] :is(.st-key-nav-motion-data, .st-key-nav-motion-network, .st-key-nav-motion-archive) {
        transition: none !important;
    }

    /* Label tahun pendek tetap mengisi lebar panel submenu. */
    section[data-testid="stSidebar"] .st-key-nav-motion-archive {
        width: 100% !important;
        grid-template-columns: minmax(0, 1fr) !important;
        min-width: 0 !important;
    }
    section[data-testid="stSidebar"] .st-key-nav-motion-archive > * {
        width: 100% !important;
        min-width: 0 !important;
    }
    section[data-testid="stSidebar"] .st-key-nav-motion-archive [data-testid="stLayoutWrapper"] {
        width: 100% !important;
        min-width: 0 !important;
    }

    /* Panel submenu lama dipertahankan. */
    section[data-testid="stSidebar"] :is(.st-key-nav-sub-data, .st-key-nav-sub-network, .st-key-nav-sub-archive) {
        background: #f8fafc;
        border: 0;
        border-left: 2px solid #dbe5f2;
        border-radius: 0 8px 8px 0;
        margin: 0 0 3px 12px;
        width: calc(100% - 12px) !important;
        max-width: calc(100% - 12px) !important;
        box-sizing: border-box !important;
        padding: 4px 5px 4px 7px;
        gap: 2px !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-sub-data, .st-key-nav-sub-network, .st-key-nav-sub-archive) .stButton button {
        min-height: 35px !important;
        width: 100% !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
        text-align: left !important;
        padding: 6px 8px !important;
        border: 0 !important;
        border-radius: 6px !important;
        background: transparent !important;
        color: #526176 !important;
        font-size: 12.5px !important;
        font-weight: 500 !important;
        box-shadow: none !important;
        transition: none !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-sub-data, .st-key-nav-sub-network, .st-key-nav-sub-archive) .stButton button:hover {
        background: #edf3ff !important;
        color: #1d4ed8 !important;
        transform: none !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-sub-data, .st-key-nav-sub-network, .st-key-nav-sub-archive) .stButton button[kind="primary"] {
        background: #e8f0ff !important;
        color: #1d4ed8 !important;
        font-weight: 700 !important;
        box-shadow: inset 2px 0 0 #1d4ed8 !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-sub-data, .st-key-nav-sub-network, .st-key-nav-sub-archive) .stButton button p {
        width: 100% !important;
        text-align: left !important;
        margin: 0 !important;
    }

    /* Tombol tutup tetap hover-only; posisinya di sisi kanan panel lebar. */
    section[data-testid="stSidebar"] .st-key-dm-sidebar-toggle .stButton {
        display: flex !important;
        justify-content: flex-end !important;
        width: 100% !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-sidebar-toggle .stButton button {
        opacity: 0;
        width: 44px !important;
        height: 44px !important;
        min-height: 44px !important;
        padding: 0 !important;
        border: 0 !important;
        justify-content: center !important;
        align-items: center !important;
        color: #1d4ed8 !important;
        transition: opacity 120ms ease, background 120ms ease !important;
        box-shadow: none !important;
        transform: none !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-sidebar-toggle .stButton button p {
        font-size: 20px !important;
        text-align: center !important;
        line-height: 1 !important;
        margin: 0 !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-sidebar-toggle .stButton button:is(:hover,:focus-visible) {
        opacity: 1;
        background: #eff6ff !important;
    }
    @media (hover: none), (pointer: coarse) {
        section[data-testid="stSidebar"] .st-key-dm-sidebar-toggle .stButton button { opacity: 1; }
    }

    /* Streamlit membungkus isi tombol dengan flex yang default-nya center. */
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data,.st-key-nav-main-network,.st-key-nav-main-archive,.st-key-nav-sub-data,.st-key-nav-sub-network,.st-key-nav-sub-archive) .stButton button > div,
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data,.st-key-nav-main-network,.st-key-nav-main-archive,.st-key-nav-sub-data,.st-key-nav-sub-network,.st-key-nav-sub-archive) .stButton button > div > span {
        width: 100% !important;
        min-width: 0 !important;
        justify-content: flex-start !important;
        margin: 0 !important;
    }
    section[data-testid="stSidebar"] :is(.st-key-nav-main-data,.st-key-nav-main-network,.st-key-nav-main-archive,.st-key-nav-sub-data,.st-key-nav-sub-network,.st-key-nav-sub-archive) .stButton button [data-testid="stMarkdownContainer"] {
        min-width: 0 !important;
        max-width: 100% !important;
    }

    /* Rail 76px, semua tombol 44px tepat di sumbu tengah yang sama.
       Jangan pakai emoji pseudo dengan padding berbeda di setiap tombol. */
    section[data-testid="stSidebar"] .st-key-dm-rail > * {
        width: 44px !important;
        max-width: 44px !important;
        min-width: 44px !important;
        margin: 0 auto !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-rail .stButton,
    section[data-testid="stSidebar"] .st-key-dm-rail .stButton button {
        width: 44px !important;
        max-width: 44px !important;
        min-width: 44px !important;
        height: 44px !important;
        min-height: 44px !important;
        padding: 0 !important;
        margin: 0 auto !important;
        box-sizing: border-box !important;
        display: flex !important;
        justify-content: center !important;
        align-items: center !important;
        border: 1px solid transparent !important;
        border-radius: 9px !important;
        box-shadow: none !important;
        transform: none !important;
        color: #1d4ed8 !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-rail .stButton button p {
        margin: 0 !important;
        padding: 0 !important;
        text-align: center !important;
        font-size: 20px !important;
        line-height: 1 !important;
    }
    section[data-testid="stSidebar"] .st-key-dm-rail .stButton button:hover {
        background: #eff6ff !important;
        border-color: #bfdbfe !important;
    }
    section[data-testid="stSidebar"]:has(.dm-active-data) .st-key-dm_rail_data button,
    section[data-testid="stSidebar"]:has(.dm-active-network) .st-key-dm_rail_network button,
    section[data-testid="stSidebar"]:has(.dm-active-archive) .st-key-dm_rail_archive button {
        background: #e8f0ff !important;
        border-color: #dbeafe !important;
        box-shadow: inset 2px 0 0 #2563eb !important;
    }

    section[data-testid="stSidebar"] :is([data-dm-resize-handle], div:has(> [data-testid="stSidebarResizeHandle"])) {
        right: 0 !important;
        width: 8px !important;
        z-index: 21 !important;
        cursor: col-resize !important;
    }
    section[data-testid="stSidebar"]:is([data-dm-mode="compact"], :not([data-dm-mode]):has(.dm-sidebar-compact)) :is([data-testid="stSidebarResizer"], [data-testid="stSidebarResizeHandle"], [data-dm-resize-handle]) {
        visibility: hidden !important;
        pointer-events: none !important;
    }
    /* Pembungkus iframe controller tidak boleh menambah ruang pada halaman. */
    [data-testid="stLayoutWrapper"]:has(> .st-key-dm-sidebar-controller),
    .st-key-dm-sidebar-controller {
        position: absolute !important;
        height: 0 !important;
        min-height: 0 !important;
        width: 0 !important;
        overflow: hidden !important;
        margin: 0 !important;
        padding: 0 !important;
        pointer-events: none !important;
    }

    @media (max-width: 640px) {
        section[data-testid="stSidebar"] {
            --dm-panel-width: min(var(--dm-native-width, 300px), 85vw);
            position: fixed !important;
            top: var(--dm-header-height) !important;
            height: calc(100vh - var(--dm-header-height)) !important;
            height: calc(100dvh - var(--dm-header-height)) !important;
            padding-top: 0 !important;
            z-index: 999991 !important;
        }
        .stApp [data-testid="stMain"] {
            margin-left: var(--dm-rail-width) !important;
            width: calc(100% - var(--dm-rail-width)) !important;
        }
    }
    @media (prefers-reduced-motion: reduce) {
        section[data-testid="stSidebar"],
        section[data-testid="stSidebar"] :is(.st-key-dm-rail,.st-key-dm-expanded-panel,.st-key-nav-motion-data,.st-key-nav-motion-network,.st-key-nav-motion-archive) {
            transition: none !important;
        }
    }

    </style>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# ACTIVITY LOG ARCHIVE - DAFTAR TAUTAN PERSISTEN
# =========================================================

ACTIVITY_ARCHIVE_GROUP = "Activity Log Archive"
ACTIVITY_ARCHIVE_PATH = "data/activity_log_archive.json"
ACTIVITY_PERIODS = ("Januari – Maret", "April – Juni", "Juli – September", "Oktober – Desember")


def empty_activity_periods():
    return [{"label": label, "url": ""} for label in ACTIVITY_PERIODS]


def default_activity_archive():
    # Contoh tahun awal; tahun berikutnya ditambahkan melalui pengaturan admin.
    return {str(year): empty_activity_periods() for year in range(2023, 2027)}


def valid_activity_sheet_url(value):
    if not value:
        return True  # Periode tanpa tautan boleh disimpan.
    if len(value) > 2000 or any(ch.isspace() or ord(ch) < 32 for ch in value):
        return False
    try:
        parsed = urlsplit(value)
        return (
            parsed.scheme == "https"
            and parsed.netloc.lower() == "docs.google.com"
            and bool(re.match(r"^/spreadsheets/(?:u/\d+/)?d/[A-Za-z0-9_-]+(?:/|$)", parsed.path))
        )
    except ValueError:
        return False


def normalize_activity_archive(data):
    """Tolak format invalid agar konfigurasi lama tidak tertimpa tanpa sengaja."""
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Format arsip tidak dikenali.")
    years = data.get("years")
    if not isinstance(years, dict) or not years or len(years) > 78:
        raise ValueError("Tahun arsip tidak valid.")
    clean = {}
    for year, periods in years.items():
        if not isinstance(year, str) or not re.fullmatch(r"\d{4}", year) or not (2023 <= int(year) <= 2100):
            raise ValueError("Tahun arsip tidak valid.")
        if not isinstance(periods, list) or len(periods) > 4:
            raise ValueError("Maksimal empat periode per tahun.")
        target = empty_activity_periods()
        for index, period in enumerate(periods):
            if not isinstance(period, dict) or not isinstance(period.get("label"), str) or not isinstance(period.get("url"), str):
                raise ValueError("Format periode tidak valid.")
            label = period["label"].strip()
            url = period["url"].strip()
            if not label or len(label) > 100 or not valid_activity_sheet_url(url):
                raise ValueError("Nama periode atau tautan Google Sheets tidak valid.")
            target[index] = {"label": label, "url": url}
        clean[year] = target
    return clean


def activity_archive_config():
    try:
        values = tuple(str(st.secrets[key]).strip() for key in ("GITHUB_TOKEN", "GITHUB_REPO", "GITHUB_BRANCH"))
        return values if all(values) else None
    except Exception:
        return None


def activity_archive_headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


@st.cache_data(ttl=120, show_spinner=False)
def load_activity_archive(token, repo, branch):
    endpoint = f"https://api.github.com/repos/{repo}/contents/{ACTIVITY_ARCHIVE_PATH}"
    try:
        response = requests.get(endpoint, headers=activity_archive_headers(token), params={"ref": branch}, timeout=(3, 5))
        if response.status_code == 404:
            # Arsip belum dibuat; baru ditulis ketika admin menyimpan.
            return default_activity_archive(), None, ""
        response.raise_for_status()
        payload = response.json()
        sha = payload.get("sha")
        if not sha or not isinstance(sha, str):
            raise ValueError("Versi arsip tidak tersedia.")
        data = json.loads(base64.b64decode(payload["content"]).decode("utf-8"))
        return normalize_activity_archive(data), sha, ""
    except (requests.RequestException, ValueError, KeyError, TypeError):
        # Tidak mengirim token, isi respons GitHub, atau detail teknis ke browser.
        return None, None, "Arsip belum dapat dimuat. Periksa koneksi dan konfigurasi GitHub, lalu coba muat ulang."


def save_activity_archive(years, expected_sha, token, repo, branch):
    """GitHub Contents API memakai SHA untuk menolak penimpaan versi berbeda."""
    document = {"version": 1, "years": normalize_activity_archive({"version": 1, "years": years})}
    encoded = base64.b64encode(json.dumps(document, ensure_ascii=False, indent=2).encode("utf-8")).decode("ascii")
    endpoint = f"https://api.github.com/repos/{repo}/contents/{ACTIVITY_ARCHIVE_PATH}"
    payload = {
        "message": "Update Activity Log Archive",
        "content": encoded,
        "branch": branch,
    }
    if expected_sha:
        payload["sha"] = expected_sha
    response = requests.put(endpoint, headers=activity_archive_headers(token), json=payload, timeout=(3, 20))
    response.raise_for_status()
    load_activity_archive.clear()


activity_config = activity_archive_config()
if activity_config:
    activity_data, activity_sha, activity_error = load_activity_archive(*activity_config)
else:
    activity_data, activity_sha = None, None
    activity_error = "Konfigurasi GITHUB_TOKEN, GITHUB_REPO, dan GITHUB_BRANCH belum tersedia di Streamlit Secrets."

if activity_data is not None:
    st.session_state["activity_archive_last_good"] = activity_data
else:
    # Pertahankan daftar tahun dari pemuatan yang berhasil saat koneksi bermasalah.
    activity_data = st.session_state.get("activity_archive_last_good", default_activity_archive())

activity_years = sorted(activity_data, key=int)
if st.session_state.get("halaman_navigasi") in (" Peninjauan Migrasi ONU", "Peninjauan Migrasi ONU"):
    # Pertahankan nama yang dipilih pengguna; ID internal tetap milik halaman pencarian.
    st.session_state["halaman_navigasi"] = "Migrasi ONU"
current_nav = st.session_state.get("halaman_navigasi", "Migrasi ONU")
if re.fullmatch(r"\d{4}", str(current_nav)) and current_nav not in activity_years:
    st.session_state["halaman_navigasi"] = activity_years[-1]

# Header kiri: identitas DM. Header kanan: grup/menu halaman aktif.
# Nilai berasal dari session state navigasi yang sudah ada; tidak ada link,
# tombol edit, menu pengaturan, atau data teknis repository.
halaman_header = st.session_state.get("halaman_navigasi", "Migrasi ONU")
kelompok_header = (
    ACTIVITY_ARCHIVE_GROUP if halaman_header in activity_years
    else "Migrasi ONU" if halaman_header in ("Migrasi ONU", "Data Migrasi Onu")
    else "Network Operations"
)
halaman_header_label = "Peninjauan Migrasi ONU" if halaman_header == "Migrasi ONU" else halaman_header
st.markdown(
    '<div class="dm-topbar-brand">'
    + DM_BRAND_MARK.strip()
    + '<div class="brand-copy">'
      '<div class="brand-name">DISTRICT <span>MANAGEMENT</span></div>'
      '</div></div>'
    + '<div class="dm-topbar-context" role="group" aria-label="Halaman aktif">'
      '<div class="dm-context-domain" aria-label="Network &amp; Data Management Tools">'
      '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true">'
      '<path d="M3 12h5m8 0h5M8 12c2.2-5.2 5.8-5.2 8 0-2.2 5.2-5.8 5.2-8 0Z" stroke="#2563eb" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'
      '<path d="M12 3v3m0 12v3" stroke="#60a5fa" stroke-width="1.5" stroke-linecap="round"/>'
      '</svg><span>Network &amp; Data Management Tools</span></div>'
      '<div class="dm-context-copy">'
    + f'<div class="dm-context-group">{html.escape(kelompok_header)}</div>'
    + f'<div class="dm-context-page">{html.escape(str(halaman_header_label))}</div>'
      '</div></div>',
    unsafe_allow_html=True,
)


# =========================================================
# DATA MIGRASI ONU - PENYIMPANAN PERSISTEN DI GITHUB
# =========================================================

MIGRASI_GITHUB_PATH = "data/data_migrasi_onu.xlsx"
MIGRASI_REQUIRED_COLUMNS = [
    "OLT EXISTING", "ONU EXISTING", "OLT NEW", "ONU NEW"
]


def normalize_migration_dataframe(dataframe):
    """Validasi dan rapikan struktur Excel migrasi ONU."""
    df_migrasi = dataframe.copy()
    df_migrasi.columns = [str(col).replace("\\ufeff", "").strip().upper() for col in df_migrasi.columns]

    missing = [col for col in MIGRASI_REQUIRED_COLUMNS if col not in df_migrasi.columns]
    if missing:
        raise ValueError(
            "Kolom wajib tidak ditemukan: " + ", ".join(missing)
            + ". File harus memiliki OLT EXISTING, ONU EXISTING, OLT NEW, dan ONU NEW."
        )

    df_migrasi = df_migrasi[MIGRASI_REQUIRED_COLUMNS].copy()
    for col in MIGRASI_REQUIRED_COLUMNS:
        df_migrasi[col] = df_migrasi[col].fillna("").astype(str).str.strip()

    df_migrasi = df_migrasi[
        (df_migrasi["OLT EXISTING"] != "")
        & (df_migrasi["ONU EXISTING"] != "")
        & (df_migrasi["OLT NEW"] != "")
        & (df_migrasi["ONU NEW"] != "")
    ].copy()

    # Format ONU: shelf/slot/port:urutan. Shelf tidak menjadi input pencarian.
    pattern = re.compile(r"^\d+/\d+/\d+:\d+$")
    invalid_existing = df_migrasi.loc[
        ~df_migrasi["ONU EXISTING"].map(lambda value: bool(pattern.match(value))),
        "ONU EXISTING"
    ]
    invalid_new = df_migrasi.loc[
        ~df_migrasi["ONU NEW"].map(lambda value: bool(pattern.match(value))),
        "ONU NEW"
    ]
    if not invalid_existing.empty or not invalid_new.empty:
        raise ValueError(
            "Ditemukan format ONU yang tidak sesuai pola shelf/slot/port:urutan. "
            f"ONU Existing tidak valid: {len(invalid_existing):,}; "
            f"ONU New tidak valid: {len(invalid_new):,}."
        )

    return df_migrasi.reset_index(drop=True)


def github_migration_config():
    token = str(st.secrets["GITHUB_TOKEN"]).strip()
    repo = str(st.secrets["GITHUB_REPO"]).strip()
    branch = str(st.secrets["GITHUB_BRANCH"]).strip()
    if not token or not repo or not branch:
        raise ValueError("GITHUB_TOKEN, GITHUB_REPO, dan GITHUB_BRANCH tidak boleh kosong.")
    return token, repo, branch


def github_migration_headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


@st.cache_data(ttl=300, show_spinner=False)
def load_migration_data_from_github(token, repo, branch):
    """Ambil Excel migrasi tersimpan di repository; cache maksimal 5 menit."""
    url = f"https://api.github.com/repos/{repo}/contents/{MIGRASI_GITHUB_PATH}"
    response = requests.get(
        url,
        headers=github_migration_headers(token),
        params={"ref": branch},
        timeout=30,
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()

    content = base64.b64decode(response.json()["content"])
    dataframe = pd.read_excel(io.BytesIO(content))
    return normalize_migration_dataframe(dataframe)


def save_migration_data_to_github(file_bytes, token, repo, branch):
    """Simpan versi Excel terbaru ke GitHub agar tidak hilang saat aplikasi restart."""
    url = f"https://api.github.com/repos/{repo}/contents/{MIGRASI_GITHUB_PATH}"
    headers = github_migration_headers(token)

    current = requests.get(
        url, headers=headers, params={"ref": branch}, timeout=30
    )
    sha = None
    if current.status_code == 200:
        sha = current.json().get("sha")
    elif current.status_code != 404:
        current.raise_for_status()

    payload = {
        "message": f"Update data migrasi ONU - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "content": base64.b64encode(file_bytes).decode("utf-8"),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    response = requests.put(url, headers=headers, json=payload, timeout=60)
    response.raise_for_status()
    return response.json()


# =========================================================
# SIDEBAR NAVIGASI
# =========================================================

if "halaman_navigasi" not in st.session_state:
    st.session_state["halaman_navigasi"] = "Migrasi ONU"

halaman_network = [
    "Filter Data ODP & Customer",
    "Konversi Data ODP",
    "Konversi Data Customer",
    "Generator Jalur Customer–ODP",
]

# Hanya satu kelompok menu yang dapat terbuka pada satu waktu.
if "menu_terbuka" not in st.session_state:
    st.session_state["menu_terbuka"] = (
        ACTIVITY_ARCHIVE_GROUP
        if st.session_state["halaman_navigasi"] in activity_years
        else "Migrasi ONU"
        if st.session_state["halaman_navigasi"] in ["Migrasi ONU", "Data Migrasi Onu"]
        else "Network Management"
    )

# Callback dijalankan sebelum rerun normal. Tidak perlu st.rerun() tambahan,
# sehingga status sidebar dan submenu terbarui bersama dalam satu kali render.
def toggle_sidebar_ringkas():
    st.session_state["sidebar_motion_submenu"] = False
    st.session_state["sidebar_ringkas"] = not st.session_state["sidebar_ringkas"]


def toggle_kelompok_menu(nama_menu):
    if st.session_state["sidebar_ringkas"]:
        st.session_state["sidebar_motion_submenu"] = False
        st.session_state["sidebar_ringkas"] = False
        st.session_state["menu_terbuka"] = nama_menu
    else:
        st.session_state["sidebar_motion_submenu"] = True
        st.session_state["menu_terbuka"] = (
            "" if st.session_state["menu_terbuka"] == nama_menu else nama_menu
        )


def pilih_halaman_sidebar(nama_halaman, nama_menu):
    st.session_state["sidebar_motion_submenu"] = False
    st.session_state["halaman_navigasi"] = nama_halaman
    st.session_state["menu_terbuka"] = nama_menu


with st.sidebar:
    # Marker CSS selalu berada pada posisi yang sama. Logo DM hanya ada di header.
    kelas_mode = "dm-sidebar-compact" if sidebar_ringkas else "dm-sidebar-expanded"
    kelas_menu = {
        "Migrasi ONU": "dm-menu-data-open",
        "Network Management": "dm-menu-network-open",
        ACTIVITY_ARCHIVE_GROUP: "dm-menu-archive-open",
    }.get(st.session_state["menu_terbuka"], "dm-menu-none")
    kelas_aktif = (
        "dm-active-archive"
        if st.session_state["halaman_navigasi"] in activity_years
        else "dm-active-network"
        if st.session_state["halaman_navigasi"] in halaman_network
        else "dm-active-data"
    )
    kelas_motion = (
        "dm-motion-submenu"
        if st.session_state.get("sidebar_motion_submenu", False) and not sidebar_ringkas
        else "dm-motion-none"
    )
    st.markdown(
        f'<span class="dm-sidebar-state {kelas_mode} {kelas_menu} {kelas_aktif} {kelas_motion}" aria-hidden="true"></span>',
        unsafe_allow_html=True,
    )

    with st.container(key="dm-expanded-panel"):
        # Tombol tutup di panel lebar.
        with st.container(key="dm-sidebar-toggle"):
            st.button(
                "<<",
                key="dm_sidebar_toggle_button",
                use_container_width=True,
                on_click=toggle_sidebar_ringkas,
            )

        with st.container(key="dm-menu-caption"):
            st.caption("MENU UTAMA")

        # Semua container navigasi tetap dirender dengan urutan dan key yang sama.
        # CSS mengatur animasi wrapper grid tanpa expander bawaan Streamlit.
        with st.container(key="dm-nav-menu-list"):
            with st.container(key="nav-main-data"):
                st.button(
                    "📂  Migrasi ONU",
                    key="toggle_data_searching",
                    use_container_width=True,
                    on_click=toggle_kelompok_menu,
                    args=("Migrasi ONU",),
                )

            with st.container(key="nav-motion-data"):
                with st.container(key="nav-sub-data"):
                    for label, nama_halaman, key in [
                        ("Data Migrasi Onu", "Data Migrasi Onu", "nav_kelola_migrasi"),
                        ("Peninjauan Migrasi ONU", "Migrasi ONU", "nav_search_migrasi"),
                    ]:
                        marker = "●" if st.session_state["halaman_navigasi"] == nama_halaman else "○"
                        st.button(
                            f"{marker}  {label}",
                            key=key,
                            use_container_width=True,
                            type="primary" if st.session_state["halaman_navigasi"] == nama_halaman else "secondary",
                            on_click=pilih_halaman_sidebar,
                            args=(nama_halaman, "Migrasi ONU"),
                        )

            with st.container(key="nav-main-network"):
                st.button(
                    "🌐  Network Management",
                    key="toggle_network_management",
                    use_container_width=True,
                    on_click=toggle_kelompok_menu,
                    args=("Network Management",),
                )

            with st.container(key="nav-motion-network"):
                with st.container(key="nav-sub-network"):
                    for index, nama_halaman in enumerate(halaman_network):
                        marker = "●" if st.session_state["halaman_navigasi"] == nama_halaman else "○"
                        st.button(
                            f"{marker}  {nama_halaman}",
                            key=f"nav_network_{index}",
                            use_container_width=True,
                            type="primary" if st.session_state["halaman_navigasi"] == nama_halaman else "secondary",
                            on_click=pilih_halaman_sidebar,
                            args=(nama_halaman, "Network Management"),
                        )

            with st.container(key="nav-main-archive"):
                st.button(
                    "🗂️  " + ACTIVITY_ARCHIVE_GROUP,
                    key="toggle_activity_archive",
                    use_container_width=True,
                    on_click=toggle_kelompok_menu,
                    args=(ACTIVITY_ARCHIVE_GROUP,),
                )

            with st.container(key="nav-motion-archive"):
                with st.container(key="nav-sub-archive"):
                    for year in activity_years:
                        selected = st.session_state["halaman_navigasi"] == year
                        st.button(
                            f"{'●' if selected else '○'}  {year}",
                            key=f"nav_archive_{year}",
                            use_container_width=True,
                            type="primary" if selected else "secondary",
                            on_click=pilih_halaman_sidebar,
                            args=(year, ACTIVITY_ARCHIVE_GROUP),
                        )

        with st.container(key="dm-sidebar-divider"):
            st.markdown(
                "<div style='height:1px;background:#e2e8f0;margin:13px 0 8px;'></div>",
                unsafe_allow_html=True,
            )

    # Rail terpisah agar tidak menata ulang panel panjang saat toggle.
    with st.container(key="dm-rail"):
        st.button("☰", key="dm_rail_open", use_container_width=True, on_click=toggle_sidebar_ringkas)
        st.button("📂", key="dm_rail_data", use_container_width=True,
                  on_click=toggle_kelompok_menu, args=("Migrasi ONU",))
        st.button("🌐", key="dm_rail_network", use_container_width=True,
                  on_click=toggle_kelompok_menu, args=("Network Management",))
        st.button("🗂️", key="dm_rail_archive", use_container_width=True,
                  on_click=toggle_kelompok_menu, args=(ACTIVITY_ARCHIVE_GROUP,))

# Collapse dan kelompok menu adalah perubahan visual lokal. Jangan tunggu rerun
# Python untuk memulai animasi. Tombol halaman tetap memakai callback Streamlit.
# Fallback callback asli tetap berfungsi apabila host memblokir JavaScript.
with st.container(key="dm-sidebar-controller"):
    components.html(
        r"""
        <script>
        (() => {
            let w, d;
            try { w = window.parent; d = w.document; } catch (_) { return; }

            // Controller tindakan dipasang sekali pada dokumen induk, terpisah
            // dari controller sidebar. Tidak memanggil callback Python sendiri.
            if (!w.__dmActionLoaderV1) {
                w.__dmActionLoaderV1 = true;
                const pending = new Map();
                const now = () => w.performance.now();
                const app = () => d.querySelector('[data-testid="stApp"]');
                const status = () => app()?.getAttribute('data-test-script-state');
                const running = value => ['running','rerunRequested','stopRequested'].includes(value);
                const selector = [
                    '[data-testid="stButton"] button', '.stButton button',
                    '[data-testid="stFormSubmitButton"] button', '.stFormSubmitButton button',
                    '[data-testid="stDownloadButton"] button', '.stDownloadButton button',
                    '[data-testid="stLinkButton"] a', '.stLinkButton a',
                    '[data-testid="stFileUploader"] button'
                ].join(',');
                let poll = 0;
                let observer = null;
                let badge = null;
                let badgeText = null;

                function setBadge(message) {
                    if (!message) {
                        if (badge) badge.hidden = true;
                        return;
                    }
                    if (!badge || !badge.isConnected) {
                        badge = d.createElement('div');
                        badge.className = 'dm-action-status';
                        badge.setAttribute('role', 'status');
                        badge.setAttribute('aria-live', 'polite');
                        const spin = d.createElement('span');
                        spin.className = 'dm-navigation-loader-spinner';
                        spin.setAttribute('aria-hidden', 'true');
                        badgeText = d.createElement('span');
                        badge.append(spin, badgeText);
                        d.body.append(badge);
                    }
                    if (badgeText.textContent !== message) badgeText.textContent = message;
                    badge.hidden = false;
                }

                function finish(action) {
                    pending.delete(action.button);
                    action.button.removeAttribute('data-dm-action-busy');
                    if (action.oldBusy === null) action.button.removeAttribute('aria-busy');
                    else action.button.setAttribute('aria-busy', action.oldBusy);
                    action.button.style.removeProperty('--dm-action-spinner-color');
                }

                function inspect(records = []) {
                    const current = status();
                    const observedRun = running(current) || records.some(record =>
                        record.attributeName === 'data-test-script-state' && running(record.oldValue));
                    const connection = app()?.getAttribute('data-test-connection-state');
                    const isDisconnected = connection &&
                        /disconnect|error|closed|failed/i.test(connection);
                    let hiddenMessage = '';
                    for (const action of pending.values()) {
                        const elapsed = now() - action.started;
                        if (observedRun && action.kind !== 'link' && action.kind !== 'picker')
                            action.sawRun = true;

                        const ended = current === 'notRunning' || current === 'compilationError';
                        const instant = action.kind === 'link' || action.kind === 'picker';
                        // Tautan eksternal/pemilih file hanya mendapat feedback klik.
                        // Browser tidak memberitahukan status muat tab atau transfer file.
                        const feedbackOnly = instant || (action.kind === 'download' && !action.sawRun);
                        const completed = feedbackOnly
                            ? elapsed >= 650 && (instant || !running(current))
                            : action.sawRun && ended && elapsed >= 240;
                        // Tidak ada timeout untuk proses server yang masih berjalan.
                        // Jika event tidak memicu rerun, lepaskan feedback supaya
                        // tombol tidak terlihat macet (misalnya host tanpa status).
                        const noRun = !action.sawRun && !running(current) && elapsed >= 3500;
                        if (completed || noRun || isDisconnected || current === 'compilationError') {
                            finish(action);
                            continue;
                        }
                        if (!feedbackOnly && (!action.button.isConnected ||
                            !action.button.getClientRects().length)) {
                            hiddenMessage = action.message;
                        }
                    }
                    setBadge(hiddenMessage);
                    if (!pending.size) {
                        if (poll) w.clearInterval(poll);
                        poll = 0;
                        observer?.disconnect();
                        observer = null;
                    }
                }

                function begin(button, kind) {
                    if (pending.has(button)) return;
                    const label = (button.innerText || button.textContent || '').trim();
                    const message = kind === 'download' ? 'Menyiapkan unduhan...' :
                        /publikasikan/i.test(label) ? 'Memublikasikan ke GitHub...' :
                        /generate/i.test(label) ? 'Membuat file...' :
                        /filter/i.test(label) ? 'Memfilter data...' :
                        /^cari$/i.test(label) ? 'Mencari data...' :
                        /simpan|perbarui/i.test(label) ? 'Menyimpan data...' :
                        'Memproses...';
                    const action = {
                        button, kind, message, started: now(),
                        sawRun: false, oldBusy: button.getAttribute('aria-busy')
                    };
                    button.style.setProperty('--dm-action-spinner-color', w.getComputedStyle(button).color);
                    button.setAttribute('aria-busy', 'true');
                    button.setAttribute('data-dm-action-busy', '');
                    pending.set(button, action);
                    if (!observer) {
                        observer = new w.MutationObserver(inspect);
                        observer.observe(d.body, {
                            subtree: true, childList: true, attributes: true,
                            attributeOldValue: true,
                            attributeFilter: ['data-test-script-state', 'data-test-connection-state']
                        });
                    }
                    if (!poll) poll = w.setInterval(() => inspect(), 45);
                }

                d.addEventListener('click', event => {
                    const button = event.target.closest?.(selector);
                    if (!button || button.closest('section[data-testid="stSidebar"]') ||
                        button.disabled || button.getAttribute('aria-disabled') === 'true' ||
                        button.closest('[inert]')) return;
                    // Sidebar/submenu memiliki animasi dan loader navigasi sendiri.
                    // Jangan mencegah klik asli, pengiriman form, unduh atau link.
                    const isDownload = button.closest('[data-testid="stDownloadButton"], .stDownloadButton');
                    const isUploader = button.closest('[data-testid="stFileUploader"]');
                    const kind = button.tagName === 'A' ? 'link' : isDownload ? 'download' :
                        isUploader && /browse|pilih file/i.test(button.innerText || '') ? 'picker' : 'server';
                    begin(button, kind);
                }, true);
            }

            if (w.__dmSidebarControllerV12) {
                w.__dmSidebarControllerV12.sync();
                return;
            }
            const state = { mode: null, group: null, frame: 0 };
            const getSidebar = () => d.querySelector('section[data-testid="stSidebar"]');
            const attr = (el, name, val) => {
                if (el && el.getAttribute(name) !== val) el.setAttribute(name, val);
            };
            const inert = (el, yes) => {
                if (el && el.inert !== yes) el.inert = yes;
            };
            let watched = null;
            const widthObserver = new w.MutationObserver(() => syncWidth());
            function syncWidth() {
                const s = getSidebar();
                if (!s) return;
                const value = s.style.width;
                if (/^\d+(\.\d+)?px$/.test(value) && s.style.getPropertyValue('--dm-native-width') !== value) {
                    s.style.setProperty('--dm-native-width', value);
                }
            }
            function sync() {
                state.frame = 0;
                const s = getSidebar();
                const marker = s && s.querySelector('.dm-sidebar-state');
                if (!marker) return;
                if (state.mode === null) {
                    state.mode = marker.classList.contains('dm-sidebar-compact') ? 'compact' : 'expanded';
                    state.group = marker.classList.contains('dm-menu-data-open') ? 'data' :
                        marker.classList.contains('dm-menu-network-open') ? 'network' :
                        marker.classList.contains('dm-menu-archive-open') ? 'archive' : 'none';
                }
                if (watched !== s) {
                    widthObserver.disconnect();
                    widthObserver.observe(s, {attributes:true, attributeFilter:['style']});
                    watched = s;
                }
                syncWidth();
                attr(s, 'data-dm-mode', state.mode);
                attr(s, 'data-dm-group', state.group);
                // Streamlit menempatkan resize hit target di wrapper luar.
                const handle = s.querySelector('[data-testid="stSidebarResizeHandle"]');
                if (handle && handle.parentElement && handle.parentElement !== s)
                    attr(handle.parentElement, 'data-dm-resize-handle', '');
                else {
                    const legacyHandle = s.querySelector('[data-testid="stSidebarResizer"]');
                    attr(legacyHandle, 'data-dm-resize-handle', '');
                }
                inert(s.querySelector('.st-key-dm-expanded-panel'), state.mode === 'compact');
                inert(s.querySelector('.st-key-dm-rail'), state.mode !== 'compact');
                for (const [selector, label] of [
                    ['.st-key-dm_rail_open button','Buka sidebar'],
                    ['.st-key-dm_rail_data button','Buka Migrasi ONU'],
                    ['.st-key-dm_rail_network button','Buka Network Management'],
                    ['.st-key-dm_rail_archive button','Buka Activity Log Archive'],
                    ['.st-key-dm-sidebar-toggle button','Tutup sidebar']
                ]) attr(s.querySelector(selector), 'aria-label', label);
                for (const [selector, group] of [
                    ['.st-key-nav-main-data button','data'],
                    ['.st-key-nav-main-network button','network'],
                    ['.st-key-nav-main-archive button','archive']
                ]) attr(s.querySelector(selector), 'aria-expanded', String(state.group === group));
            }
            const schedule = () => {
                if (!state.frame) state.frame = w.requestAnimationFrame(sync);
            };
            // Loading navigasi ditampilkan langsung pada klik submenu yang berbeda.
            // Selesai berdasarkan status script Streamlit, bukan timer tetap.
            // Observer bersifat temporer dan tidak menyentuh callback pemilihan halaman.
            let navLoad = null;
            const currentPage = () =>
                d.querySelector('.dm-context-page')?.textContent.trim() || '';
            const getApp = () => d.querySelector('[data-testid="stApp"]');
            const getMain = () =>
                d.querySelector('[data-testid="stMain"]') || d.querySelector('section.main');

            function positionLoader(loader) {
                const main = getMain();
                if (!main) return;
                const r = main.getBoundingClientRect();
                const header = d.querySelector('header[data-testid="stHeader"]');
                const bottomHeader = header ? header.getBoundingClientRect().bottom : 76;
                const mobile = w.innerWidth <= 640;
                loader.style.left = (mobile ? 0 : Math.max(0, r.left)) + 'px';
                loader.style.right = (mobile ? 0 : Math.max(0, w.innerWidth - r.right)) + 'px';
                loader.style.top = Math.max(0, bottomHeader) + 'px';
            }

            function finishNavigation(load) {
                if (navLoad !== load) return;
                navLoad = null;
                load.observer.disconnect();
                load.resizeObserver?.disconnect();
                w.clearInterval(load.poll);
                w.clearTimeout(load.timeout);
                w.removeEventListener('resize', load.reposition);
                load.overlay.classList.remove('is-active');
                load.overlay.setAttribute('aria-hidden', 'true');
                load.overlay.style.pointerEvents = 'none';
                w.setTimeout(() => load.overlay.remove(), 160);
            }

            function inspectNavigation(load) {
                if (navLoad !== load) return;
                const app = getApp();
                const scriptState = app?.getAttribute('data-test-script-state');
                const connection = app?.getAttribute('data-test-connection-state');
                const ready = currentPage() === load.target;
                const elapsed = w.performance.now() - load.started;

                if (['running','rerunRequested','stopRequested'].includes(scriptState))
                    load.sawRunning = true;

                // Minimum tampil singkat untuk menghindari kedip pada perpindahan
                // sangat cepat. Tidak ada perpanjangan loading jika proses masih lama.
                if (elapsed < 240) return;

                // Aplikasi dapat memakai st.stop() atau memunculkan error.
                // Status notRunning tetap menandakan eksekusi selesai.
                if (scriptState === 'compilationError' ||
                    (scriptState === 'notRunning' && ready) ||
                    (scriptState === 'notRunning' && load.sawRunning &&
                     connection && !['CONNECTED','connected'].includes(connection))) {
                    finishNavigation(load);
                    return;
                }

                // Fallback untuk versi lama yang tidak memiliki atribut status script.
                // Gunakan perubahan header dan konten sebagai tanda halaman dirender.
                if (!scriptState && ready && getMain()?.querySelector('.hero') && elapsed >= 500) {
                    finishNavigation(load);
                }
            }

            function startNavigation(target) {
                if (!target || (target === currentPage() && !navLoad)) return;
                if (navLoad) {
                    const old = navLoad;
                    finishNavigation(old);
                    old.overlay.remove();
                }

                const overlay = d.createElement('div');
                overlay.className = 'dm-navigation-loader';
                overlay.setAttribute('role', 'status');
                overlay.setAttribute('aria-live', 'polite');
                overlay.setAttribute('aria-atomic', 'true');
                const card = d.createElement('div');
                card.className = 'dm-navigation-loader-card';
                const spinner = d.createElement('span');
                spinner.className = 'dm-navigation-loader-spinner';
                spinner.setAttribute('aria-hidden', 'true');
                const heading = d.createElement('div');
                heading.className = 'dm-navigation-loader-heading';
                heading.textContent = 'Memuat halaman...';
                const page = d.createElement('div');
                page.className = 'dm-navigation-loader-page';
                page.textContent = target;
                card.append(spinner, heading, page);
                overlay.append(card);
                d.body.append(overlay);
                positionLoader(overlay);

                const load = {
                    target, overlay, started: w.performance.now(),
                    sawRunning: false
                };
                navLoad = load;
                load.reposition = () => positionLoader(overlay);
                w.addEventListener('resize', load.reposition);
                if (w.ResizeObserver && getMain()) {
                    load.resizeObserver = new w.ResizeObserver(load.reposition);
                    load.resizeObserver.observe(getMain());
                }
                load.observer = new w.MutationObserver(() => inspectNavigation(load));
                load.observer.observe(d.body, {
                    subtree: true, childList: true, characterData: true,
                    attributes: true,
                    attributeFilter: ['data-test-script-state','data-test-connection-state']
                });
                load.poll = w.setInterval(() => inspectNavigation(load), 50);
                // Pengaman agar halaman tidak terkunci jika koneksi terputus
                // atau hosting mengubah struktur DOM/statusnya.
                load.timeout = w.setTimeout(() => finishNavigation(load), 60000);
                w.requestAnimationFrame(() => {
                    if (navLoad === load) overlay.classList.add('is-active');
                });
            }

            // Delegasi event di document capture menjaga tombol tetap bekerja
            // walaupun node-nya dirender ulang saat user memilih halaman.
            d.addEventListener('click', e => {
                const btn = e.target.closest && e.target.closest('button');
                const s = btn && btn.closest('section[data-testid="stSidebar"]');
                if (!s) return;
                const leaf = btn.closest('.st-key-nav-sub-data, .st-key-nav-sub-network, .st-key-nav-sub-archive');
                if (leaf) {
                    const label = btn.textContent.replace(/^[●○]\s*/, '').trim();
                    if (!btn.disabled) startNavigation(label);
                    return; // callback Streamlit tetap menerima event asli
                }
                const railOpen = btn.closest('.st-key-dm_rail_open');
                const close = btn.closest('.st-key-dm-sidebar-toggle');
                const railData = btn.closest('.st-key-dm_rail_data');
                const railNetwork = btn.closest('.st-key-dm_rail_network');
                const railArchive = btn.closest('.st-key-dm_rail_archive');
                const data = btn.closest('.st-key-nav-main-data');
                const network = btn.closest('.st-key-nav-main-network');
                const archive = btn.closest('.st-key-nav-main-archive');
                if (!(railOpen || close || railData || railNetwork || railArchive || data || network || archive)) return;
                e.preventDefault();
                e.stopImmediatePropagation();
                sync();
                if (railOpen || close || railData || railNetwork || railArchive) {
                    // Mode sidebar berubah tanpa mengubah tinggi submenu.
                    // Jika ikon rail memilih grup lain, pasang grup baru sebelum
                    // panel mulai tampak dan matikan accordion untuk satu frame.
                    s.setAttribute('data-dm-suspend-accordion','');
                    state.mode = close ? 'compact' : 'expanded';
                    if (railData) state.group = 'data';
                    if (railNetwork) state.group = 'network';
                    if (railArchive) state.group = 'archive';
                    sync();
                    w.requestAnimationFrame(() => w.requestAnimationFrame(() => {
                        s.removeAttribute('data-dm-suspend-accordion');
                    }));
                    // Jangan biarkan fokus berada di layer yang kini inert.
                    const keyboard = e.detail === 0;
                    if (keyboard) {
                        const target = s.querySelector(close ?
                            '.st-key-dm_rail_open button' :
                            railData ? '.st-key-nav-main-data button' :
                            railNetwork ? '.st-key-nav-main-network button' :
                            railArchive ? '.st-key-nav-main-archive button' :
                            '.st-key-dm-sidebar-toggle button');
                        if (target) w.setTimeout(() => target.focus({preventScroll:true}), 180);
                    }
                } else {
                    const group = data ? 'data' : network ? 'network' : 'archive';
                    state.group = state.group === group ? 'none' : group;
                    sync();
                }
            }, true);
            // Resizing tetap native Streamlit; width transition hanya untuk toggle.
            d.addEventListener('pointerdown', e => {
                const s = getSidebar();
                if (!s || state.mode !== 'expanded') return;
                if (e.target.closest('[data-dm-resize-handle],[data-testid="stSidebarResizer"],[data-testid="stSidebarResizeHandle"]')) {
                    s.setAttribute('data-dm-resizing','');
                }
            }, true);
            const stopResize = () => {
                const s = getSidebar();
                if (s) s.removeAttribute('data-dm-resizing');
            };
            w.addEventListener('pointerup', stopResize, true);
            w.addEventListener('pointercancel', stopResize, true);
            w.addEventListener('blur', stopResize);
            new w.MutationObserver(schedule).observe(d.body, {childList:true, subtree:true});
            w.__dmSidebarControllerV12 = { sync };
            sync();
        })();
        </script>
        """,
        height=0,
        width=0,
        scrolling=False,
    )


halaman = st.session_state["halaman_navigasi"]


# =========================================================
# HEADER HALAMAN
# =========================================================

if halaman in activity_years:
    page_title = f"Arsip Laporan Aktivitas {halaman}"
    page_description = "Akses laporan harian tim berdasarkan periode pada tahun yang dipilih."
    section_title = "1. Daftar Laporan Aktivitas"
    upload_label = ""
    output_prefix = "Activity_Log"
    point_type_label = "Laporan Aktivitas"
elif halaman == "Migrasi ONU":
    page_title = "Peninjauan Migrasi ONU"
    page_description = (
        "Cari perpindahan ONU CST berdasarkan OLT Existing, Slot Existing, "
        "dan Port Existing."
    )
    section_title = "1. Cari Berdasarkan OLT, Slot, dan Port Existing"
    upload_label = ""
    output_prefix = "Migrasi_ONU"
    point_type_label = "Migrasi ONU"
elif halaman == "Data Migrasi Onu":
    page_title = "Data Migrasi Onu"
    page_description = (
        "Perbarui file Excel migrasi ONU yang menjadi sumber pencarian seluruh pengguna."
    )
    section_title = "1. Verifikasi Akses Admin"
    upload_label = ""
    output_prefix = "Migrasi_ONU"
    point_type_label = "Migrasi ONU"
elif halaman == "Konversi Data ODP":
    page_title = "Konversi Data ODP ke KML / KMZ"
    page_description = (
        "Mengonversi data ODP dari Excel menjadi file KML atau KMZ "
        "yang dapat digunakan pada Google Earth."
    )
    section_title = "1. Unggah Data Excel ODP"
    upload_label = "Unggah Data Excel Master ODP"
    output_prefix = "ODP_Master"
    point_type_label = "ODP"
elif halaman == "Konversi Data Customer":
    page_title = "Konversi Data Customer ke KML / KMZ"
    page_description = (
        "Mengonversi data Customer (CST) dari Excel menjadi file KML atau KMZ "
        "yang dapat digunakan pada Google Earth."
    )
    section_title = "1. Unggah Data Excel CST"
    upload_label = "Unggah Data Excel Master CST"
    output_prefix = "CST_Master"
    point_type_label = "Customer / CST"
elif halaman == "Generator Jalur Customer–ODP":
    page_title = "Generator Jalur CST–ODP"
    page_description = (
        "Mencocokkan ODP Code pada data CST dengan Code pada Master ODP, "
        "kemudian membentuk jalur dari koordinat Customer menuju ODP pada Google Earth."
    )
    section_title = "1. Unggah Data CST dan Master ODP"
    upload_label = "Unggah Data Excel CST"
    output_prefix = "Path_CST_ODP"
    point_type_label = "Path CST–ODP"
else:
    page_title = "Filter Data ODP & Customer"
    page_description = (
        "Unggah Master ODP dan Master CST terbaru, masukkan daftar ODP Referensi, "
        "kemudian unduh data hasil penyaringan dalam dua file Excel."
    )
    section_title = "1. Unggah Master ODP dan Master CST"
    upload_label = "Unggah Data Excel"
    output_prefix = "Data_Filter"
    point_type_label = "Data ODP & CST"

st.markdown(
    f"""
    <div class="hero">
        <h1>{page_title}</h1>
        <p>{page_description}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

def render_section_card(title, description=None, *, compact=False):
    """Heading visual konsisten; tidak mengubah widget maupun pengolahan data."""
    css_class = "section-card section-card--compact" if compact else "section-card"
    heading_tag = "h4" if compact else "h3"
    details = (
        f'<p style="margin:6px 0 0;color:#64748b;">{html.escape(str(description))}</p>'
        if description else ""
    )
    st.markdown(
        f'<div class="{css_class}">'
        f'<{heading_tag} style="margin:0;">{html.escape(str(title))}</{heading_tag}>'
        f'{details}</div>',
        unsafe_allow_html=True,
    )


section_descriptions = {
    "Migrasi ONU": "Pilih OLT Existing, lalu masukkan Slot dan Port. Nomor shelf dan urutan ONU akan dicocokkan otomatis dari data migrasi.",
    "Filter Data ODP & Customer": "Unggah seluruh data ODP dan CST terbaru dari sistem. Selanjutnya, masukkan daftar ODP Referensi.",
    "Generator Jalur Customer–ODP": "Sistem mencocokkan ODP Code pada data CST dengan Code pada Master ODP.",
}
render_section_card(section_title, section_descriptions.get(halaman))


def render_folder_preview(level1, level2, level3, item_label):
    """Pratinjau visual: mengikuti jumlah level aktif tanpa mengubah struktur KML."""
    levels = [str(level1)]
    levels.extend(str(level) for level in (level2, level3) if level != "Tanpa subfolder")
    levels.append(str(item_label))
    lines = [levels[0]]
    lines.extend("    " * (i - 1) + "└── " + label for i, label in enumerate(levels[1:], start=1))
    render_section_card("2.1. Pratinjau Struktur Folder", compact=True)
    st.code("\n".join(lines), language=None)


# =========================================================
# DIALOG PILIH ICON CST
# =========================================================

@st.dialog("🎨 Pilih Ikon Customer")
def pilih_icon_cst():
    st.write("Pilih ikon yang akan digunakan untuk seluruh titik Customer (CST).")

    icon_options = list(CST_ICONS.keys())

    # Pengaman tambahan agar nama ikon lama tidak menyebabkan ValueError.
    current_icon = st.session_state.get("cst_icon_name")
    if current_icon not in icon_options:
        current_icon = DEFAULT_CST_ICON
        st.session_state.cst_icon_name = current_icon
        st.session_state.cst_icon_url = CST_ICONS[current_icon]

    pilihan = st.selectbox(
        "Ikon Customer",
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
            <p style="margin-bottom:8px;color:#64748b;">Pratinjau Ikon</p>
            <img src="{CST_ICONS[pilihan]}" width="50">
            <br>
            <b>{html.escape(pilihan)}</b>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.button("✅ Terapkan Ikon", use_container_width=True):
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
        cst_header = {"Account No", "ODP Code", "Coordinate"}.issubset(row_set)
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
    3. Kolom gabungan bernama Coordinate (latitude,longitude).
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
# Generator Jalur Customer–ODP
# =========================================================

if halaman in activity_years:
    if activity_error:
        st.warning(activity_error)
        if st.button("Muat ulang arsip", key="activity_archive_reload"):
            load_activity_archive.clear()
            st.rerun()

    if st.session_state.pop("activity_archive_saved", False):
        st.success("Pengaturan arsip berhasil disimpan.")

    with st.container(key="activity-archive-list"):
        for index, period in enumerate(activity_data[halaman], start=1):
            with st.container(border=True, key=f"activity-period-{index}"):
                col_label, col_link = st.columns([3, 1.35], gap="medium")
                with col_label:
                    st.markdown(
                        f'<div class="activity-period">{index}. {html.escape(period["label"])}</div>'
                        f'<div class="activity-period-sub">{"Google Sheets" if period["url"] else "Laporan belum tersedia"}</div>',
                        unsafe_allow_html=True,
                    )
                with col_link:
                    if period["url"]:
                        st.link_button("Buka Google Sheets ↗", period["url"], key=f"activity_link_{halaman}_{index}", use_container_width=True)
                    else:
                        st.button("Belum tersedia", disabled=True, key=f"activity_unavailable_{halaman}_{index}", use_container_width=True)

    # Tombol pengaturan tersedia pada setiap tahun, bukan submenu tambahan.
    # Login dan semua proses penulisan diperiksa di sisi server.
    try:
        archive_password = str(st.secrets.get("ACTIVITY_LOG_ADMIN_PASSWORD", "") or st.secrets.get("MIGRASI_ADMIN_PASSWORD", ""))
    except Exception:
        archive_password = ""
    archive_verifier = hmac.digest(archive_password.encode("utf-8"), b"activity-archive-admin", "sha256").hex() if archive_password else ""
    archive_verified = bool(
        archive_verifier and hmac.compare_digest(
            str(st.session_state.get("activity_admin_verified", "")), archive_verifier
        )
    )
    if not archive_verified:
        st.session_state.pop("activity_admin_verified", None)
    with st.expander("⚙️  Pengaturan Arsip (Admin)", expanded=archive_verified):
        if not archive_password:
            st.info("Atur ACTIVITY_LOG_ADMIN_PASSWORD atau gunakan MIGRASI_ADMIN_PASSWORD di Streamlit Secrets untuk mengaktifkan pengaturan.")
        elif not archive_verified:
            with st.form("activity_admin_login", clear_on_submit=True):
                archive_entered_password = st.text_input("Password Admin", type="password", key="activity_admin_password")
                archive_login = st.form_submit_button("Verifikasi", type="primary", use_container_width=True)
            if archive_login:
                if hmac.compare_digest(archive_entered_password.encode("utf-8"), archive_password.encode("utf-8")):
                    st.session_state["activity_admin_verified"] = archive_verifier
                    st.rerun()
                else:
                    st.error("Password admin tidak sesuai.")
        else:
            status_col, logout_col = st.columns([3, 1])
            status_col.caption("Akses admin terverifikasi")
            if logout_col.button("Keluar", key="activity_admin_logout", use_container_width=True):
                st.session_state.pop("activity_admin_verified", None)
                st.rerun()

            if activity_error or not activity_config:
                st.warning("Pengaturan tidak dapat disimpan sebelum arsip berhasil dimuat.")
            else:
                render_section_card("2. Kelola Tahun dan Tautan", compact=True)
                st.caption("Tautan disimpan di repository GitHub yang digunakan aplikasi. Pastikan pengaturan berbagi Google Sheets hanya mengizinkan anggota tim yang berhak.")
                admin_options = activity_years + ["Tambah tahun baru"]
                edit_choice = st.selectbox("Pilih tahun yang ingin diatur", admin_options, index=activity_years.index(halaman), key=f"activity_edit_choice_{halaman}")
                adding = edit_choice == "Tambah tahun baru"
                periods_to_edit = empty_activity_periods() if adding else activity_data[edit_choice]
                revision = activity_sha or "initial"
                form_suffix = f"{edit_choice}_{revision}"

                with st.form("activity_archive_form_" + form_suffix):
                    if adding:
                        candidate = int(st.number_input("Tahun baru", min_value=2023, max_value=2100, value=min(2100, int(activity_years[-1]) + 1), step=1))
                        edit_year = str(candidate)
                    else:
                        edit_year = edit_choice

                    new_periods = []
                    for i, period in enumerate(periods_to_edit):
                        name_col, link_col = st.columns([1, 2])
                        label_value = name_col.text_input(f"Nama periode {i+1}", value=period["label"], max_chars=100, key=f"activity_label_{form_suffix}_{i}")
                        url_value = link_col.text_input(f"Tautan Google Sheets {i+1}", value=period["url"], placeholder="https://docs.google.com/spreadsheets/d/...", max_chars=2000, key=f"activity_url_{form_suffix}_{i}")
                        new_periods.append({"label": label_value.strip(), "url": url_value.strip()})

                    submit_archive = st.form_submit_button("Simpan Pengaturan", type="primary", use_container_width=True)

                def commit_archive(proposed, selected_year):
                    # Diperiksa ulang di server sebelum ada operasi tulis.
                    if not archive_verified or not activity_config or activity_error:
                        st.error("Akses admin diperlukan.")
                        return
                    try:
                        save_activity_archive(proposed, activity_sha, *activity_config)
                        st.session_state["activity_archive_saved"] = True
                        st.session_state["halaman_navigasi"] = selected_year
                        st.session_state["menu_terbuka"] = ACTIVITY_ARCHIVE_GROUP
                        st.rerun()
                    except requests.HTTPError as exc:
                        status = exc.response.status_code if exc.response is not None else None
                        if status in (409, 422):
                            load_activity_archive.clear()
                            st.error("Versi arsip berubah atau penyimpanan ditolak. Muat ulang sebelum menyimpan kembali.")
                        else:
                            st.error("GitHub menolak penyimpanan arsip. Periksa izin token dan repository.")
                    except (requests.RequestException, ValueError):
                        st.error("Pengaturan belum dapat disimpan. Periksa data dan koneksi, lalu coba lagi.")

                if submit_archive:
                    if adding and edit_year in activity_data:
                        st.error("Tahun tersebut sudah ada. Pilih tahun yang tersedia untuk mengubahnya.")
                    elif any(not period["label"] or not valid_activity_sheet_url(period["url"]) for period in new_periods):
                        st.error("Isi nama tiap periode dan gunakan tautan HTTPS Google Sheets yang valid. Tautan kosong diperbolehkan.")
                    else:
                        updated = dict(activity_data)
                        updated[edit_year] = new_periods
                        commit_archive(updated, edit_year)

                if not adding:
                    if len(activity_years) > 1:
                        with st.form("activity_remove_" + form_suffix):
                            confirm_remove = st.checkbox(f"Konfirmasi hapus tahun {edit_choice} beserta seluruh tautannya dari arsip.")
                            remove = st.form_submit_button("Hapus Tahun", use_container_width=True)
                        if remove:
                            if not confirm_remove:
                                st.warning("Centang konfirmasi sebelum menghapus.")
                            else:
                                updated = dict(activity_data)
                                updated.pop(edit_choice)
                                next_year = halaman if halaman in updated else sorted(updated, key=int)[-1]
                                commit_archive(updated, next_year)
                    else:
                        st.caption("Minimal satu tahun harus tetap tersedia agar pengaturan arsip dapat diakses.")

elif halaman == "Migrasi ONU":
    try:
        token, repo, branch = github_migration_config()
        with st.spinner("Memuat data migrasi ONU..."):
            migration_df = load_migration_data_from_github(token, repo, branch)

        if migration_df is None:
            st.warning(
                "Data migrasi ONU belum tersedia di penyimpanan. "
                "Admin perlu mengunggah file melalui menu Data Migrasi Onu."
            )
            st.stop()

        if migration_df.empty:
            st.warning("File migrasi ONU belum memiliki data.")
            st.stop()

        # Pecah format ONU EXISTING: shelf/slot/port:urutan CST.
        # Contoh 1/3/1:25 berarti shelf 1, slot 3, port 1, urutan CST 25.
        onu_parts = migration_df["ONU EXISTING"].astype(str).str.extract(
            r"^(\d+)/(\d+)/(\d+):(\d+)$"
        )
        olt_options = sorted(migration_df["OLT EXISTING"].dropna().astype(str).unique().tolist())
        search_col1, search_col2, search_col3 = st.columns([2, 1, 1])
        with search_col1:
            selected_olt = st.selectbox(
                "OLT Existing",
                options=olt_options,
                index=None,
                placeholder="Pilih OLT Existing",
                key="migration_search_olt",
            )

        # Slot tersedia mengikuti OLT yang dipilih, bukan input angka manual.
        slot_options = []
        if selected_olt:
            olt_mask = migration_df["OLT EXISTING"].astype(str).eq(selected_olt)
            slot_options = sorted(onu_parts.loc[olt_mask, 1].dropna().unique().tolist(), key=lambda x: int(x))
        with search_col2:
            selected_slot = st.selectbox(
                "Slot Existing",
                options=slot_options,
                index=None,
                placeholder="Pilih Slot",
                key=f"migration_search_slot_{selected_olt or 'none'}",
                disabled=not bool(selected_olt),
            )

        # Port tersedia mengikuti kombinasi OLT + Slot yang dipilih.
        port_options = []
        if selected_olt and selected_slot:
            olt_mask = migration_df["OLT EXISTING"].astype(str).eq(selected_olt)
            slot_mask = onu_parts[1].eq(str(selected_slot))
            port_options = sorted(
                onu_parts.loc[olt_mask & slot_mask, 2].dropna().unique().tolist(),
                key=lambda x: int(x),
            )
        with search_col3:
            selected_port = st.selectbox(
                "Port Existing",
                options=port_options,
                index=None,
                placeholder="Pilih Port",
                key=f"migration_search_port_{selected_olt or 'none'}_{selected_slot or 'none'}",
                disabled=not bool(selected_slot),
            )

        search_clicked = st.button(
            "Cari",
            type="primary",
            use_container_width=True,
            key="run_migration_search",
        )

        if search_clicked:
            if not selected_olt:
                st.warning("Pilih OLT Existing terlebih dahulu.")
            elif not selected_slot or not selected_port:
                st.warning("Pilih Slot Existing dan Port Existing terlebih dahulu.")
            else:
                matched_mask = (
                    migration_df["OLT EXISTING"].astype(str).eq(selected_olt)
                    & onu_parts[1].eq(str(selected_slot))
                    & onu_parts[2].eq(str(selected_port))
                )
                result_df = migration_df.loc[
                    matched_mask, MIGRASI_REQUIRED_COLUMNS
                ].reset_index(drop=True)

                st.session_state["migration_search_result"] = result_df
                st.session_state["migration_search_criteria"] = {
                    "olt": selected_olt,
                    "slot": str(selected_slot),
                    "port": str(selected_port),
                }

        result_df = st.session_state.get("migration_search_result")
        criteria = st.session_state.get("migration_search_criteria")
        if result_df is not None and criteria:
            render_section_card(
                "2. Hasil Pencarian",
                f"Filter: {criteria['olt']} | Slot {criteria['slot']} | "
                f"Port {criteria['port']}"
            )
            st.metric("Total ONU Ditemukan", f"{len(result_df):,}")

            if result_df.empty:
                st.info("Tidak ditemukan data ONU yang sesuai dengan kombinasi pencarian.")
            else:
                st.dataframe(
                    result_df,
                    use_container_width=True,
                    hide_index=True,
                    height=min(520, 38 + 35 * min(len(result_df), 13)),
                )
                excel_output = io.BytesIO()
                with pd.ExcelWriter(excel_output, engine="openpyxl") as writer:
                    result_df.to_excel(writer, index=False, sheet_name="Hasil Migrasi")
                    ws = writer.sheets["Hasil Migrasi"]
                    ws.freeze_panes = "A2"
                    ws.auto_filter.ref = ws.dimensions
                    for cells in ws.columns:
                        max_len = max(
                            (len(str(cell.value or "")) for cell in cells),
                            default=10,
                        )
                        ws.column_dimensions[cells[0].column_letter].width = min(max_len + 3, 45)

                st.download_button(
                    "⬇️ Unduh Hasil Pencarian (Excel)",
                    data=excel_output.getvalue(),
                    file_name="Hasil_Pencarian_Migrasi_ONU.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="download_migration_search",
                )

        if result_df is not None and criteria:
            st.divider()
            st.caption(
                f"Sumber data: {len(migration_df):,} baris | "
                f"{len(olt_options)} OLT Existing tersedia | "
                f"Data tersimpan di repository GitHub."
            )

    except KeyError as exc:
        st.error(
            f"Konfigurasi GitHub {exc} belum tersedia di Streamlit Secrets. "
            "Fitur pencarian memerlukan GITHUB_TOKEN, GITHUB_REPO, dan GITHUB_BRANCH."
        )
    except requests.RequestException as exc:
        st.error(f"Gagal mengambil data migrasi dari GitHub: {exc}")
    except Exception as exc:
        st.error(f"Terjadi kesalahan saat memuat pencarian migrasi ONU: {exc}")


elif halaman == "Data Migrasi Onu":
    st.warning(
        "Halaman ini khusus admin. Atur MIGRASI_ADMIN_PASSWORD di Streamlit Secrets "
        "sebelum fitur pembaruan digunakan."
    )
    try:
        configured_password = str(st.secrets["MIGRASI_ADMIN_PASSWORD"])
    except Exception:
        configured_password = ""

    if not configured_password:
        st.error("MIGRASI_ADMIN_PASSWORD belum diatur di Streamlit Secrets.")
    else:
        if not st.session_state.get("migration_admin_verified", False):
            with st.form("migration_admin_login_form", clear_on_submit=False):
                admin_password = st.text_input(
                    "Password Admin",
                    type="password",
                    key="migration_admin_password",
                    placeholder="Masukkan password admin",
                )
                login_submitted = st.form_submit_button(
                    "Verifikasi",
                    type="primary",
                    use_container_width=True,
                )
            if login_submitted:
                if admin_password == configured_password:
                    st.session_state["migration_admin_verified"] = True
                    st.success("Password benar. Akses admin berhasil dibuka.")
                    st.rerun()
                else:
                    st.error("Password admin tidak sesuai. Silakan coba lagi.")

        if st.session_state.get("migration_admin_verified", False):
            st.success("Akses admin terverifikasi.")
            if st.button("Keluar dari Mode Admin", key="migration_admin_logout"):
                st.session_state["migration_admin_verified"] = False
                st.session_state.pop("migration_admin_password", None)
                st.rerun()

            render_section_card(
                "2. Unggah Master Migrasi ONU",
                "File terbaru akan disimpan di repository GitHub dan digunakan sebagai sumber pencarian oleh seluruh pengguna aplikasi.",
            )
            migration_upload = st.file_uploader(
                "Unggah Excel Migrasi ONU terbaru",
                type=["xlsx"],
                key="migration_admin_upload",
            )

            if migration_upload is not None:
                try:
                    uploaded_bytes = migration_upload.getvalue()
                    preview_df = normalize_migration_dataframe(
                        pd.read_excel(io.BytesIO(uploaded_bytes))
                    )
                    olt_count = preview_df["OLT EXISTING"].nunique()
                    with st.expander("File valid – Pratinjau data sebelum disimpan"):
                        st.dataframe(
                            preview_df.head(10),
                            use_container_width=True,
                            hide_index=True,
                        )

                    if st.button(
                        "☁️ Simpan dan Perbarui Data Migrasi",
                        type="primary",
                        use_container_width=True,
                        key="save_migration_to_github",
                    ):
                        try:
                            token, repo, branch = github_migration_config()
                            with st.spinner("Menyimpan data migrasi ke GitHub..."):
                                save_migration_data_to_github(
                                    uploaded_bytes, token, repo, branch
                                )
                                load_migration_data_from_github.clear()
                            render_section_card("3. Hasil Pembaruan Data")
                            st.success(
                                "Data migrasi berhasil diperbarui. "
                                "Seluruh pengguna akan menggunakan file terbaru."
                            )
                            st.caption(
                                f"Total data tersimpan: {len(preview_df):,} baris | "
                                f"{olt_count} OLT Existing"
                            )
                            st.caption(
                                f"Repository: {repo} | Branch: {branch} | "
                                f"File: {MIGRASI_GITHUB_PATH}"
                            )
                        except KeyError as exc:
                            st.error(f"Konfigurasi GitHub {exc} belum tersedia.")
                        except requests.HTTPError as exc:
                            response = getattr(exc, "response", None)
                            if response is not None and response.status_code == 401:
                                st.error(
                                    "GitHub menolak autentikasi (401). Token di Streamlit Secrets "
                                    "tidak valid, salah salin, sudah dicabut/kedaluwarsa, atau aplikasi "
                                    "masih membaca token lama. Buat token baru, pastikan Resource owner "
                                    "adalah dosadass, repository ODP_Master dipilih, lalu Repository "
                                    "permissions → Contents = Read and write. Ganti GITHUB_TOKEN di "
                                    "Streamlit Secrets, simpan, lalu restart aplikasi. Jangan kirim token ke chat."
                                )
                            elif response is not None and response.status_code in (403, 404):
                                st.error(
                                    f"GitHub menolak akses ({response.status_code}). Periksa apakah "
                                    "token memiliki akses ke repository dosadass/ODP_Master dan izin "
                                    f"Contents: Read and write. Detail: {exc}"
                                )
                            else:
                                st.error(f"Gagal menyimpan file ke GitHub: {exc}")
                        except requests.RequestException as exc:
                            st.error(f"Gagal menyimpan file ke GitHub: {exc}")
                except Exception as exc:
                    st.error(f"File tidak dapat diproses: {exc}")


elif halaman == "Filter Data ODP & Customer":
    col_odp_upload, col_cst_upload = st.columns(2)
    with col_odp_upload:
        master_odp_file = st.file_uploader(
            "Master ODP (Excel)", type=["xlsx", "xls"], key="filter_master_odp"
        )
    with col_cst_upload:
        master_cst_file = st.file_uploader(
            "Master CST / Customer (Excel)", type=["xlsx", "xls"], key="filter_master_cst"
        )

    render_section_card(
        "2. Masukkan Daftar ODP Referensi",
        "Masukkan daftar ODP Referensi, satu kode per baris atau dipisahkan dengan koma. "
        "Kode duplikat akan diproses satu kali."
    )
    odp_reference_text = st.text_area(
        "Daftar ODP Referensi",
        placeholder="Contoh:\nODP-KCG-001\nODP-KCG-015\nODP-KCG-023",
        height=150,
        key="filter_odp_reference_text",
    )

    ODP_OUTPUT_COLUMNS = [
        "Code", "ODP Owner", "Name", "Kelurahan", "Kecamatan", "City",
        "Region", "District Name", "Ms. Partner Name", "District Region",
        "Capacity", "Active", "ODC Code", "Coordinate", "Create Date",
    ]
    CST_OUTPUT_COLUMNS = [
        "Account No", "Status", "District Name", "Kelurahan", "Kecamatan",
        "Provider", "Network Partner", "ODP Code", "Coordinate",
    ]

    def normalize_filter_code(value):
        if pd.isna(value):
            return ""
        return re.sub(r"\s+", "", str(value)).strip().upper()

    def parse_reference_codes(raw_text):
        # Terima daftar per baris, dipisah koma/titik koma, termasuk nomor list seperti "1. ODP-...".
        parts = re.split(r"[,;\n\r\t]+", raw_text or "")
        parsed_codes = []
        seen = set()
        for part in parts:
            code = re.sub(r"^\s*(?:[-*•]+\s*|\d+[.)]\s*)", "", part).strip()
            if not code:
                continue
            normalized = normalize_filter_code(code)
            if normalized and normalized not in seen:
                parsed_codes.append(code)
                seen.add(normalized)
        return parsed_codes

    def normalize_header(value):
        # Abaikan BOM, spasi berulang, serta perbedaan kapital dari export sistem.
        value = str(value).replace("\ufeff", "").strip()
        return re.sub(r"\s+", " ", value).casefold()

    def map_required_columns(df, expected_columns, label):
        lookup = {normalize_header(col): col for col in df.columns}
        missing = [col for col in expected_columns if normalize_header(col) not in lookup]
        if missing:
            actual = ", ".join(str(col) for col in df.columns)
            raise ValueError(
                f"Kolom {label} tidak ditemukan: {', '.join(missing)}. "
                f"Header yang terbaca dari file: {actual}"
            )
        rename_map = {lookup[normalize_header(col)]: col for col in expected_columns}
        return df.rename(columns=rename_map)

    both_files_ready = master_odp_file is not None and master_cst_file is not None
    if not both_files_ready:
        st.info("Unggah Master ODP dan Master CST untuk melanjutkan proses.")

    filter_just_completed = False
    if st.button(
        "Filter",
        type="primary",
        use_container_width=True,
        disabled=(not both_files_ready or not odp_reference_text.strip()),
        key="run_filter_odp_cst",
    ):
        try:
            with st.spinner("Membaca data sumber dan menyesuaikan ODP Referensi..."):
                odp_master_df = read_excel_auto_header(master_odp_file)
                cst_master_df = read_excel_auto_header(master_cst_file)

                # File sumber dipakai apa adanya: koordinat tetap satu kolom Coordinate.
                odp_master_df = map_required_columns(
                    odp_master_df, ODP_OUTPUT_COLUMNS, "Master ODP"
                )
                # Master CST mentah juga harus memiliki Account Name.
                # Kolom ini dipakai untuk melengkapi nilai Account No pada file output.
                cst_master_df = map_required_columns(
                    cst_master_df,
                    ["Account No", "Account Name", "Status", "District Name", "Kelurahan",
                     "Kecamatan", "Provider", "Network Partner", "ODP Code", "Coordinate"],
                    "Master CST",
                )

                reference_codes = parse_reference_codes(odp_reference_text)
                if not reference_codes:
                    raise ValueError("Daftar ODP Referensi belum berisi kode yang bisa dibaca.")

                reference_keys = {normalize_filter_code(code) for code in reference_codes}
                odp_master_df["__match_code"] = odp_master_df["Code"].apply(normalize_filter_code)
                cst_master_df["__match_code"] = cst_master_df["ODP Code"].apply(normalize_filter_code)

                filtered_odp = odp_master_df[
                    odp_master_df["__match_code"].isin(reference_keys)
                ].copy()
                filtered_cst = cst_master_df[
                    cst_master_df["__match_code"].isin(reference_keys)
                ].copy()

                # Gabungkan nomor akun dan nama customer untuk nilai kolom Account No output.
                def format_account_no(account_no, account_name):
                    def clean_account_part(value):
                        if pd.isna(value):
                            return ""
                        # Hindari hasil seperti 221104049.0 jika Excel membaca nomor sebagai float.
                        if isinstance(value, float) and value.is_integer():
                            return str(int(value))
                        return str(value).strip()

                    number = clean_account_part(account_no)
                    name = clean_account_part(account_name)
                    if number and name:
                        return f"{number} - {name}"
                    return number or name

                filtered_cst["Account No"] = filtered_cst.apply(
                    lambda row: format_account_no(row["Account No"], row["Account Name"]),
                    axis=1,
                )

                # Pertahankan kolom dan urutan persis seperti format yang diminta.
                filtered_odp = filtered_odp[ODP_OUTPUT_COLUMNS].drop_duplicates(
                    subset=["Code"], keep="first"
                ).reset_index(drop=True)
                filtered_cst = filtered_cst[CST_OUTPUT_COLUMNS].reset_index(drop=True)

                found_odp_keys = {
                    normalize_filter_code(code) for code in filtered_odp["Code"].tolist()
                }
                missing_from_master = [
                    code for code in reference_codes
                    if normalize_filter_code(code) not in found_odp_keys
                ]
                cst_codes_found = {
                    normalize_filter_code(code) for code in filtered_cst["ODP Code"].tolist()
                }
                no_customer_codes = [
                    code for code in reference_codes
                    if normalize_filter_code(code) in found_odp_keys
                    and normalize_filter_code(code) not in cst_codes_found
                ]

                def make_excel_bytes(dataframe, sheet_name):
                    output = io.BytesIO()
                    with pd.ExcelWriter(output, engine="openpyxl") as writer:
                        dataframe.to_excel(writer, index=False, sheet_name=sheet_name)
                        worksheet = writer.sheets[sheet_name]
                        worksheet.freeze_panes = "A2"
                        worksheet.auto_filter.ref = worksheet.dimensions
                        for cells in worksheet.columns:
                            max_len = max(
                                (len(str(cell.value or "")) for cell in cells),
                                default=10,
                            )
                            worksheet.column_dimensions[cells[0].column_letter].width = min(max_len + 3, 45)
                    return output.getvalue()

                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                st.session_state.filter_odp_result = make_excel_bytes(filtered_odp, "Data ODP")
                st.session_state.filter_cst_result = make_excel_bytes(filtered_cst, "Data CST")
                st.session_state.filter_odp_filename = f"Data_ODP_Relokasi_{timestamp}.xlsx"
                st.session_state.filter_cst_filename = f"Data_CST_Relokasi_{timestamp}.xlsx"
                st.session_state.filter_result_summary = {
                    "reference_count": len(reference_codes),
                    "odp_count": len(filtered_odp),
                    "cst_count": len(filtered_cst),
                    "missing_from_master": missing_from_master,
                    "no_customer_codes": no_customer_codes,
                }
            filter_just_completed = True
        except Exception as exc:
            st.error(f"Proses penyaringan gagal: {exc}")

    result_summary = st.session_state.get("filter_result_summary")
    if result_summary:
        render_section_card("3. Hasil Penyaringan Data")
        if filter_just_completed:
            st.success("Data ODP dan CST berhasil disaring.")
        metric1, metric2, metric3 = st.columns(3)
        metric1.metric("ODP Referensi", result_summary["reference_count"])
        metric2.metric("Data ODP", result_summary["odp_count"])
        metric3.metric("Data CST", result_summary["cst_count"])

        download_col1, download_col2 = st.columns(2)
        with download_col1:
            st.download_button(
                "⬇️ Unduh Data ODP",
                data=st.session_state.filter_odp_result,
                file_name=st.session_state.filter_odp_filename,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="download_filtered_odp",
            )
        with download_col2:
            st.download_button(
                "⬇️ Unduh Data CST",
                data=st.session_state.filter_cst_result,
                file_name=st.session_state.filter_cst_filename,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="download_filtered_cst",
            )

        if result_summary["missing_from_master"]:
            st.warning(
                "ODP Referensi berikut tidak ditemukan pada Master ODP: "
                + ", ".join(result_summary["missing_from_master"])
            )
        if result_summary["no_customer_codes"]:
            st.info(
                "ODP berikut ditemukan di Master ODP, tetapi tidak memiliki CST "
                "dengan ODP Code yang cocok: "
                + ", ".join(result_summary["no_customer_codes"])
            )
        st.caption(
            "Data CST diambil berdasarkan kecocokan kolom ODP Code dengan daftar ODP Referensi. "
            "Baris CST untuk setiap ODP Referensi akan ikut diambil seluruhnya."
        )


elif halaman == "Generator Jalur Customer–ODP":
    col_cst, col_odp = st.columns(2)
    with col_cst:
        cst_file = st.file_uploader(
            "File Excel CST", type=["xlsx", "xls"], key="path_cst_upload"
        )
    with col_odp:
        odp_file = st.file_uploader(
            "File Excel Master ODP", type=["xlsx", "xls"], key="path_odp_upload"
        )

    if cst_file is None or odp_file is None:
        st.info("Unggah kedua file Excel untuk memulai proses pembuatan jalur.")

        folder_settings, folder_preview = st.columns(2, gap="medium")
        with folder_settings:
            render_section_card("2. Pengaturan Struktur Folder", compact=True)
            for level in range(1, 4):
                st.selectbox(
                    f"Folder Level {level}",
                    ["Unggah Data Excel terlebih dahulu"],
                    disabled=True,
                    key=f"path_disabled_folder_{level}",
                )
        with folder_preview:
            render_folder_preview("ODP Code", "District Name", "Kelurahan", "Account No (garis CST → ODP)")
    else:
        try:
            cst_df = read_excel_auto_header(cst_file)
            odp_df = read_excel_auto_header(odp_file)
        except Exception as exc:
            st.error(f"File Excel gagal dibaca: {exc}")
            st.stop()

        # Generator Path menggunakan format output Filter Data: satu kolom Coordinate.
        cst_required = ["Account No", "ODP Code", "Coordinate"]
        odp_required = ["Code", "Coordinate"]
        cst_missing = [c for c in cst_required if c not in cst_df.columns]
        odp_missing = [c for c in odp_required if c not in odp_df.columns]

        if cst_missing:
            st.error("Kolom wajib tidak ditemukan pada file CST: " + ", ".join(cst_missing))
            st.stop()
        if odp_missing:
            st.error("Kolom wajib tidak ditemukan pada Master ODP: " + ", ".join(odp_missing))
            st.stop()
        if cst_df.empty or odp_df.empty:
            st.error("Salah satu file Excel tidak berisi data.")
            st.stop()

        def normalize_code(value):
            if pd.isna(value):
                return ""
            return str(value).strip().upper()

        def parse_coordinate(value):
            """Membaca Coordinate dengan format latitude,longitude."""
            if pd.isna(value):
                return None
            raw = str(value).strip()
            # Export sistem umumnya memakai koma; titik koma juga diterima.
            separator = "," if "," in raw else (";" if ";" in raw else None)
            if separator is None:
                return None
            parts = raw.split(separator)
            if len(parts) != 2:
                return None
            try:
                lat = float(pd.to_numeric(parts[0].strip(), errors="raise"))
                lon = float(pd.to_numeric(parts[1].strip(), errors="raise"))
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    return None
                return lat, lon
            except (ValueError, TypeError):
                return None

        # Buat indeks ODP. Jika ada Code duplikat, gunakan koordinat valid pertama.
        odp_lookup = {}
        duplicate_odp_codes = set()
        for _, odp_row in odp_df.iterrows():
            code = normalize_code(odp_row["Code"])
            if not code:
                continue
            coords = parse_coordinate(odp_row["Coordinate"])
            if code in odp_lookup:
                duplicate_odp_codes.add(code)
                if odp_lookup[code] is None and coords is not None:
                    odp_lookup[code] = coords
            else:
                odp_lookup[code] = coords

        # Pengaturan struktur folder ditampilkan pada halaman utama.
        folder_columns = [c for c in cst_df.columns if c != "Coordinate"]
        if not folder_columns:
            st.error("Tidak terdapat kolom CST yang dapat digunakan sebagai folder.")
            st.stop()

        default1 = "ODP Code" if "ODP Code" in folder_columns else folder_columns[0]
        default2 = "District Name" if "District Name" in folder_columns else "Tanpa subfolder"
        default3 = "Kelurahan" if "Kelurahan" in folder_columns else "Tanpa subfolder"
        if default2 == default1:
            default2 = "Tanpa subfolder"
        if default3 in [default1, default2]:
            default3 = "Tanpa subfolder"

        folder_settings, folder_preview = st.columns(2, gap="medium")
        with folder_settings:
            render_section_card("2. Pengaturan Struktur Folder", compact=True)
            folder1 = st.selectbox(
                "Level Folder 1", folder_columns,
                index=folder_columns.index(default1), key="path_folder1"
            )
            folder2_options = ["Tanpa subfolder"] + folder_columns
            folder2 = st.selectbox(
                "Level Folder 2", folder2_options,
                index=folder2_options.index(default2), key="path_folder2"
            )
            folder3_options = ["Tanpa subfolder"] + folder_columns
            folder3 = st.selectbox(
                "Level Folder 3", folder3_options,
                index=folder3_options.index(default3), key="path_folder3"
            )
        with folder_preview:
            render_folder_preview(folder1, folder2, folder3, "Account No (garis CST → ODP)")

        duplicate_folders = [folder1]
        if folder2 != "Tanpa subfolder":
            duplicate_folders.append(folder2)
        if folder3 != "Tanpa subfolder":
            duplicate_folders.append(folder3)
        if len(duplicate_folders) != len(set(duplicate_folders)):
            st.error("Kolom yang sama tidak dapat digunakan pada lebih dari satu Level Folder.")
            st.stop()
        if folder2 == "Tanpa subfolder" and folder3 != "Tanpa subfolder":
            st.error("Level Folder 3 hanya dapat digunakan apabila Level Folder 2 telah dipilih.")
            st.stop()

        render_section_card("3. Pengaturan Tampilan Jalur")
        line_col1, line_col2 = st.columns(2)
        with line_col1:
            line_color_choice = st.selectbox(
                "Warna jalur", ["Kuning", "Biru", "Merah", "Hijau", "Putih"],
                index=0, key="path_line_color"
            )
        with line_col2:
            line_width = st.slider(
                "Ketebalan jalur", min_value=1, max_value=8, value=3,
                key="path_line_width"
            )

        duplicate_folders = [folder1]
        if folder2 != "Tanpa subfolder":
            duplicate_folders.append(folder2)
        if folder3 != "Tanpa subfolder":
            duplicate_folders.append(folder3)
        if len(duplicate_folders) != len(set(duplicate_folders)):
            st.error("Kolom yang sama tidak dapat digunakan pada lebih dari satu Level Folder.")
            st.stop()
        if folder2 == "Tanpa subfolder" and folder3 != "Tanpa subfolder":
            st.error("Level Folder 3 hanya dapat digunakan apabila Level Folder 2 telah dipilih.")
            st.stop()


        color_map = {
            "Kuning": "ff00ffff",  # KML memakai urutan warna AABBGGRR
            "Biru": "ffff0000",
            "Merah": "ff0000ff",
            "Hijau": "ff00ff00",
            "Putih": "ffffffff",
        }

        col_g, col_p = st.columns(2)
        with col_g:
            generate_path = st.button(
                "Generate KML & KMZ", use_container_width=True,
                key="generate_path_cst_odp"
            )
        with col_p:
            publish_path = st.button(
                "Publikasikan ke GitHub", use_container_width=True,
                key="publish_path_cst_odp"
            )

        if generate_path or publish_path:
            path_kml_name = "Path_CST_ODP.kml"
            path_kmz_name = "Path_CST_ODP.kmz"
            path_kml = simplekml.Kml(name=f"Path CST ke ODP - {TODAY}")
            stats_path = {
                "success": 0, "unmatched": 0, "invalid_cst": 0,
                "invalid_odp": 0, "empty_code": 0
            }
            unmatched_rows = []

            def add_path(target_folder, cst_row):
                account = str(cst_row["Account No"]).strip()
                odp_code = normalize_code(cst_row["ODP Code"])
                if not odp_code:
                    stats_path["empty_code"] += 1
                    return
                if odp_code not in odp_lookup:
                    stats_path["unmatched"] += 1
                    unmatched_rows.append({"Account No": account, "ODP Code": cst_row["ODP Code"], "Alasan": "Kode ODP Tidak Terdaftar"})
                    return

                cst_coords = parse_coordinate(cst_row["Coordinate"])
                if cst_coords is None:
                    stats_path["invalid_cst"] += 1
                    unmatched_rows.append({"Account No": account, "ODP Code": cst_row["ODP Code"], "Alasan": "Coordinate CST tidak valid (format latitude,longitude)"})
                    return

                odp_coords = odp_lookup[odp_code]
                if odp_coords is None:
                    stats_path["invalid_odp"] += 1
                    unmatched_rows.append({"Account No": account, "ODP Code": cst_row["ODP Code"], "Alasan": "Coordinate ODP tidak valid (format latitude,longitude)"})
                    return

                cst_lat, cst_lon = cst_coords
                odp_lat, odp_lon = odp_coords
                safe_account = account if account and account.lower() != "nan" else "Customer tanpa nomor akun"
                line = target_folder.newlinestring(
                    name=safe_account,
                    description=(
                        f"Account No: {html.escape(safe_account)}<br>"
                        f"ODP Code: {html.escape(str(cst_row['ODP Code']))}<br>"
                        f"Koordinat CST: {cst_lat}, {cst_lon}<br>"
                        f"Koordinat ODP: {odp_lat}, {odp_lon}"
                    ),
                    coords=[(cst_lon, cst_lat), (odp_lon, odp_lat)],
                )
                line.style.linestyle.color = color_map[line_color_choice]
                line.style.linestyle.width = line_width
                stats_path["success"] += 1

            def make_path_folders(frame, parent, level=1):
                if level == 1:
                    col = folder1
                elif level == 2:
                    col = folder2
                else:
                    col = folder3

                if col == "Tanpa subfolder":
                    for _, customer_row in frame.iterrows():
                        add_path(parent, customer_row)
                    return

                for value, subframe in frame.groupby(col, dropna=False, sort=True):
                    child = parent.newfolder(name=clean_folder_value(value))
                    if level == 1:
                        if folder2 == "Tanpa subfolder":
                            for _, customer_row in subframe.iterrows():
                                add_path(child, customer_row)
                        else:
                            make_path_folders(subframe, child, 2)
                    elif level == 2:
                        if folder3 == "Tanpa subfolder":
                            for _, customer_row in subframe.iterrows():
                                add_path(child, customer_row)
                        else:
                            make_path_folders(subframe, child, 3)
                    else:
                        for _, customer_row in subframe.iterrows():
                            add_path(child, customer_row)

            try:
                make_path_folders(cst_df, path_kml)
                kml_bytes = path_kml.kml().encode("utf-8")
                with open(path_kml_name, "wb") as f:
                    f.write(kml_bytes)
                with zipfile.ZipFile(path_kmz_name, "w", zipfile.ZIP_DEFLATED) as kmz:
                    kmz.writestr("doc.kml", kml_bytes)
            except Exception as exc:
                st.error(f"Gagal membuat file jalur KML/KMZ: {exc}")
                st.stop()

            render_section_card("4. Hasil Pembuatan Jalur")
            st.caption(
                f"Data sumber: {len(cst_df):,} baris CST | "
                f"{len(odp_df):,} baris Master ODP | "
                "Pencocokan: CST ODP Code → Master ODP Code | Koordinat: Coordinate"
            )
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Jalur Berhasil Dibuat", f"{stats_path['success']:,}")
            m2.metric("ODP Tidak Ditemukan", f"{stats_path['unmatched']:,}")
            m3.metric("Koordinat Customer Tidak Valid", f"{stats_path['invalid_cst']:,}")
            m4.metric("Koordinat ODP Tidak Valid", f"{stats_path['invalid_odp']:,}")
            if stats_path["empty_code"]:
                st.warning(f"{stats_path['empty_code']:,} baris tidak memiliki ODP Code.")
            if duplicate_odp_codes:
                st.warning(
                    f"Ditemukan {len(duplicate_odp_codes):,} kode ODP duplikat di Master ODP. "
                    "Sistem memakai koordinat valid pertama yang ditemukan untuk setiap kode."
                )
            st.success(
                f"Selesai. {stats_path['success']:,} garis berhasil dibuat dari "
                f"{len(cst_df):,} data CST."
            )

            dl1, dl2 = st.columns(2)
            with dl1:
                with open(path_kml_name, "rb") as f:
                    st.download_button(
                        "Unduh File Jalur KML", data=f.read(),
                        file_name=path_kml_name,
                        mime="application/vnd.google-earth.kml+xml",
                        use_container_width=True, key="download_path_kml"
                    )
            with dl2:
                with open(path_kmz_name, "rb") as f:
                    st.download_button(
                        "Unduh File Jalur KMZ", data=f.read(),
                        file_name=path_kmz_name,
                        mime="application/vnd.google-earth.kmz",
                        use_container_width=True, key="download_path_kmz"
                    )

            if unmatched_rows:
                with st.expander("Lihat Data Customer yang Gagal Dibuatkan Jalur"):
                    st.dataframe(pd.DataFrame(unmatched_rows), use_container_width=True)

            if publish_path:
                render_section_card("5. Detail Publikasi")
                try:
                    token = st.secrets["GITHUB_TOKEN"]
                    repo = st.secrets["GITHUB_REPO"]
                    branch = st.secrets["GITHUB_BRANCH"]
                    with open(path_kmz_name, "rb") as f:
                        content = base64.b64encode(f.read()).decode("utf-8")
                    github_path = path_kmz_name
                    url = f"https://api.github.com/repos/{repo}/contents/{github_path}"
                    headers = {
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github+json",
                        "X-GitHub-Api-Version": "2022-11-28",
                    }
                    current = requests.get(url, headers=headers, params={"ref": branch}, timeout=30)
                    sha = None
                    if current.status_code == 200:
                        sha = current.json().get("sha")
                    elif current.status_code != 404:
                        st.error(f"Gagal memeriksa file pada GitHub: {current.status_code} - {current.text}")
                        st.stop()
                    payload = {
                        "message": f"Update {github_path} - {TODAY}",
                        "content": content,
                        "branch": branch,
                    }
                    if sha:
                        payload["sha"] = sha
                    response = requests.put(url, headers=headers, json=payload, timeout=60)
                    if response.status_code in (200, 201):
                        st.success(f"Publikasi Berhasil: {github_path}")
                    else:
                        st.error(f"Publikasi gagal: {response.status_code} - {response.text}")
                except KeyError as exc:
                    st.error(f"Konfigurasi Secret GitHub {exc} belum tersedia pada Streamlit Secrets.")
                except requests.RequestException as exc:
                    st.error(f"Terjadi kendala koneksi ke GitHub: {exc}")
                except Exception as exc:
                    st.error(f"Terjadi kesalahan saat publikasi: {exc}")

else:
    # =========================================================
    # UPLOAD FILE
    # =========================================================

    uploaded_file = st.file_uploader(
        upload_label,
        type=["xlsx", "xls"],
        key="excel_upload",
    )

    if uploaded_file is None:
        st.info(f"Silakan Unggah Data Excel untuk menampilkan pengaturan {point_type_label}.")

        folder_settings, folder_preview = st.columns(2, gap="medium")
        with folder_settings:
            render_section_card("2. Pengaturan Struktur Folder", compact=True)
            for level in range(1, 4):
                st.selectbox(
                    f"Folder Level {level}",
                    ["Unggah Data Excel terlebih dahulu"],
                    disabled=True,
                    key=f"disabled_folder_{level}",
                )
        with folder_preview:
            if halaman == "Konversi Data ODP":
                render_folder_preview("Region", "District Name", "Tanpa subfolder", "Nama ODP")
            else:
                render_folder_preview("ODP Code", "District Name", "Kelurahan", "Account No (titik CST)")
    else:
        try:
            df = read_excel_auto_header(uploaded_file)
        except Exception as exc:
            st.error(f"File Excel gagal dibaca: {exc}")
            st.stop()

        if df.empty:
            st.error("File Excel tidak berisi data.")
            st.stop()

        coordinate_info = find_coordinate_columns(df)

        if coordinate_info is None:
            st.error(
                "Kolom koordinat tidak ditemukan. Pastikan file memiliki kolom 'Coordinate' "
                "atau pasangan kolom 'Lat' dan 'Long' dengan format latitude,longitude."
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
            st.error("Tidak terdapat kolom yang dapat digunakan sebagai folder.")
            st.stop()

        # =====================================================
        # PENGATURAN CST
        # =====================================================

        if halaman == "Konversi Data Customer":
            col_info, col_button = st.columns([3, 1])

            with col_info:
                st.caption(f"Ikon Customer yang digunakan: **{st.session_state.cst_icon_name}**")

            with col_button:
                if st.button("🎨 Pilih Ikon", use_container_width=True):
                    pilih_icon_cst()

        # =====================================================
        # PENGATURAN STRUKTUR FOLDER DI HALAMAN UTAMA
        # =====================================================

        if halaman == "Konversi Data ODP":
            default_folder_1 = (
                "Region" if "Region" in folder_columns else folder_columns[0]
            )
            default_folder_2 = (
                "District Name" if "District Name" in folder_columns
                else "Tanpa subfolder"
            )
            default_folder_3 = "Tanpa subfolder"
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
                else "Tanpa subfolder"
            )
            default_folder_3 = (
                "Kelurahan"
                if "Kelurahan" in folder_columns
                and "Kelurahan" not in [default_folder_1, default_folder_2]
                else "Tanpa subfolder"
            )

        folder_settings, folder_preview = st.columns(2, gap="medium")
        with folder_settings:
            render_section_card("2. Pengaturan Struktur Folder", compact=True)
            folder1 = st.selectbox(
                "Level Folder 1",
                folder_columns,
                index=folder_columns.index(default_folder_1),
                key=f"{halaman}_folder1",
            )

            folder2_options = ["Tanpa subfolder"] + folder_columns
            folder2 = st.selectbox(
                "Level Folder 2",
                folder2_options,
                index=folder2_options.index(default_folder_2),
                key=f"{halaman}_folder2",
            )

            folder3_options = ["Tanpa subfolder"] + folder_columns
            folder3 = st.selectbox(
                "Level Folder 3",
                folder3_options,
                index=folder3_options.index(default_folder_3),
                key=f"{halaman}_folder3",
            )
        with folder_preview:
            render_folder_preview(folder1, folder2, folder3, point_type_label)

        # Peringatan jika pengguna memilih kolom folder yang sama berulang.
        selected_folder_columns = [folder1]
        if folder2 != "Tanpa subfolder":
            selected_folder_columns.append(folder2)
        if folder3 != "Tanpa subfolder":
            selected_folder_columns.append(folder3)

        if len(selected_folder_columns) != len(set(selected_folder_columns)):
            st.warning(
                "Ada kolom folder yang dipilih lebih dari satu kali. "
                "Pilih kolom yang berbeda atau ubah level tersebut menjadi "
                "'Tanpa subfolder'."
            )

        # =====================================================
        # INFORMASI DATA DAN TOMBOL AKSI
        # =====================================================

        col_generate, col_publish = st.columns(2)

        with col_generate:
            generate = st.button(
                "Generate KML & KMZ",
                use_container_width=True,
                key=f"{halaman}_generate",
            )

        with col_publish:
            publish = st.button(
                "Publikasikan ke GitHub",
                use_container_width=True,
                key=f"{halaman}_publish",
            )

        st.divider()

        # =====================================================
        # PROSES GENERATE / PUBLISH
        # =====================================================

        if generate or publish:
            if len(selected_folder_columns) != len(set(selected_folder_columns)):
                st.error("Periksa kembali pilihan folder. Setiap tingkat harus menggunakan kolom yang berbeda.")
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

                if halaman == "Konversi Data ODP":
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

                if halaman == "Konversi Data ODP":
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

                    if folder2 == "Tanpa subfolder":
                        for _, row in df1.iterrows():
                            create_point(folder_a, row)
                        continue

                    for value2, df2 in df1.groupby(folder2, dropna=False, sort=True):
                        folder_b = folder_a.newfolder(name=clean_folder_value(value2))

                        if folder3 == "Tanpa subfolder":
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
                render_section_card("3. Hasil Generate File")
                st.success("Pembuatan file berhasil diselesaikan.")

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
                            <p>Data Gagal Diproses</p>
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
                            <h1 style="font-size:30px;">Berhasil</h1>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                st.caption(
                    f"Total data yang terbaca: **{len(df):,} baris** | "
                    f"Kolom koordinat: **{coordinate_label}**"
                )

                if halaman == "Konversi Data ODP":
                    st.caption(
                        f"Rincian status ODP: {stats['idle']:,} IDLE (biru) dan "
                        f"{stats['full']:,} FULL (merah)."
                    )

                download_col1, download_col2 = st.columns(2)

                with download_col1:
                    with open(kml_path, "rb") as file:
                        st.download_button(
                            "Unduh File KML",
                            data=file.read(),
                            file_name=kml_path,
                            mime="application/vnd.google-earth.kml+xml",
                            use_container_width=True,
                            key=f"{halaman}_download_kml",
                        )

                with download_col2:
                    with open(kmz_path, "rb") as file:
                        st.download_button(
                            "Unduh File KMZ",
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
                render_section_card("4. Detail Publikasi")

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
                                "Gagal memeriksa file pada GitHub: "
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
                            st.success("✔ Publikasi Berhasil!")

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
                                f"Publikasi gagal: {response.status_code} - "
                                f"{response.text}"
                            )

                    except KeyError as exc:
                        st.error(
                            f"Konfigurasi Secret GitHub {exc} belum tersedia. "
                            "Periksa pengaturan Secrets di Streamlit."
                        )
                    except requests.RequestException as exc:
                        st.error(f"Terjadi kendala koneksi ke GitHub: {exc}")
                    except Exception as exc:
                        st.error(f"Terjadi kesalahan saat publikasi: {exc}")
                else:
                    st.info(
                        "File Berhasil Dibuat. Pilih **Publikasikan ke GitHub** "
                        "jika ingin memperbarui file di repository."
                    )
