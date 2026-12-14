"""Buku tamu digital Balmon Mataram."""
import io
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from functools import wraps

import qrcode
import qrcode.image.svg
from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_file, session, url_for)
from openpyxl import Workbook
from openpyxl.styles import Font
from werkzeug.security import check_password_hash

from db import close_db, execute, query, query_one

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ["SECRET_KEY"],
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=100 * 1024,
)
app.teardown_appcontext(close_db)

WITA = timezone(timedelta(hours=8))
# nama kolom form -> panjang maksimal
FIELDS = {"nama_lengkap": 100, "instansi": 150, "alamat": 255,
          "no_hp": 20, "keperluan": 500}


def now():
    return datetime.now(WITA).replace(tzinfo=None, microsecond=0)


# ---------- keamanan ----------
def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


def mode_uji_aktif():
    return os.getenv("MODE_UJI", "1") != "0"


app.jinja_env.globals["mode_uji"] = mode_uji_aktif()


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.form.get("csrf", "")
        if not sent or not secrets.compare_digest(sent.encode(), session.get("csrf", "").encode()):
            abort(400, "Halaman sudah kedaluwarsa. Muat ulang lalu coba lagi.")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ---------- pengunjung ----------
@app.route("/")
def index():
    return render_template("pilih.html")


def pegawai_aktif(jenis):
    return query("SELECT id, nama FROM pegawai WHERE aktif = 1 "
                 "AND kategori IN (%s, 'keduanya') ORDER BY nama", (jenis,))


@app.route("/absen/<any(umum, layanan):jenis>", methods=["GET", "POST"])
def absen(jenis):
    pegawai = pegawai_aktif(jenis)
    layanan = []
    if jenis == "layanan":
        layanan = query("SELECT id, nama FROM layanan WHERE aktif = 1 ORDER BY id")
    errors = []

    if request.method == "POST":
        data = {k: request.form.get(k, "").strip() for k in FIELDS}
        for key, limit in FIELDS.items():
            label = key.replace("_", " ").capitalize()
            if not data[key]:
                errors.append(f"{label} wajib diisi.")
            elif len(data[key]) > limit:
                errors.append(f"{label} terlalu panjang.")

        chosen = request.form.get("pegawai_id", "")
        pegawai_id = next((p["id"] for p in pegawai if str(p["id"]) == chosen), None)
        # wajib untuk tamu umum, opsional untuk layanan
        if pegawai_id is None and (jenis == "umum" or chosen):
            errors.append("Pilih pegawai yang dituju.")

        values = [now()] + [data[k] for k in FIELDS] + [pegawai_id]
        if jenis == "layanan":
            chosen = request.form.get("layanan_id", "")
            layanan_id = next((x["id"] for x in layanan if str(x["id"]) == chosen), None)
            if layanan_id is None:
                errors.append("Pilih jenis layanan.")
            values.append(layanan_id)

        if not errors:
            if jenis == "umum":
                execute("INSERT INTO tamu_umum (waktu_datang, nama_lengkap, instansi, "
                        "alamat, no_hp, keperluan, pegawai_id) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s)", values)
            else:
                execute("INSERT INTO tamu_layanan (waktu_datang, nama_lengkap, instansi, "
                        "alamat, no_hp, keperluan, pegawai_id, layanan_id) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", values)
            return redirect(url_for("sukses"))

    return render_template("form.html", jenis=jenis, pegawai=pegawai,
                           layanan=layanan, errors=errors, form=request.form)


@app.route("/sukses")
def sukses():
    return render_template("sukses.html")


# ---------- admin ----------
@app.route("/panel/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = query_one("SELECT * FROM admin WHERE username = %s",
                         (request.form.get("username", "").strip(),))
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session.permanent = True
            session["admin"] = user["username"]
            return redirect(url_for("dashboard"))
        flash("Username atau password salah.")
    return render_template("login.html")


@app.route("/panel/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


def daftar_tamu(jenis, cari="", tanggal=None, limit=None):
    if jenis == "umum":
        sql = ("SELECT t.*, p.nama AS pegawai FROM tamu_umum t "
               "LEFT JOIN pegawai p ON p.id = t.pegawai_id")
    else:
        sql = ("SELECT t.*, p.nama AS pegawai, l.nama AS layanan FROM tamu_layanan t "
               "LEFT JOIN pegawai p ON p.id = t.pegawai_id "
               "JOIN layanan l ON l.id = t.layanan_id")
    where, params = [], []
    if cari:
        where.append("(t.nama_lengkap LIKE %s OR t.instansi LIKE %s)")
        params += [f"%{cari}%"] * 2
    if tanggal:
        where.append("t.waktu_datang >= %s AND t.waktu_datang < %s")
        start = datetime.combine(tanggal, datetime.min.time())
        params += [start, start + timedelta(days=1)]
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY t.waktu_datang DESC, t.id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    return query(sql, params)


def filter_dari_url():
    cari = request.args.get("cari", "").strip()
    try:
        tanggal = date.fromisoformat(request.args.get("tanggal", ""))
    except ValueError:
        tanggal = None
    return cari, tanggal


def qr_svg():
    url = os.getenv("BASE_URL") or url_for("index", _external=True)
    image = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, border=2)
    return image.to_string(encoding="unicode"), url


@app.route("/panel/")
@login_required
def dashboard():
    today = now().date()
    umum = daftar_tamu("umum", tanggal=today)
    layanan = daftar_tamu("layanan", tanggal=today)
    svg, url = qr_svg()
    return render_template("dashboard.html", jumlah_umum=len(umum),
                           jumlah_layanan=len(layanan), umum=umum[:5],
                           layanan=layanan[:5], qr=svg, url=url)


@app.route("/panel/qr")
@login_required
def halaman_qr():
    svg, url = qr_svg()
    return render_template("qr.html", qr=svg, url=url)


TABEL = {"umum": "tamu_umum", "layanan": "tamu_layanan"}


@app.route("/panel/tamu/<any(umum, layanan):jenis>")
@login_required
def tamu(jenis):
    cari, tanggal = filter_dari_url()
    if "tanggal" not in request.args and "cari" not in request.args:
        tanggal = now().date()  # bawaan: hanya hari ini
    return render_template("tamu.html", jenis=jenis, cari=cari, tanggal=tanggal,
                           rows=daftar_tamu(jenis, cari, tanggal))


@app.route("/panel/tamu/<any(umum, layanan):jenis>/<int:tid>/hapus", methods=["POST"])
@login_required
def hapus_tamu(jenis, tid):
    execute(f"DELETE FROM {TABEL[jenis]} WHERE id = %s", (tid,))
    flash("Data tamu dihapus.")
    args = {k: request.form.get(k, "") for k in ("cari", "tanggal")}
    return redirect(url_for("tamu", jenis=jenis, **args))


def isi_sheet(sheet, jenis, rows):
    columns = [("Waktu", "waktu_datang"), ("Nama", "nama_lengkap"), ("Instansi", "instansi"),
               ("Alamat", "alamat"), ("No. HP", "no_hp"), ("Keperluan", "keperluan"),
               ("Pegawai", "pegawai")]
    if jenis == "layanan":
        columns.insert(5, ("Layanan", "layanan"))
    sheet.append([title for title, _ in columns])
    for row in rows:
        sheet.append([row[key] for _, key in columns])
        for cell in sheet[sheet.max_row]:
            # isian tamu tidak boleh dijalankan sebagai rumus Excel
            if isinstance(cell.value, str):
                cell.data_type = "s"
        sheet.cell(sheet.max_row, 1).number_format = "dd/mm/yyyy hh:mm"
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        sheet.column_dimensions[cell.column_letter].width = 24


def kirim_excel(book, nama):
    output = io.BytesIO()
    book.save(output)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name=nama,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/panel/tamu/<any(umum, layanan):jenis>/excel")
@login_required
def excel(jenis):
    cari, tanggal = filter_dari_url()
    book = Workbook()
    book.active.title = f"Tamu {jenis}"
    isi_sheet(book.active, jenis, daftar_tamu(jenis, cari, tanggal))
    return kirim_excel(book, f"tamu_{jenis}.xlsx")


@app.route("/panel/log")
@login_required
def log_harian():
    hari = {}
    for jenis, tabel in TABEL.items():
        for r in query(f"SELECT DATE(waktu_datang) AS tgl, COUNT(*) AS n FROM {tabel} "
                       "GROUP BY DATE(waktu_datang)"):
            hari.setdefault(str(r["tgl"])[:10], {"umum": 0, "layanan": 0})[jenis] = r["n"]
    rows = [dict(tgl=t, **hari[t]) for t in sorted(hari, reverse=True)]
    return render_template("log.html", rows=rows, hari_ini=str(now().date()))


@app.route("/panel/log/<tanggal>/excel")
@login_required
def excel_harian(tanggal):
    try:
        tgl = date.fromisoformat(tanggal)
    except ValueError:
        abort(404)
    book = Workbook()
    book.active.title = "Tamu umum"
    isi_sheet(book.active, "umum", daftar_tamu("umum", tanggal=tgl))
    isi_sheet(book.create_sheet("Tamu layanan"), "layanan", daftar_tamu("layanan", tanggal=tgl))
    return kirim_excel(book, f"log_tamu_{tgl.isoformat()}.xlsx")


@app.route("/panel/pegawai", methods=["GET", "POST"])
@login_required
def pegawai():
    if request.method == "POST":
        nama = request.form.get("nama", "").strip()[:100]
        jabatan = request.form.get("jabatan", "").strip()[:100] or "-"
        kategori = request.form.get("kategori", "")
        if nama and kategori in ("umum", "layanan", "keduanya"):
            execute("INSERT INTO pegawai (nama, jabatan, kategori) VALUES (%s, %s, %s)",
                    (nama, jabatan, kategori))
            flash("Pegawai ditambahkan.")
        else:
            flash("Nama pegawai wajib diisi.")
        return redirect(url_for("pegawai"))
    return render_template("pegawai.html",
                           rows=query("SELECT * FROM pegawai ORDER BY aktif DESC, kategori, nama"))


@app.route("/panel/pegawai/<int:pid>/status", methods=["POST"])
@login_required
def ubah_status_pegawai(pid):
    execute("UPDATE pegawai SET aktif = 1 - aktif WHERE id = %s", (pid,))
    return redirect(url_for("pegawai"))


@app.route("/panel/hapus-uji", methods=["POST"])
@login_required
def hapus_uji():
    if not mode_uji_aktif():
        abort(404)
    execute("DELETE FROM tamu_umum")
    execute("DELETE FROM tamu_layanan")
    flash("Semua data tamu sudah direset.")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)
