"""Social Media Content Planner & Scheduler (PAS & PTD) - versi rapi & responsif."""
from __future__ import annotations

import hmac
import html
import re
import urllib.parse
from datetime import datetime, time, timedelta, timezone

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Sosmed Planner · PAS & PTD", page_icon=":material/calendar_month:", layout="wide", initial_sidebar_state="expanded")

# ───────────────────────── Konfigurasi ─────────────────────────
SHEET_NAME = "Content Database Sosmed"
REQUEST_SHEET = "Request Konten"
SCOPE = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
WIB = timezone(timedelta(hours=7))
DT_FMT = "%Y-%m-%d %H:%M"

CATEGORIES = ["PAS", "PTD"]
PLATFORMS = ["Instagram"]
TIPE = ["IG Feed", "IG Story", "IG Reel"]
STATUSES = ["Draft", "Scheduled", "Posted"]
REQ_STATUSES = ["Menunggu Review", "Disetujui", "Ditolak"]

CONTENT_COLS = ["ID", "Kategori", "Judul Konten", "Platform", "Tipe Konten", "Jadwal Upload",
                "Link Google Drive", "Status", "Approval", "Approved By", "Catatan"]
REQUEST_COLS = ["ID", "Kategori", "Judul Request", "Platform", "Tipe Konten", "Pengaju",
                "Link Referensi", "Status Request", "Catatan"]

# Hak akses menu per user (tidak sensitif, boleh di kode)
M_DASH = ":material/dashboard: Dashboard"
M_PAS, M_PTD, M_ADD, M_REQ = ":material/list_alt: Konten PAS", ":material/list_alt: Konten PTD", ":material/add_circle: Tambah Konten", ":material/inbox: Request Konten"
M_APP_PAS, M_APP_PTD, M_NOTIF, M_WA = ":material/task_alt: Approval PAS", ":material/task_alt: Approval PTD", ":material/notifications: Notifikasi & Riwayat", ":material/chat: WhatsApp Reminder"
FULL = [M_DASH, M_PAS, M_PTD, M_ADD, M_REQ, M_APP_PAS, M_APP_PTD, M_NOTIF, M_WA]
ACCESS = {  # menu & kategori (PAS/PTD) yang boleh diakses tiap user
    "SURYA": {"cats": CATEGORIES, "menus": FULL},
    "SANI": {"cats": CATEGORIES, "menus": FULL},
    "GILANG": {"cats": CATEGORIES, "menus": [M_DASH, M_PAS, M_PTD, M_REQ, M_APP_PAS, M_APP_PTD, M_NOTIF]},
    "REZA": {"cats": CATEGORIES, "menus": [M_DASH, M_PAS, M_PTD, M_REQ, M_APP_PAS, M_APP_PTD, M_NOTIF]},
    "LARAS": {"cats": ["PTD"], "menus": [M_DASH, M_PTD, M_REQ, M_APP_PTD]},
    "FIAN": {"cats": ["PTD"], "menus": [M_DASH, M_PTD, M_REQ, M_APP_PTD]},
    "EMMA": {"cats": ["PAS"], "menus": [M_DASH, M_PAS, M_REQ, M_APP_PAS]},
}
REVIEWERS = {"SURYA", "SANI", "REZA", "GILANG"}  # boleh ubah status request

# ───────────────────────── Tampilan (CSS) ─────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
:root { --a1:#6366F1; --a2:#8B5CF6; --sf:#FFFFFF; --ln:#DDE3F0; --mu:#64748B; --r:22px; }
html, body, [class*="css"], .stMarkdown { font-family:'Plus Jakarta Sans',sans-serif; }
.stApp { background: radial-gradient(900px 420px at 100% -8%, #E6E4FF 0%, transparent 60%), #F4F6FB; }
[data-testid="stToolbar"], [data-testid="stDecoration"], footer { display:none !important; }
header[data-testid="stHeader"] { background:transparent; pointer-events:none; }
.block-container { max-width:1100px; padding:1rem 1rem 4rem; }
h1 { font-weight:800 !important; letter-spacing:-.02em; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius:var(--r) !important; background:var(--sf);
  border:2px solid var(--ln) !important; border-left:5px solid var(--a1) !important; transition:box-shadow .2s; }
[data-testid="stVerticalBlockBorderWrapper"]:hover { box-shadow:0 14px 32px -16px rgba(79,70,229,.45); }
[data-testid="stSidebar"] { background:#fff; border-right:2px solid var(--ln); }
.stButton > button, .stLinkButton > a { border-radius:14px; font-weight:600; min-height:42px; border:1.5px solid var(--ln); }
.stButton > button:hover, .stLinkButton > a:hover { border-color:var(--a1); color:var(--a1); }
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] { background:var(--a1); border-color:var(--a1); color:#fff; }
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="textarea"] { border-radius:14px !important; background:#F4F6FB !important; }
[data-testid="stExpander"] { border-radius:16px; border:1.5px solid var(--ln); }

/* menu samping (desktop) */
.st-key-sidenav button { justify-content:flex-start !important; border:0 !important; background:transparent !important;
  color:#475569 !important; min-height:58px; border-radius:16px !important; padding:0 18px !important; box-shadow:none !important; }
.st-key-sidenav button[kind="primary"], .st-key-sidenav button[data-testid="stBaseButton-primary"] {
  background:transparent !important; color:var(--a1) !important; font-weight:700; }
.st-key-sidenav button > div { justify-content:flex-start !important; width:100%; }
.st-key-sidenav button p { display:flex; align-items:center; gap:14px; font-size:1.12rem; font-weight:600; margin:0; }
.st-key-sidenav [data-testid="stIconMaterial"] { font-size:1.6rem !important; }
.st-key-sidenav .stButton { margin:0; }
.st-key-sidenav { position:relative; gap:4px !important; --i:0; }
.st-key-sidenav::before { content:""; position:absolute; left:0; right:0; top:calc(var(--i) * 62px); height:58px;
  background:#EEF1FF; border-radius:16px; transition:top .45s cubic-bezier(.34,1.4,.64,1); }
.st-key-sidenav > * { position:relative; z-index:1; }
.st-key-sidenav button { transition:color .25s; }
@media (min-width:769px) {
  section[data-testid="stSidebar"] { width:300px !important; min-width:300px !important; margin-left:0 !important;
    transform:none !important; visibility:visible !important; }
  [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display:none !important; }
}
[data-testid="stSidebar"] h3 { font-size:1.45rem; font-weight:800; margin-bottom:2px; }
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { font-size:.92rem; margin-bottom:12px; }

/* hero */
.hero { position:relative; overflow:hidden; background:linear-gradient(135deg,var(--a1),var(--a2)); color:#fff;
  padding:22px 24px; border-radius:var(--r); margin-bottom:14px; }
.hero::after { content:""; position:absolute; right:-40px; top:-60px; width:210px; height:210px; border-radius:50%; background:rgba(255,255,255,.14); }
.hero h1 { color:#fff; margin:0; font-size:1.7rem !important; } .hero p { margin:4px 0 0; opacity:.92; font-size:.92rem; }
.hero .dchip { display:inline-block; margin-top:12px; background:rgba(255,255,255,.2); padding:3px 12px; border-radius:999px; font-size:.78rem; }

/* kpi */
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:10px; margin:6px 0 16px; }
.kpi { display:flex; gap:12px; align-items:center; background:var(--sf); border:2px solid var(--ln); border-left:5px solid var(--a1);
  border-radius:var(--r); padding:12px 14px; }
.kpi b { display:block; font-size:1.55rem; line-height:1.15; } .kpi span { color:var(--mu); font-size:.78rem; }
.kt, .tile { display:flex; align-items:center; justify-content:center; flex:none; font-style:normal; }
.kt { width:38px; height:38px; border-radius:13px; background:#EEF1FF; color:var(--a1); }
.tile { width:42px; height:42px; border-radius:14px; background:linear-gradient(135deg,var(--a1),var(--a2)); color:#fff; }
.kt .ico, .tile .ico { margin:0; width:19px; height:19px; }

/* kartu konten */
.ct { display:flex; gap:12px; align-items:flex-start; margin-bottom:10px; }
.c-title { font-weight:700; font-size:1.02rem; margin-bottom:6px; line-height:1.3; }
.c-sub { color:var(--mu); font-size:.84rem; margin-top:8px; line-height:1.9; }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
.chip { background:#F1F4FB; color:#475569; border-radius:999px; padding:4px 12px; font-size:.78rem; font-weight:500; }
.ico { width:16px; height:16px; stroke:currentColor; fill:none; stroke-width:1.9; stroke-linecap:round; stroke-linejoin:round; vertical-align:-3px; margin-right:6px; }
.badge { display:inline-block; padding:2px 11px; border-radius:999px; font-size:.74rem; font-weight:600; margin:0 6px 4px 0; }
.gray{background:#F1F5F9;color:#475569}.blue{background:#DBEAFE;color:#1D4ED8}
.green{background:#DCFCE7;color:#15803D}.amber{background:#FEF3C7;color:#B45309}
.red{background:#FEE2E2;color:#B91C1C}.violet{background:#EDE9FE;color:#6D28D9}

/* dashboard */
.br { margin:12px 0; } .brh { display:flex; justify-content:space-between; font-size:.86rem; }
.trk { height:9px; background:#EEF1F9; border-radius:99px; overflow:hidden; margin-top:6px; }
.trk i { display:block; height:100%; background:linear-gradient(90deg,var(--a1),var(--a2)); border-radius:99px; }
.up { display:flex; gap:12px; align-items:center; padding:10px 0; border-top:1.5px solid var(--ln); }
.up:first-child { border-top:0; }
.dt { width:48px; text-align:center; background:#EEF1FF; color:var(--a1); border-radius:14px; padding:6px 0; flex:none; }
.dt b { display:block; font-size:1.2rem; line-height:1.1; } .dt span { font-size:.7rem; font-weight:600; }
.grow { flex:1; min-width:0; }

[class*="st-key-act_"] [data-testid="stPopover"] button { color:#E11D48; }
[data-testid="stButtonGroup"] button { border-radius:999px !important; font-weight:600; min-height:44px; padding:0 22px; border:1.5px solid var(--ln); }
[data-testid="stButtonGroup"] button[data-testid="stBaseButton-segmented_controlActive"],
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"] {
  background:#EEF1FF !important; color:var(--a1) !important; border-color:var(--a1) !important; }
.stLinkButton > a[kind="primary"], .stLinkButton > a[data-testid="stBaseLinkButton-primary"] {
  background:var(--a1) !important; border-color:var(--a1) !important; color:#fff !important; }

/* kartu KPI dashboard: seluruh kartu bisa diklik */
[class*="st-key-kpi_"] { position:relative; }
[class*="st-key-kpib_"] { position:absolute !important; inset:0; z-index:3; }
[class*="st-key-kpib_"] .stButton { height:100%; width:100%; }
[class*="st-key-kpib_"] button { width:100%; height:100% !important; opacity:0; cursor:pointer; }
[class*="st-key-kpi_"]:hover .kpi { border-color:var(--a1); box-shadow:0 14px 30px -16px rgba(79,70,229,.55); transform:translateY(-1px); }
.kpi { transition:all .15s; }

/* animasi geser ala iPhone + terasa lebih cepat */
@keyframes pgR0 { from { opacity:0; transform:translateX(38px); } to { opacity:1; transform:none; } }
@keyframes pgR1 { from { opacity:0; transform:translateX(38px); } to { opacity:1; transform:none; } }
@keyframes pgL0 { from { opacity:0; transform:translateX(-38px); } to { opacity:1; transform:none; } }
@keyframes pgL1 { from { opacity:0; transform:translateX(-38px); } to { opacity:1; transform:none; } }
[data-testid="stMainBlockContainer"] { overflow-x:clip; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > *:not([class*="st-key-botnav"]) {
  animation-duration:.42s; animation-timing-function:cubic-bezier(.22,1,.36,1); animation-fill-mode:backwards; }
[data-stale="true"] { opacity:1 !important; transition:none !important; }
[data-testid="stStatusWidget"] { display:none !important; }
[data-testid="stElementContainer"]:has(style) { display:none; }
@media (prefers-reduced-motion:reduce) { * { animation:none !important; transition:none !important; } }

/* tombol / daftar lampiran */
a.lnkbtn { display:flex; align-items:center; justify-content:center; gap:6px; min-height:42px; border-radius:14px; font-weight:600;
  background:var(--a1); color:#fff !important; text-decoration:none !important; border:1.5px solid var(--a1); }
a.lnkbtn:hover { filter:brightness(1.08); } a.lnkbtn .ico { margin:0; }
a.lnkrow { display:flex; align-items:center; gap:8px; padding:10px 12px; border-radius:12px; background:#F1F4FB; color:#334155 !important;
  text-decoration:none !important; font-weight:500; margin-bottom:6px; word-break:break-all; }
a.lnkrow:hover { background:#EEF1FF; color:var(--a1) !important; } a.lnkrow .ico { margin:0; flex:none; }

/* menu bawah: hanya di HP */
.st-key-botnav { display:none; }
@media (max-width:768px) {
  html { font-size:17px; }
  .st-key-kpirow [data-testid="stHorizontalBlock"] { flex-wrap:wrap !important; gap:.6rem !important; }
  .st-key-kpirow [data-testid="stColumn"] { flex:1 1 calc(50% - .6rem) !important; min-width:calc(50% - .6rem) !important; width:auto !important; }
  .stButton > button, .stLinkButton > a, a.lnkbtn { min-height:48px; }
  [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display:none !important; }
  .block-container { padding:.6rem .6rem 11rem !important; }
  .hero { padding:18px 18px; } .hero h1 { font-size:1.4rem !important; }
  .st-key-botnav { display:block; position:fixed; left:14px; right:14px; bottom:calc(60px + env(safe-area-inset-bottom));
    z-index:999; --n:5; --i:0; padding:6px; border-radius:999px;
    background:rgba(255,255,255,.62); -webkit-backdrop-filter:blur(26px) saturate(190%); backdrop-filter:blur(26px) saturate(190%);
    border:1px solid rgba(255,255,255,.9);
    box-shadow:0 12px 34px -10px rgba(30,41,90,.38), inset 0 1px 0 rgba(255,255,255,.9); }
  .st-key-botnav::before { content:""; position:absolute; top:6px; bottom:6px; border-radius:999px;
    width:calc((100% - 12px) / var(--n));
    left:calc(6px + var(--i) * ((100% - 12px) / var(--n)));
    background:rgba(99,102,241,.16);
    transition:left .5s cubic-bezier(.34,1.5,.64,1), transform .25s cubic-bezier(.34,1.5,.64,1), background .25s; }
  .st-key-botnav:has(button:active)::before { transform:scale(1.16,1.14); background:rgba(99,102,241,.28); }
  .st-key-botnav > * { position:relative; z-index:1; }
  .st-key-botnav button { transition:color .25s, transform .2s cubic-bezier(.34,1.5,.64,1); }
  .st-key-botnav button:active { transform:scale(.88); }
  .st-key-botnav [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:0 !important; }
  .st-key-botnav [data-testid="stColumn"] { min-width:0 !important; flex:1 1 0 !important; width:auto !important; }
  .st-key-botnav button { border:0 !important; background:transparent !important; color:var(--mu) !important;
    min-height:58px; padding:4px 0 !important; border-radius:999px; box-shadow:none !important; }
  .st-key-botnav button p { display:flex; flex-direction:column; align-items:center; gap:2px; font-size:.68rem;
    font-weight:600; margin:0; line-height:1.1; }
  .st-key-botnav [data-testid="stIconMaterial"] { font-size:1.75rem !important; }
  .st-key-botnav button[kind="primary"], .st-key-botnav button[data-testid="stBaseButton-primary"] {
    background:transparent !important; color:var(--a1) !important; }
  /* baris tombol tetap rapi di HP */
  [class*="st-key-act_"] [data-testid="stHorizontalBlock"] { flex-wrap:wrap !important; gap:.5rem !important; }
  [class*="st-key-row_"] [data-testid="stHorizontalBlock"], .st-key-filt_row [data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:.5rem !important; }
  [class*="st-key-act_"] [data-testid="stColumn"], [class*="st-key-row_"] [data-testid="stColumn"], .st-key-filt_row [data-testid="stColumn"] { min-width:0 !important; flex:1 1 0 !important; width:auto !important; }
  [class*="st-key-act_"] [data-testid="stColumn"]:first-child { flex:1 1 100% !important; }
}
</style>
""", unsafe_allow_html=True)

TONES = {"Draft": "gray", "Scheduled": "blue", "Posted": "green", "Pending Approval": "amber",
         "Approved": "green", "Rejected": "red", "Menunggu Review": "amber", "Disetujui": "green",
         "Ditolak": "red", "PAS": "violet", "PTD": "blue"}


_ICONS = {
    "app": '<rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1"/>',
    "cal": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "clip": '<path d="M21.4 11.1 12.2 20.3a5.5 5.5 0 0 1-7.8-7.8l9.2-9.2a3.7 3.7 0 0 1 5.2 5.2l-9.2 9.2a1.8 1.8 0 0 1-2.6-2.6l8.5-8.5"/>',
    "alert": '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
}


def ico(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">{_ICONS[name]}</svg>'


def esc(x) -> str:
    return html.escape(str(x))


def badge(text: str) -> str:
    return f'<span class="badge {TONES.get(text, "gray")}">{esc(text)}</span>'


def kpis(items: list[tuple]) -> None:
    cells = ""
    for it in items:
        tile = f'<i class="kt">{ico(it[2])}</i>' if len(it) > 2 else ""
        cells += f'<div class="kpi">{tile}<div><b>{it[1]}</b><span>{esc(it[0])}</span></div></div>'
    st.markdown(f'<div class="kpis">{cells}</div>', unsafe_allow_html=True)


def flash(msg: str) -> None:
    st.session_state["flash"] = msg


# ───────────────────────── Lapisan data (Google Sheets) ─────────────────────────
@st.cache_resource(show_spinner=False)
def get_spreadsheet():
    creds = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=SCOPE)
    return gspread.authorize(creds).open(SHEET_NAME)


@st.cache_resource(show_spinner=False)
def get_ws(name: str):
    ss = get_spreadsheet()
    if name == "main":
        return ss.sheet1
    try:
        return ss.worksheet(name)
    except gspread.WorksheetNotFound:
        ws = ss.add_worksheet(title=name, rows=200, cols=12)
        ws.append_row(REQUEST_COLS)
        return ws


def fetch(name: str) -> list[dict]:
    # numericise_ignore: ID & nomor tidak berubah jadi angka
    return get_ws(name).get_all_records(numericise_ignore=["all"])


@st.cache_data(ttl=120, show_spinner=False)
def build_df(ws_name: str, cols: tuple) -> pd.DataFrame:
    """Baca sheet + rapikan data. Di-cache 2 menit & dibersihkan otomatis setiap ada simpan/ubah/hapus,
    sehingga pindah halaman tidak memanggil Google Sheets lagi."""
    df = pd.DataFrame(fetch(ws_name))
    for c in cols:
        if c not in df:
            df[c] = ""
    df = df[list(cols)].fillna("").astype(str)
    df["Tipe Konten"] = df["Tipe Konten"].map(lambda t: [x.strip() for x in t.split(",") if x.strip()])
    if "Jadwal Upload" in df:
        df["Kategori"] = df["Kategori"].replace("", "PAS")
        df["Status"] = df["Status"].replace("", "Draft")
        df["Approval"] = df["Approval"].replace("", "Pending Approval")
        df["Approved By"] = df["Approved By"].replace("", "-")
        df["_dt"] = pd.to_datetime(df["Jadwal Upload"], format=DT_FMT, errors="coerce")
    return df


class Table:
    """Operasi per-baris (tidak menimpa seluruh sheet -> aman untuk banyak user)."""

    def __init__(self, ws_name: str, cols: list[str]):
        self.ws_name, self.cols = ws_name, cols

    def load(self) -> pd.DataFrame:
        return build_df(self.ws_name, tuple(self.cols))

    @staticmethod
    def _ser(v) -> str:
        return ", ".join(v) if isinstance(v, list) else str(v)

    def _header(self, ws, keys) -> list[str]:
        header = ws.row_values(1)
        for k in keys:
            if k not in header:
                header.append(k)
                ws.update_cell(1, len(header), k)
        return header

    def _row_no(self, ws, rid: str) -> int:
        ids = ws.col_values(1)
        if rid not in ids:
            raise KeyError("Data tidak ditemukan (mungkin sudah dihapus pengguna lain). Silakan refresh.")
        return ids.index(rid) + 1

    def add(self, rec: dict) -> None:
        ws = get_ws(self.ws_name)
        header = self._header(ws, rec.keys())
        ws.append_row([self._ser(rec.get(h, "")) for h in header], value_input_option="RAW")
        build_df.clear()

    def update(self, rid: str, changes: dict) -> None:
        ws = get_ws(self.ws_name)
        header = self._header(ws, changes.keys())
        r = self._row_no(ws, rid)
        ws.batch_update(
            [{"range": gspread.utils.rowcol_to_a1(r, header.index(k) + 1), "values": [[self._ser(v)]]}
             for k, v in changes.items()],
            value_input_option="RAW",
        )
        build_df.clear()

    def delete(self, rid: str) -> None:
        ws = get_ws(self.ws_name)
        ws.delete_rows(self._row_no(ws, rid))
        build_df.clear()


CONTENT = Table("main", CONTENT_COLS)
REQUESTS = Table(REQUEST_SHEET, REQUEST_COLS)


def safe(action, ok: str | None = None) -> bool:
    """Jalankan operasi tulis; tampilkan error jelas (tidak diam-diam)."""
    try:
        action()
        if ok:
            flash(ok)
        return True
    except Exception as e:  # noqa: BLE001
        st.error(f"Gagal menyimpan: {e}")
        return False


def load_or_stop(table: Table) -> pd.DataFrame:
    try:
        return table.load()
    except Exception as e:  # noqa: BLE001
        st.error(f"Tidak bisa membaca Google Sheets: {e}")
        if st.button(":material/refresh: Coba lagi"):
            build_df.clear()
            st.rerun()
        st.stop()


# ───────────────────────── Util ─────────────────────────
def now_wib() -> datetime:
    return datetime.now(WIB).replace(tzinfo=None)


def new_id() -> str:
    return datetime.now(WIB).strftime("%Y%m%d%H%M%S%f")


def contacts() -> dict[str, str]:
    return {k: "".join(ch for ch in str(v) if ch.isdigit()) for k, v in st.secrets.get("contacts", {}).items()}


def wa_url(phone: str, msg: str) -> str:
    return f"https://api.whatsapp.com/send?phone={phone}&text={urllib.parse.quote(msg)}"


def countdown(dt) -> str:
    if pd.isna(dt):
        return "jadwal tidak valid"
    sec = (dt - now_wib()).total_seconds()
    if sec <= 0:
        return "Sudah lewat jadwal"
    return f"{int(sec // 3600)} jam {int(sec % 3600 // 60)} menit lagi"


def valid_url(u: str) -> bool:
    return u.startswith(("http://", "https://"))


# ───────────────────────── Lampiran: link apa pun ─────────────────────────
LINK_LABEL = "Link (Drive, Canva, YouTube, atau link apa pun; boleh lebih dari satu, pisahkan dengan baris baru)"
URL_RE = re.compile(r"https?://[^\s<>\"']+")


def links_of(text: str) -> list[str]:
    return URL_RE.findall(text or "")


def attachments(r: pd.Series, link_col: str) -> list[tuple[str, str]]:
    return [(urllib.parse.urlparse(u).netloc.replace("www.", "") or f"Link {i}", u)
            for i, u in enumerate(links_of(r[link_col]), 1)]


def attach_ui(host, r: pd.Series, link_col: str) -> None:
    """Satu link -> tombol 'Buka'. Lebih dari satu -> tombol 'Link (n)' berisi daftarnya."""
    items = attachments(r, link_col)
    if not items:
        return
    if len(items) == 1:
        host.markdown(f'<a class="lnkbtn" href="{esc(items[0][1])}" target="_blank" rel="noopener noreferrer">'
                      f'{ico("clip")}Buka</a>', unsafe_allow_html=True)
        return
    with host.popover(f":material/attach_file: Link ({len(items)})", use_container_width=True):
        st.markdown("".join(f'<a class="lnkrow" href="{esc(u)}" target="_blank" rel="noopener noreferrer">'
                            f'{ico("clip")}{esc(n)}</a>' for n, u in items), unsafe_allow_html=True)


def fmt_dt(dt, raw: str) -> str:
    return dt.strftime("%d %b %Y · %H:%M") if pd.notna(dt) else raw


def for_category(df: pd.DataFrame, kat: str) -> pd.DataFrame:
    return df[df["Kategori"] == kat]


def sorted_desc(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values("_dt", ascending=False, na_position="last")


# ───────────────────────── Login ─────────────────────────
def login_page() -> None:
    _, mid, _ = st.columns([1, 1.6, 1])
    with mid:
        st.markdown('<div class="hero"><h1>Sosmed Planner</h1><p>Jadwal, approval & reminder konten PAS & PTD</p></div>',
                    unsafe_allow_html=True)
        with st.container(border=True):
            users = dict(st.secrets.get("users", {}))
            if not users:
                st.error("Daftar user belum diatur di secrets ([users]).")
                st.stop()
            users = {k.upper(): str(v) for k, v in users.items()}
            with st.form("form_login", border=False):
                name = st.text_input("Nama user", placeholder="Ketik nama user").strip().upper()
                pw = st.text_input("Password", type="password", placeholder="Ketik password")
                go = st.form_submit_button(":material/login: Masuk", type="primary", use_container_width=True)
            if go:
                # selalu bandingkan, supaya tidak terlihat nama user mana yang ada
                expected = users.get(name, "\x00")
                ok = hmac.compare_digest(pw.encode(), expected.encode()) and name in users
                if ok:
                    st.session_state.update(logged_in=True, user=name)
                    st.rerun()
                st.error("Nama user atau password salah.")
    st.stop()


if not st.session_state.get("logged_in"):
    login_page()

USER = st.session_state["user"]
ME = ACCESS.get(USER)
if not ME:  # user ada di secrets tapi belum diberi akses -> tolak
    st.error("Akses akun ini belum diatur. Hubungi admin.")
    st.stop()
MY_CATS = ME["cats"]
if msg := st.session_state.pop("flash", None):
    st.toast(msg, icon=":material/check_circle:")


# ───────────────────────── Komponen konten ─────────────────────────
@st.dialog("Edit Konten", width="large")
def edit_dialog(rid: str) -> None:
    df = CONTENT.load()
    hit = df[df["ID"] == rid]
    if hit.empty:
        st.warning("Konten tidak ditemukan.")
        return
    r = hit.iloc[0]
    dt = r["_dt"] if pd.notna(r["_dt"]) else now_wib()
    with st.form("form_edit"):
        kat = st.selectbox("Kategori", CATEGORIES, index=CATEGORIES.index(r["Kategori"]) if r["Kategori"] in CATEGORIES else 0)
        judul = st.text_input("Judul / Tema", r["Judul Konten"])
        c1, c2 = st.columns(2)
        plat = c1.selectbox("Platform", PLATFORMS, disabled=True, index=PLATFORMS.index(r["Platform"]) if r["Platform"] in PLATFORMS else 0)
        tipe = c1.multiselect("Tipe Konten", TIPE, default=[t for t in r["Tipe Konten"] if t in TIPE])
        tgl = c2.date_input("Tanggal Upload", dt.date())
        jam = c2.time_input("Jam Upload", dt.time())
        link = st.text_area(LINK_LABEL, r["Link Google Drive"], height=90)
        stat = st.selectbox("Status", STATUSES, index=STATUSES.index(r["Status"]) if r["Status"] in STATUSES else 0)
        cat = st.text_area("Catatan / Copywriting", r["Catatan"], height=150)
        s, b = st.columns(2)
        if b.form_submit_button("Batal", use_container_width=True):
            st.rerun()
        if s.form_submit_button(":material/save: Simpan", type="primary", use_container_width=True):
            if not judul.strip():
                st.warning("Judul tidak boleh kosong.")
            elif not links_of(link):
                st.warning("Isi minimal satu link (diawali https://).")
            elif safe(lambda: CONTENT.update(rid, {
                "Kategori": kat, "Judul Konten": judul.strip(), "Platform": plat, "Tipe Konten": tipe,
                "Jadwal Upload": datetime.combine(tgl, jam).strftime(DT_FMT),
                "Link Google Drive": "\n".join(links_of(link)), "Status": stat, "Catatan": cat}), "Konten diperbarui"):
                st.rerun()


def on_status_change(rid: str, key: str) -> None:
    safe(lambda: CONTENT.update(rid, {"Status": st.session_state[key]}), "Status diperbarui")


def content_card(r: pd.Series) -> None:
    rid = r["ID"]
    with st.container(border=True):
        tipe = ", ".join(r["Tipe Konten"]) or "-"
        by = ""
        if r["Approval"] == "Approved" and r["Approved By"] != "-":
            by = f'<span class="chip">{ico("check")}Disetujui {esc(r["Approved By"])}</span>'
        st.markdown(
            f'<div class="ct"><i class="tile">{ico("app")}</i><div>'
            f'<div class="c-title">{esc(r["Judul Konten"])}</div>'
            f'{badge(r["Kategori"])}{badge(r["Status"])}{badge(r["Approval"])}</div></div>'
            f'<div class="chips"><span class="chip">{ico("cal")}{esc(fmt_dt(r["_dt"], r["Jadwal Upload"]))}</span>'
            f'<span class="chip">{esc(r["Platform"])} · {esc(tipe)}</span>{by}</div>',
            unsafe_allow_html=True)
        a, b, c, d = st.container(key=f"act_{rid}").columns([2, 1, 1, 1])
        skey = f"status_{rid}_{r['Status']}"
        a.selectbox("Status", STATUSES, index=STATUSES.index(r["Status"]) if r["Status"] in STATUSES else 0,
                    key=skey, on_change=on_status_change, args=(rid, skey), label_visibility="collapsed")
        attach_ui(b, r, "Link Google Drive")
        if c.button(":material/edit: Edit", key=f"edit_{rid}", use_container_width=True):
            edit_dialog(rid)
        with d.popover(":material/delete: Hapus", use_container_width=True):
            st.caption("Hapus konten ini?")
            if st.button("Ya, hapus", key=f"del_{rid}", type="primary"):
                if safe(lambda: CONTENT.delete(rid), "Konten dihapus"):
                    st.rerun()
        if r["Catatan"]:
            with st.expander(":material/description: Catatan / Copywriting"):
                st.code(r["Catatan"], language=None, wrap_lines=True)  # ada tombol salin


BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def tgl_id() -> str:
    d = now_wib()
    return f"{HARI[d.weekday()]}, {d.day} {BULAN[d.month - 1]} {d.year}"


def header(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="hero"><h1>{esc(title)}</h1><p>{esc(sub)}</p><span class="dchip">{tgl_id()}</span></div>',
                unsafe_allow_html=True)


def refresh_button(key: str) -> None:
    if st.button(":material/refresh: Refresh data", key=key):
        build_df.clear()
        st.rerun()


# ───────────────────────── Halaman ─────────────────────────
def page_list(kat: str) -> None:
    header(f"Konten {kat}", f"Halo {USER.title()}! Kelola jadwal & status konten {kat}.")
    df = for_category(load_or_stop(CONTENT), kat)
    kpis([("Total", len(df), "list"), ("Draft", (df.Status == "Draft").sum(), "cal"),
          ("Terjadwal", (df.Status == "Scheduled").sum(), "clock"), ("Posted", (df.Status == "Posted").sum(), "check")])
    if df.empty:
        st.info("Belum ada konten. Tambahkan lewat menu **Tambah Konten**.")
        return
    c1, c2 = st.container(key="filt_row").columns([3, 2])
    q = c1.text_input("Cari judul", placeholder="Cari judul konten…", label_visibility="collapsed", key=f"q_{kat}")
    with c2.popover(":material/tune: Filter", use_container_width=True):
        fs = st.selectbox("Status", ["Semua"] + STATUSES, key=f"fs_{kat}")
        fa = st.selectbox("Approval", ["Semua", "Pending Approval", "Approved", "Rejected"], key=f"fa_{kat}")
        fp = st.selectbox("Jenis konten", ["Semua"] + TIPE, key=f"fp_{kat}")
        ft = st.date_input("Tanggal", value=None, key=f"ft_{kat}")
    active = [f"{n}: {v}" for n, v in (("Status", fs), ("Approval", fa), ("Jenis", fp)) if v != "Semua"]
    if ft:
        active.append(f"Tanggal: {ft:%d %b %Y}")
    if active:
        a1, a2 = st.columns([4, 1])
        a1.caption(":material/filter_alt: Filter aktif — " + " · ".join(active))
        a2.button(":material/close: Reset", key=f"rst_{kat}", on_click=reset_filters, args=(kat,))
    if q:
        df = df[df["Judul Konten"].str.contains(q, case=False, na=False)]
    if fs != "Semua":
        df = df[df["Status"] == fs]
    if fa != "Semua":
        df = df[df["Approval"] == fa]
    if fp != "Semua":
        df = df[df["Tipe Konten"].map(lambda lst: fp in lst)]
    if ft:
        df = df[df["_dt"].dt.date == ft]
    if df.empty:
        st.warning("Tidak ada konten yang cocok dengan filter.")
    for _, r in sorted_desc(df).iterrows():
        content_card(r)
    refresh_button(f"ref_{kat}")


def page_add() -> None:
    header("Tambah Konten", "Jadwalkan konten baru lalu ajukan untuk approval.")
    with st.form("form_add", clear_on_submit=True):
        kat = st.selectbox("Kategori", MY_CATS, disabled=len(MY_CATS) == 1)
        judul = st.text_input("Judul / Tema Konten")
        c1, c2 = st.columns(2)
        plat = c1.selectbox("Platform", PLATFORMS, disabled=True)
        tipe = c1.multiselect("Tipe Konten", TIPE)
        tgl = c2.date_input("Tanggal Upload", now_wib().date())
        jam = c2.time_input("Jam Upload", time(10, 0))
        link = st.text_area(LINK_LABEL, height=90)
        stat = st.selectbox("Status Awal", ["Draft", "Scheduled"], help="Semua konten baru otomatis menunggu approval.")
        cat = st.text_area("Catatan / Copywriting", height=140)
        if st.form_submit_button(":material/save: Simpan Jadwal", type="primary", use_container_width=True):
            if not (judul.strip() and tipe and links_of(link)):
                st.warning("Isi judul, pilih minimal satu tipe, dan isi minimal satu link (diawali https://).")
            else:
                rec = {"ID": new_id(), "Kategori": kat, "Judul Konten": judul.strip(), "Platform": plat,
                       "Tipe Konten": tipe, "Jadwal Upload": datetime.combine(tgl, jam).strftime(DT_FMT),
                       "Link Google Drive": "\n".join(links_of(link)), "Status": stat,
                       "Approval": "Pending Approval", "Approved By": "-", "Catatan": cat}
                if safe(lambda: CONTENT.add(rec)):
                    st.success(f"Tersimpan! Konten **{kat}** menunggu approval.")


def wa_box(r: pd.Series, kat: str, key: str) -> None:
    book = contacts()
    if not book:
        st.caption("Kontak WhatsApp belum diatur di secrets ([contacts]).")
        return
    to = st.selectbox("Kirim ke", list(book), key=f"to_{key}")
    phone = st.text_input("Nomor WhatsApp (62…)", book[to], key=f"ph_{key}")
    msg = (f"Halo *{to}*, mohon approval konten sosmed [{kat}]:\n\n📌 *{r['Judul Konten']}*\n"
           f"📱 {r['Platform']} ({', '.join(r['Tipe Konten'])})\n🕒 {r['Jadwal Upload']} WIB ({countdown(r['_dt'])})\n"
           f"🔗 {(links_of(r['Link Google Drive']) or ['(lampiran ada di aplikasi)'])[0]}\n\nTerima kasih!")
    st.link_button(":material/chat: Kirim via WhatsApp", wa_url(phone, msg), use_container_width=True)


def page_approval(kat: str) -> None:
    header(f"Approval {kat}", f"Login sebagai {USER.title()} · periksa aset lalu setujui atau tolak.")
    df = for_category(load_or_stop(CONTENT), kat)
    pending = df[df["Approval"] == "Pending Approval"]
    ft = st.date_input("Filter tanggal jadwal", value=None, key=f"fa_{kat}")
    if ft:
        pending = pending[pending["_dt"].dt.date == ft]
    st.subheader(f":material/hourglass_top: Menunggu persetujuan ({len(pending)})")
    if pending.empty:
        st.success("Tidak ada konten yang menunggu approval.")
    for _, r in sorted_desc(pending).iterrows():
        rid = r["ID"]
        with st.container(border=True):
            st.markdown(
                f'<div class="c-title">{esc(r["Judul Konten"])}</div>{badge(r["Status"])}'
                f'<div class="c-sub">{ico("app")}{esc(r["Platform"])} · {esc(", ".join(r["Tipe Konten"]) or "-")}<br>'
                f'{ico("cal")}{esc(fmt_dt(r["_dt"], r["Jadwal Upload"]))}</div>', unsafe_allow_html=True)
            if r["Catatan"]:
                with st.expander(":material/description: Catatan"):
                    st.code(r["Catatan"], language=None, wrap_lines=True)
            a, b, c = st.container(key=f"row_{rid}").columns(3)
            attach_ui(a, r, "Link Google Drive")
            if b.button(":material/task_alt: Setujui", key=f"ok_{rid}", type="primary", use_container_width=True):
                if safe(lambda: CONTENT.update(rid, {"Approval": "Approved", "Approved By": USER}), f"Disetujui oleh {USER}"):
                    st.rerun()
            if c.button(":material/cancel: Tolak", key=f"no_{rid}", use_container_width=True):
                if safe(lambda: CONTENT.update(rid, {"Approval": "Rejected", "Approved By": f"Rejected by {USER}"}), "Konten ditolak"):
                    st.rerun()
            with st.expander(":material/chat: Reminder WhatsApp"):
                wa_box(r, kat, f"app_{rid}")
    st.subheader(":material/history: Riwayat approval")
    hist = sorted_desc(df)[["Judul Konten", "Platform", "Jadwal Upload", "Approval", "Approved By"]]
    st.dataframe(hist, use_container_width=True, hide_index=True)


def page_request() -> None:
    header("Request Konten", "Ajukan ide konten baru tanpa masuk ke jadwal utama.")
    tab_new, tab_list = st.tabs([":material/add_circle: Buat Request", ":material/list_alt: Rekapan"])
    with tab_new:
        with st.form("form_req", clear_on_submit=True):
            kat = st.selectbox("Kategori", MY_CATS, disabled=len(MY_CATS) == 1)
            judul = st.text_input("Judul / Topik Usulan")
            c1, c2 = st.columns(2)
            plat = c1.selectbox("Platform", PLATFORMS, disabled=True)
            tipe = c2.multiselect("Format Konten", TIPE)
            link = st.text_area("Link referensi (opsional; link apa pun, boleh lebih dari satu)", height=80)
            cat = st.text_area("Penjelasan detail ide", height=120)
            if st.form_submit_button(":material/send: Kirim Usulan", type="primary", use_container_width=True):
                if not (judul.strip() and tipe):
                    st.warning("Isi judul dan pilih minimal satu format.")
                else:
                    rec = {"ID": new_id(), "Kategori": kat, "Judul Request": judul.strip(), "Platform": plat,
                           "Tipe Konten": tipe, "Pengaju": USER, "Link Referensi": "\n".join(links_of(link)) or "-",
                           "Status Request": "Menunggu Review", "Catatan": cat}
                    if safe(lambda: REQUESTS.add(rec), "Usulan terkirim"):
                        st.rerun()
    with tab_list:
        df = scoped(load_or_stop(REQUESTS))
        fk = st.selectbox("Kategori", ["Semua"] + MY_CATS, key="fk_req")
        if fk != "Semua":
            df = df[df["Kategori"] == fk]
        if df.empty:
            st.info("Belum ada request.")
        for _, r in df.iloc[::-1].iterrows():
            rid = r["ID"]
            with st.container(border=True):
                st.markdown(
                    f'<div class="c-title">{esc(r["Judul Request"])}</div>{badge(r["Kategori"])}{badge(r["Status Request"])}'
                    f'<div class="c-sub">{ico("app")}{esc(r["Platform"])} · {esc(", ".join(r["Tipe Konten"]) or "-")} · oleh <b>{esc(r["Pengaju"])}</b></div>',
                    unsafe_allow_html=True)
                if r["Catatan"]:
                    st.caption(r["Catatan"])
                a, b, c = st.container(key=f"act_r_{rid}").columns([2, 1, 1])
                if USER in REVIEWERS:
                    skey = f"rs_{rid}_{r['Status Request']}"
                    idx = REQ_STATUSES.index(r["Status Request"]) if r["Status Request"] in REQ_STATUSES else 0
                    a.selectbox("Status", REQ_STATUSES, index=idx, key=skey, label_visibility="collapsed",
                                on_change=lambda i=rid, k=skey: safe(lambda: REQUESTS.update(i, {"Status Request": st.session_state[k]}), "Status request diperbarui"))
                attach_ui(b, r, "Link Referensi")
                if USER in REVIEWERS or r["Pengaju"] == USER:
                    with c.popover(":material/delete:", use_container_width=True):
                        if st.button("Ya, hapus", key=f"dr_{rid}", type="primary"):
                            if safe(lambda: REQUESTS.delete(rid), "Request dihapus"):
                                st.rerun()


def page_notif() -> None:
    header("Notifikasi & Riwayat", "Pantau konten yang akan tayang dalam 2 jam ke depan.")
    df = scoped(load_or_stop(CONTENT))
    tab_n, tab_h = st.tabs([":material/notifications_active: Mendesak (≤ 2 jam)", ":material/history: Riwayat lengkap"])
    with tab_n:
        sch = df[(df["Status"] == "Scheduled") & (df["Approval"] == "Approved")].dropna(subset=["_dt"])
        mins = (sch["_dt"] - now_wib()).dt.total_seconds() / 60
        urgent = sch[(mins <= 120) & (mins >= -720)].sort_values("_dt")
        if urgent.empty:
            st.success("Tidak ada konten approved yang mendekati jadwal upload.")
        for _, r in urgent.iterrows():
            with st.container(border=True):
                st.markdown(
                    f'<div class="c-title">{ico("alert")} [{esc(r["Kategori"])}] {esc(r["Judul Konten"])}</div>'
                    f'<div class="c-sub">{ico("app")}{esc(r["Platform"])} · {esc(", ".join(r["Tipe Konten"]))}<br>'
                    f'{ico("cal")}{esc(r["Jadwal Upload"])} WIB · {countdown(r["_dt"])}</div>', unsafe_allow_html=True)
                attach_ui(st, r, "Link Google Drive")
    with tab_h:
        ft = st.date_input("Filter tanggal", value=None, key="fh")
        h = df[df["_dt"].dt.date == ft] if ft else df
        kpis([("Total", len(h)), ("Posted", (h.Status == "Posted").sum()),
              ("Terjadwal", (h.Status == "Scheduled").sum()), ("Draft", (h.Status == "Draft").sum())])
        show = sorted_desc(h).copy()
        show["Tipe Konten"] = show["Tipe Konten"].map(", ".join)
        st.dataframe(show.drop(columns=["ID", "Link Google Drive", "_dt"]), use_container_width=True, hide_index=True)


def page_wa() -> None:
    header("WhatsApp Reminder", "Ingatkan tim untuk konten berstatus Scheduled.")
    df = load_or_stop(CONTENT)
    sch = sorted_desc(df[df["Status"] == "Scheduled"])
    if sch.empty:
        st.info("Tidak ada konten berstatus Scheduled.")
        return
    labels = {r["ID"]: f"[{r['Kategori']}] {r['Judul Konten']} · {r['Jadwal Upload']}" for _, r in sch.iterrows()}
    rid = st.selectbox("Konten", list(labels), format_func=labels.get)
    r = sch[sch["ID"] == rid].iloc[0]
    with st.container(border=True):
        wa_box(r, r["Kategori"], "remind")


# ───────────────────────── Dashboard ─────────────────────────
CAT_LIST = {"PAS": M_PAS, "PTD": M_PTD}
CAT_APP = {"PAS": M_APP_PAS, "PTD": M_APP_PTD}


def scoped(df: pd.DataFrame) -> pd.DataFrame:
    """Batasi data hanya untuk kategori yang boleh diakses user ini."""
    return df[df["Kategori"].isin(MY_CATS)]


def reset_filters(kat: str) -> None:
    st.session_state.update({f"q_{kat}": "", f"fs_{kat}": "Semua", f"fa_{kat}": "Semua",
                             f"fp_{kat}": "Semua", f"ft_{kat}": None})


def open_list(kat: str, **flt) -> None:
    reset_filters(kat)
    st.session_state.update({f"{k}_{kat}": v for k, v in flt.items()})
    st.session_state["nav"], st.session_state["sub_Konten"] = "Konten", CAT_LIST[kat]


def open_approval(kat: str) -> None:
    st.session_state["nav"], st.session_state["sub_Approval"] = "Approval", CAT_APP[kat]


def best_cat(df: pd.DataFrame, mask) -> str:
    """Kategori dengan data terbanyak untuk filter tertentu (agar klik langsung ke yang ada isinya)."""
    return max(MY_CATS, key=lambda c: int((mask & (df["Kategori"] == c)).sum()))


def kpi_card(col, label: str, value, icon: str, key: str, fn, args=(), kwargs=None) -> None:
    box = col.container(key=f"kpi_{key}")
    box.markdown(f'<div class="kpi"><i class="kt">{ico(icon)}</i><div><b>{value}</b><span>{esc(label)}</span></div></div>',
                 unsafe_allow_html=True)
    box.button("Buka", key=f"kpib_{key}", on_click=fn, args=args, kwargs=kwargs or {})


def bars(counts: dict) -> str:
    total = max(sum(counts.values()), 1)
    return "".join(
        f'<div class="br"><div class="brh"><span>{esc(k)}</span><b>{v}</b></div>'
        f'<div class="trk"><i style="width:{v / total * 100:.0f}%"></i></div></div>' for k, v in counts.items())


def page_dashboard() -> None:
    suffix = f" {MY_CATS[0]}" if len(MY_CATS) == 1 else ""
    header(f"Dashboard{suffix}", f"Halo {USER.title()}, ini ringkasan konten{suffix or ' tim'} hari ini. Klik kartu untuk membukanya.")
    df = scoped(load_or_stop(CONTENT))
    now = now_wib()
    everything = pd.Series(True, index=df.index)
    pend = df["Approval"] == "Pending Approval"
    sched, posted = df["Status"] == "Scheduled", df["Status"] == "Posted"

    row = st.container(key="kpirow").columns(4)
    kpi_card(row[0], "Total konten", len(df), "list", "total", open_list, (best_cat(df, everything),))
    kc = best_cat(df, pend)  # menunggu approval -> halaman approval (kalau punya akses), kalau tidak -> daftar terfilter
    if CAT_APP[kc] in ME["menus"]:
        kpi_card(row[1], "Menunggu approval", int(pend.sum()), "clock", "pending", open_approval, (kc,))
    else:
        kpi_card(row[1], "Menunggu approval", int(pend.sum()), "clock", "pending", open_list, (kc,), {"fa": "Pending Approval"})
    kc = best_cat(df, sched)
    kpi_card(row[2], "Terjadwal", int(sched.sum()), "cal", "sched", open_list, (kc,), {"fs": "Scheduled"})
    kc = best_cat(df, posted)
    kpi_card(row[3], "Sudah posted", int(posted.sum()), "check", "posted", open_list, (kc,), {"fs": "Posted"})

    overdue = int((sched & (df["_dt"] < now)).sum())
    if overdue:
        st.warning(f"{overdue} konten berstatus Scheduled sudah lewat jadwal dan belum diubah ke Posted.")

    left, right = st.columns([3, 2])
    with left:
        with st.container(border=True):
            st.markdown("**Jadwal 14 hari ke depan**")
            days = pd.date_range(now.date(), periods=14)
            ok = df.dropna(subset=["_dt"]).copy()
            ok["tgl"] = ok["_dt"].dt.normalize()
            cnt = ok.groupby(["tgl", "Kategori"]).size().unstack(fill_value=0).reindex(days, fill_value=0)
            for k in CATEGORIES:
                if k not in cnt:
                    cnt[k] = 0
            if int(cnt[CATEGORIES].to_numpy().sum()) == 0:
                st.caption("Belum ada konten yang dijadwalkan dalam 14 hari ke depan.")
            else:
                st.bar_chart(cnt[MY_CATS], color=["#6366F1", "#C4B5FD"][:len(MY_CATS)], height=230)
        with st.container(border=True):
            st.markdown("**Jadwal terdekat**")
            nxt = df[(df["Status"] != "Posted") & (df["_dt"] >= now)].sort_values("_dt").head(5)
            if nxt.empty:
                st.caption("Belum ada jadwal mendatang.")
            rows = "".join(
                f'<div class="up"><div class="dt"><b>{r["_dt"].day}</b><span>{BULAN[r["_dt"].month - 1]}</span></div>'
                f'<div class="grow"><div class="c-title" style="margin:0">{esc(r["Judul Konten"])}</div>'
                f'<div class="c-sub" style="margin:0">{esc(", ".join(r["Tipe Konten"]) or "-")} · {r["_dt"]:%H:%M} · {esc(r["Kategori"])}</div></div>'
                f'{badge(r["Approval"])}</div>' for _, r in nxt.iterrows())
            st.markdown(rows, unsafe_allow_html=True)
    with right:
        with st.container(border=True):
            st.markdown("**Status konten**")
            st.markdown(bars({s_: int((df.Status == s_).sum()) for s_ in STATUSES}), unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("**Instagram · jenis konten**")
            st.markdown(bars({t: int(df["Tipe Konten"].map(lambda lst, t=t: t in lst).sum()) for t in TIPE}),
                        unsafe_allow_html=True)
        if len(MY_CATS) > 1:
            with st.container(border=True):
                st.markdown("**Per kategori**")
                st.markdown(bars({k: int((df.Kategori == k).sum()) for k in MY_CATS}), unsafe_allow_html=True)
    with st.container(border=True):
        st.caption(f":material/person: Masuk sebagai **{USER}**")
        if st.button(":material/logout: Keluar", key="logout_dash"):
            st.session_state.clear()
            st.rerun()


# ───────────────────────── Navigasi ─────────────────────────
GROUPS = [  # (nama, ikon, halaman di dalamnya)
    ("Dashboard", "dashboard", [M_DASH]),
    ("Konten", "list_alt", [M_PAS, M_PTD]),
    ("Tambah", "add_circle", [M_ADD, M_REQ]),
    ("Approval", "task_alt", [M_APP_PAS, M_APP_PTD]),
    ("Notif", "notifications", [M_NOTIF, M_WA]),
]
SUBLABEL = {
    M_DASH: "Dashboard", M_PAS: "PAS", M_PTD: "PTD", M_ADD: "Tambah Konten", M_REQ: "Request Konten",
    M_APP_PAS: "Approval PAS", M_APP_PTD: "Approval PTD", M_NOTIF: "Notifikasi & Riwayat", M_WA: "WhatsApp Reminder",
}
PAGES = {
    M_DASH: page_dashboard,
    M_PAS: lambda: page_list("PAS"), M_PTD: lambda: page_list("PTD"), M_ADD: page_add, M_REQ: page_request,
    M_APP_PAS: lambda: page_approval("PAS"), M_APP_PTD: lambda: page_approval("PTD"),
    M_NOTIF: page_notif, M_WA: page_wa,
}
allowed = set(ME["menus"])  # sesuai hak akses user
NAV = {g: [m for m in pages if m in allowed] for g, _, pages in GROUPS}
NAV = {g: pages for g, pages in NAV.items() if pages}
GICON = {g: icon for g, icon, _ in GROUPS}
GROUP_NAMES = list(NAV)
if st.session_state.get("nav") not in NAV:
    st.session_state["nav"] = GROUP_NAMES[0]


def glabel(g: str) -> str:
    return f":material/{GICON[g]}: {g}"


def go(g: str) -> None:
    st.session_state["nav"] = g


current = st.session_state["nav"]


def nav_button(host, g: str, prefix: str) -> None:
    host.button(glabel(g), key=f"{prefix}_{g}", type="primary" if g == current else "secondary",
                use_container_width=True, on_click=go, args=(g,))


with st.sidebar:  # desktop: menu samping
    st.markdown("### :material/calendar_month: Sosmed Planner")
    st.caption(f":material/person: Masuk sebagai **{USER}**")
    side = st.container(key="sidenav")
    for g in GROUP_NAMES:
        nav_button(side, g, "sn")
    st.divider()
    if st.button(":material/logout: Keluar", use_container_width=True):
        st.session_state.clear()
        st.rerun()

bottom = st.container(key="botnav")  # HP: menu bawah (disembunyikan di desktop lewat CSS)
for col, g in zip(bottom.columns(len(GROUP_NAMES)), GROUP_NAMES):
    nav_button(col, g, "bn")

pages = NAV[current]
if len(pages) > 1:  # grup berisi 2 halaman -> pilihan muncul di atas halaman
    st.session_state.setdefault(f"sub_{current}", pages[0])
    pick = st.segmented_control("Halaman", pages, key=f"sub_{current}",
                                format_func=SUBLABEL.get, label_visibility="collapsed")
    page = pick or pages[0]
else:
    page = pages[0]
# arah & nama animasi: ganti nama keyframes agar animasi mulai ulang hanya saat pindah halaman
gi = GROUP_NAMES.index(current)
pos = gi * 10 + pages.index(page)
last = st.session_state.get("_pos")
if last is None or pos != last:
    n = st.session_state.get("_anim_n", 0) + 1
    st.session_state.update(_pos=pos, _anim_n=n, _anim_name=f"pg{'L' if (last is not None and pos < last) else 'R'}{n % 2}")
st.markdown(
    "<style>[data-testid='stMainBlockContainer'] > [data-testid='stVerticalBlock'] > *:not([class*='st-key-botnav'])"
    f"{{animation-name:{st.session_state['_anim_name']}}}"
    f".st-key-botnav{{--n:{len(GROUP_NAMES)};--i:{gi}}}.st-key-sidenav{{--i:{gi}}}</style>",
    unsafe_allow_html=True)
PAGES[page]()
