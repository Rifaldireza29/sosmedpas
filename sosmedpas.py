"""Social Media Content Planner & Scheduler (PAS & PTD) - versi rapi & responsif."""
from __future__ import annotations

import hmac
import html
import urllib.parse
from datetime import datetime, time, timedelta, timezone

import gspread
import pandas as pd
import streamlit as st
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="Sosmed Planner · PAS & PTD", page_icon=":material/calendar_month:", layout="wide")

# ───────────────────────── Konfigurasi ─────────────────────────
SHEET_NAME = "Content Database Sosmed"
REQUEST_SHEET = "Request Konten"
SCOPE = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
WIB = timezone(timedelta(hours=7))
DT_FMT = "%Y-%m-%d %H:%M"

CATEGORIES = ["PAS", "PTD"]
PLATFORMS = ["Instagram", "TikTok", "YouTube", "Facebook"]
TIPE = ["IG Feed", "IG Story", "IG Reel", "Carousel", "Video Short", "Lainnya"]
STATUSES = ["Draft", "Scheduled", "Posted"]
REQ_STATUSES = ["Menunggu Review", "Disetujui", "Ditolak"]

CONTENT_COLS = ["ID", "Kategori", "Judul Konten", "Platform", "Tipe Konten", "Jadwal Upload",
                "Link Google Drive", "Status", "Approval", "Approved By", "Catatan"]
REQUEST_COLS = ["ID", "Kategori", "Judul Request", "Platform", "Tipe Konten", "Pengaju",
                "Link Referensi", "Status Request", "Catatan"]

# Hak akses menu per user (tidak sensitif, boleh di kode)
M_PAS, M_PTD, M_ADD, M_REQ = ":material/list_alt: Konten PAS", ":material/list_alt: Konten PTD", ":material/add_circle: Tambah Konten", ":material/inbox: Request Konten"
M_APP_PAS, M_APP_PTD, M_NOTIF, M_WA = ":material/task_alt: Approval PAS", ":material/task_alt: Approval PTD", ":material/notifications: Notifikasi & Riwayat", ":material/chat: WhatsApp Reminder"
FULL = [M_PAS, M_PTD, M_ADD, M_REQ, M_APP_PAS, M_APP_PTD, M_NOTIF, M_WA]
ROLE_MENUS = {
    "LARAS": [M_PTD, M_REQ, M_APP_PTD],
    "FIAN": [M_PTD, M_REQ, M_APP_PTD],
    "REZA": [M_PAS, M_PTD, M_REQ, M_APP_PAS, M_APP_PTD],
    "GILANG": [M_PAS, M_PTD, M_REQ, M_APP_PAS, M_APP_PTD],
    "EMMA": [M_PAS, M_REQ, M_APP_PAS],
}
REVIEWERS = {"SURYA", "SANI", "REZA", "GILANG"}  # boleh ubah status request

# ───────────────────────── Tampilan (CSS) ─────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
:root { --a1:#6366F1; --a2:#8B5CF6; --sf:#131A2E; --ln:#243050; --mu:#94A3C4; --r:22px; }
html, body, [class*="css"], .stMarkdown { font-family: 'Plus Jakarta Sans', sans-serif; }
.stApp { background: #0A0F1E; }
.block-container { max-width: 1100px; padding: 1.2rem 1rem 4rem; }
h1 { font-size: 1.7rem !important; font-weight: 700 !important; letter-spacing: -.02em; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: var(--r) !important; background: var(--sf);
  border: 2px solid var(--ln) !important; border-left: 5px solid var(--a1) !important; }
[data-testid="stSidebar"] { background: #0E1428; border-right: 2px solid var(--ln); }
.stButton > button, .stLinkButton > a { border-radius: 14px; font-weight: 600; min-height: 42px; border: 1.5px solid var(--ln); }
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] { background: var(--a1); border-color: var(--a1); }
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="textarea"] { border-radius: 14px !important; }
[data-testid="stExpander"] { border-radius: 16px; border: 1.5px solid var(--ln); }
.hero { background: linear-gradient(135deg,var(--a1),var(--a2)); color:#fff; padding:20px 22px;
  border-radius: var(--r); margin-bottom:14px; }
.hero h1 { color:#fff; margin:0; } .hero p { margin:4px 0 0; opacity:.92; font-size:.9rem; }
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; margin:6px 0 16px; }
.kpi { background:var(--sf); border:2px solid var(--ln); border-left:5px solid var(--a1); border-radius:var(--r); padding:12px 16px; }
.kpi b { display:block; font-size:1.5rem; line-height:1.2; } .kpi span { color:var(--mu); font-size:.78rem; }
.c-title { font-weight:600; font-size:1.05rem; margin-bottom:8px; }
.c-sub { color:var(--mu); font-size:.84rem; margin-top:8px; line-height:1.9; }
.ico { width:16px; height:16px; stroke:currentColor; fill:none; stroke-width:1.9; stroke-linecap:round;
  stroke-linejoin:round; vertical-align:-3px; margin-right:6px; }
.badge { display:inline-block; padding:2px 11px; border-radius:999px; font-size:.74rem; font-weight:600; margin:0 6px 4px 0; }
.gray{background:#1E293B;color:#CBD5E1}.blue{background:#1E3A8A66;color:#93C5FD}
.green{background:#14532D77;color:#86EFAC}.amber{background:#78350F77;color:#FCD34D}
.red{background:#7F1D1D77;color:#FCA5A5}.violet{background:#4C1D9577;color:#C4B5FD}
@media (max-width:640px){ .block-container{padding:.8rem .6rem 4rem} h1{font-size:1.35rem !important}
  .hero{padding:16px 18px} }
</style>
""", unsafe_allow_html=True)

TONES = {"Draft": "gray", "Scheduled": "blue", "Posted": "green", "Pending Approval": "amber",
         "Approved": "green", "Rejected": "red", "Menunggu Review": "amber", "Disetujui": "green",
         "Ditolak": "red", "PAS": "violet", "PTD": "blue"}


_ICONS = {
    "app": '<rect x="2" y="2" width="20" height="20" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1"/>',
    "cal": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "alert": '<path d="M12 9v4M12 17h.01"/><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
}


def ico(name: str) -> str:
    return f'<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">{_ICONS[name]}</svg>'


def esc(x) -> str:
    return html.escape(str(x))


def badge(text: str) -> str:
    return f'<span class="badge {TONES.get(text, "gray")}">{esc(text)}</span>'


def kpis(items: list[tuple[str, int]]) -> None:
    cells = "".join(f'<div class="kpi"><b>{v}</b><span>{esc(k)}</span></div>' for k, v in items)
    st.markdown(f'<div class="kpis">{cells}</div>', unsafe_allow_html=True)


def flash(msg: str) -> None:
    st.session_state["flash"] = msg


# ───────────────────────── Lapisan data (Google Sheets) ─────────────────────────
@st.cache_resource(show_spinner=False)
def get_spreadsheet():
    creds = Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=SCOPE)
    return gspread.authorize(creds).open(SHEET_NAME)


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


@st.cache_data(ttl=30, show_spinner=False)
def fetch(name: str) -> list[dict]:
    # numericise_ignore: ID & nomor tidak berubah jadi angka
    return get_ws(name).get_all_records(numericise_ignore=["all"])


class Table:
    """Operasi per-baris (tidak menimpa seluruh sheet -> aman untuk banyak user)."""

    def __init__(self, ws_name: str, cols: list[str]):
        self.ws_name, self.cols = ws_name, cols

    def load(self) -> pd.DataFrame:
        df = pd.DataFrame(fetch(self.ws_name))
        for c in self.cols:
            if c not in df:
                df[c] = ""
        df = df[self.cols].fillna("").astype(str)
        df["Tipe Konten"] = df["Tipe Konten"].map(lambda s: [t.strip() for t in s.split(",") if t.strip()])
        if "Jadwal Upload" in df:
            df["Kategori"] = df["Kategori"].replace("", "PAS")
            df["Status"] = df["Status"].replace("", "Draft")
            df["Approval"] = df["Approval"].replace("", "Pending Approval")
            df["Approved By"] = df["Approved By"].replace("", "-")
            df["_dt"] = pd.to_datetime(df["Jadwal Upload"], format=DT_FMT, errors="coerce")
        return df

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
        fetch.clear()

    def update(self, rid: str, changes: dict) -> None:
        ws = get_ws(self.ws_name)
        header = self._header(ws, changes.keys())
        r = self._row_no(ws, rid)
        ws.batch_update(
            [{"range": gspread.utils.rowcol_to_a1(r, header.index(k) + 1), "values": [[self._ser(v)]]}
             for k, v in changes.items()],
            value_input_option="RAW",
        )
        fetch.clear()

    def delete(self, rid: str) -> None:
        ws = get_ws(self.ws_name)
        ws.delete_rows(self._row_no(ws, rid))
        fetch.clear()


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
            fetch.clear()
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
        plat = c1.selectbox("Platform", PLATFORMS, index=PLATFORMS.index(r["Platform"]) if r["Platform"] in PLATFORMS else 0)
        tipe = c1.multiselect("Tipe Konten", TIPE, default=[t for t in r["Tipe Konten"] if t in TIPE])
        tgl = c2.date_input("Tanggal Upload", dt.date())
        jam = c2.time_input("Jam Upload", dt.time())
        link = st.text_input("Link Google Drive", r["Link Google Drive"])
        stat = st.selectbox("Status", STATUSES, index=STATUSES.index(r["Status"]) if r["Status"] in STATUSES else 0)
        cat = st.text_area("Catatan / Copywriting", r["Catatan"], height=150)
        s, b = st.columns(2)
        if b.form_submit_button("Batal", use_container_width=True):
            st.rerun()
        if s.form_submit_button(":material/save: Simpan", type="primary", use_container_width=True):
            if not judul.strip():
                st.warning("Judul tidak boleh kosong.")
            elif safe(lambda: CONTENT.update(rid, {
                "Kategori": kat, "Judul Konten": judul.strip(), "Platform": plat, "Tipe Konten": tipe,
                "Jadwal Upload": datetime.combine(tgl, jam).strftime(DT_FMT), "Link Google Drive": link.strip(),
                "Status": stat, "Catatan": cat}), "Konten diperbarui"):
                st.rerun()


def on_status_change(rid: str, key: str) -> None:
    safe(lambda: CONTENT.update(rid, {"Status": st.session_state[key]}), "Status diperbarui")


def content_card(r: pd.Series) -> None:
    rid = r["ID"]
    with st.container(border=True):
        approved = f" · oleh {esc(r['Approved By'])}" if r["Approval"] == "Approved" and r["Approved By"] != "-" else ""
        st.markdown(
            f'<div class="c-title">{esc(r["Judul Konten"])}</div>'
            f'{badge(r["Kategori"])}{badge(r["Status"])}{badge(r["Approval"])}'
            f'<div class="c-sub">{ico("app")}{esc(r["Platform"])} · {esc(", ".join(r["Tipe Konten"]) or "-")}<br>'
            f'{ico("cal")}{esc(fmt_dt(r["_dt"], r["Jadwal Upload"]))}{approved}</div>',
            unsafe_allow_html=True)
        a, b, c, d = st.columns([2, 1, 1, 1])
        skey = f"status_{rid}_{r['Status']}"
        a.selectbox("Status", STATUSES, index=STATUSES.index(r["Status"]) if r["Status"] in STATUSES else 0,
                    key=skey, on_change=on_status_change, args=(rid, skey), label_visibility="collapsed")
        if valid_url(r["Link Google Drive"]):
            b.link_button(":material/folder_open: Drive", r["Link Google Drive"], use_container_width=True)
        if c.button(":material/edit: Edit", key=f"edit_{rid}", use_container_width=True):
            edit_dialog(rid)
        with d.popover(":material/delete:", use_container_width=True):
            st.caption("Hapus konten ini?")
            if st.button("Ya, hapus", key=f"del_{rid}", type="primary"):
                if safe(lambda: CONTENT.delete(rid), "Konten dihapus"):
                    st.rerun()
        if r["Catatan"]:
            with st.expander(":material/description: Catatan / Copywriting"):
                st.code(r["Catatan"], language=None, wrap_lines=True)  # ada tombol salin


def header(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="hero"><h1>{esc(title)}</h1><p>{esc(sub)}</p></div>', unsafe_allow_html=True)


def refresh_button(key: str) -> None:
    if st.button(":material/refresh: Refresh data", key=key):
        fetch.clear()
        st.rerun()


# ───────────────────────── Halaman ─────────────────────────
def page_list(kat: str) -> None:
    header(f"Konten {kat}", f"Halo {USER.title()}! Kelola jadwal & status konten {kat}.")
    df = for_category(load_or_stop(CONTENT), kat)
    kpis([("Total", len(df)), ("Draft", (df.Status == "Draft").sum()),
          ("Terjadwal", (df.Status == "Scheduled").sum()), ("Posted", (df.Status == "Posted").sum())])
    if df.empty:
        st.info("Belum ada konten. Tambahkan lewat menu **Tambah Konten**.")
        return
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    q = c1.text_input("Cari judul", placeholder="Cari judul konten…", label_visibility="collapsed", key=f"q_{kat}")
    fs = c2.selectbox("Status", ["Semua"] + STATUSES, key=f"fs_{kat}")
    fp = c3.selectbox("Platform", ["Semua"] + PLATFORMS, key=f"fp_{kat}")
    ft = c4.date_input("Tanggal", value=None, key=f"ft_{kat}")
    if q:
        df = df[df["Judul Konten"].str.contains(q, case=False, na=False)]
    if fs != "Semua":
        df = df[df["Status"] == fs]
    if fp != "Semua":
        df = df[df["Platform"] == fp]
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
        kat = st.selectbox("Kategori", CATEGORIES)
        judul = st.text_input("Judul / Tema Konten")
        c1, c2 = st.columns(2)
        plat = c1.selectbox("Platform Utama", PLATFORMS)
        tipe = c1.multiselect("Tipe Konten", TIPE)
        tgl = c2.date_input("Tanggal Upload", now_wib().date())
        jam = c2.time_input("Jam Upload", time(10, 0))
        link = st.text_input("Link Google Drive (aset foto/video/caption)")
        stat = st.selectbox("Status Awal", ["Draft", "Scheduled"], help="Semua konten baru otomatis menunggu approval.")
        cat = st.text_area("Catatan / Copywriting", height=140)
        if st.form_submit_button(":material/save: Simpan Jadwal", type="primary", use_container_width=True):
            if not (judul.strip() and tipe and valid_url(link.strip())):
                st.warning("Isi judul, pilih minimal satu tipe, dan masukkan link Drive yang valid (https://…).")
            else:
                rec = {"ID": new_id(), "Kategori": kat, "Judul Konten": judul.strip(), "Platform": plat,
                       "Tipe Konten": tipe, "Jadwal Upload": datetime.combine(tgl, jam).strftime(DT_FMT),
                       "Link Google Drive": link.strip(), "Status": stat, "Approval": "Pending Approval",
                       "Approved By": "-", "Catatan": cat}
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
           f"🔗 {r['Link Google Drive']}\n\nTerima kasih!")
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
            a, b, c = st.columns(3)
            if valid_url(r["Link Google Drive"]):
                a.link_button(":material/folder_open: Buka Aset", r["Link Google Drive"], use_container_width=True)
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
            kat = st.selectbox("Kategori", CATEGORIES)
            judul = st.text_input("Judul / Topik Usulan")
            c1, c2 = st.columns(2)
            plat = c1.selectbox("Target Platform", PLATFORMS)
            tipe = c2.multiselect("Format Konten", TIPE)
            link = st.text_input("Link Referensi (opsional)")
            cat = st.text_area("Penjelasan detail ide", height=120)
            if st.form_submit_button(":material/send: Kirim Usulan", type="primary", use_container_width=True):
                if not (judul.strip() and tipe):
                    st.warning("Isi judul dan pilih minimal satu format.")
                else:
                    rec = {"ID": new_id(), "Kategori": kat, "Judul Request": judul.strip(), "Platform": plat,
                           "Tipe Konten": tipe, "Pengaju": USER, "Link Referensi": link.strip() or "-",
                           "Status Request": "Menunggu Review", "Catatan": cat}
                    if safe(lambda: REQUESTS.add(rec), "Usulan terkirim"):
                        st.rerun()
    with tab_list:
        df = load_or_stop(REQUESTS)
        fk = st.selectbox("Kategori", ["Semua"] + CATEGORIES, key="fk_req")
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
                a, b, c = st.columns([2, 1, 1])
                if USER in REVIEWERS:
                    skey = f"rs_{rid}_{r['Status Request']}"
                    idx = REQ_STATUSES.index(r["Status Request"]) if r["Status Request"] in REQ_STATUSES else 0
                    a.selectbox("Status", REQ_STATUSES, index=idx, key=skey, label_visibility="collapsed",
                                on_change=lambda i=rid, k=skey: safe(lambda: REQUESTS.update(i, {"Status Request": st.session_state[k]}), "Status request diperbarui"))
                if valid_url(r["Link Referensi"]):
                    b.link_button(":material/link: Referensi", r["Link Referensi"], use_container_width=True)
                if USER in REVIEWERS or r["Pengaju"] == USER:
                    with c.popover(":material/delete:", use_container_width=True):
                        if st.button("Ya, hapus", key=f"dr_{rid}", type="primary"):
                            if safe(lambda: REQUESTS.delete(rid), "Request dihapus"):
                                st.rerun()


def page_notif() -> None:
    header("Notifikasi & Riwayat", "Pantau konten yang akan tayang dalam 2 jam ke depan.")
    df = load_or_stop(CONTENT)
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
                if valid_url(r["Link Google Drive"]):
                    st.link_button(":material/folder_open: Buka Aset", r["Link Google Drive"])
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


# ───────────────────────── Navigasi ─────────────────────────
PAGES = {
    M_PAS: lambda: page_list("PAS"), M_PTD: lambda: page_list("PTD"), M_ADD: page_add, M_REQ: page_request,
    M_APP_PAS: lambda: page_approval("PAS"), M_APP_PTD: lambda: page_approval("PTD"),
    M_NOTIF: page_notif, M_WA: page_wa,
}
with st.sidebar:
    st.markdown("### :material/calendar_month: Sosmed Planner")
    st.caption(f":material/person: Masuk sebagai **{USER}**")
    menu = st.radio("Menu", ROLE_MENUS.get(USER, FULL), label_visibility="collapsed")
    st.divider()
    if st.button(":material/logout: Keluar", use_container_width=True):
        st.session_state.clear()
        st.rerun()

PAGES[menu]()
