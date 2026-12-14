"""Membuat tabel, data awal, dan akun admin. Aman dijalankan berulang."""
from getpass import getpass

from werkzeug.security import generate_password_hash

from db import connect

TABLES = [
    """CREATE TABLE IF NOT EXISTS admin (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(50) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS pegawai (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nama VARCHAR(100) NOT NULL,
        jabatan VARCHAR(100) NOT NULL,
        kategori VARCHAR(10) NOT NULL,
        aktif TINYINT NOT NULL DEFAULT 1
    )""",
    """CREATE TABLE IF NOT EXISTS layanan (
        id INT AUTO_INCREMENT PRIMARY KEY,
        nama VARCHAR(150) NOT NULL UNIQUE,
        aktif TINYINT NOT NULL DEFAULT 1
    )""",
    """CREATE TABLE IF NOT EXISTS tamu_umum (
        id INT AUTO_INCREMENT PRIMARY KEY,
        waktu_datang DATETIME NOT NULL,
        nama_lengkap VARCHAR(100) NOT NULL,
        instansi VARCHAR(150) NOT NULL,
        alamat VARCHAR(255) NOT NULL,
        no_hp VARCHAR(20) NOT NULL,
        keperluan VARCHAR(500) NOT NULL,
        pegawai_id INT NOT NULL,
        FOREIGN KEY (pegawai_id) REFERENCES pegawai(id)
    )""",
    """CREATE TABLE IF NOT EXISTS tamu_layanan (
        id INT AUTO_INCREMENT PRIMARY KEY,
        waktu_datang DATETIME NOT NULL,
        nama_lengkap VARCHAR(100) NOT NULL,
        instansi VARCHAR(150) NOT NULL,
        alamat VARCHAR(255) NOT NULL,
        no_hp VARCHAR(20) NOT NULL,
        layanan_id INT NOT NULL,
        keperluan VARCHAR(500) NOT NULL,
        pegawai_id INT NULL,
        FOREIGN KEY (layanan_id) REFERENCES layanan(id),
        FOREIGN KEY (pegawai_id) REFERENCES pegawai(id)
    )""",
]

LAYANAN = [
    "Izin Amatir Radio & IKRAP",
    "Izin Stasiun Radio",
    "Ujian Negara Amatir Radio",
    "Layanan Pengaduan Masyarakat",
    "Sertifikasi Operator Radio Untuk Pelayaran Rakyat (SERENA)",
    "Sertifikasi Perangkat Telekomunikasi (SIRANI)",
]


def setup(conn, username, password):
    with conn.cursor() as cur:
        for sql in TABLES:
            cur.execute(sql)

        cur.execute("SELECT COUNT(*) AS n FROM layanan")
        if cur.fetchone()["n"] == 0:
            for nama in LAYANAN:
                cur.execute("INSERT INTO layanan (nama) VALUES (%s)", (nama,))

        cur.execute("SELECT COUNT(*) AS n FROM pegawai")
        if cur.fetchone()["n"] == 0:
            for nama, kategori in [("Pegawai Umum (contoh)", "umum"),
                                   ("Petugas Layanan (contoh)", "layanan")]:
                cur.execute(
                    "INSERT INTO pegawai (nama, jabatan, kategori) VALUES (%s, %s, %s)",
                    (nama, "-", kategori))

        # Akun yang sudah ada akan diganti passwordnya
        hashed = generate_password_hash(password)
        cur.execute("SELECT id FROM admin WHERE username = %s", (username,))
        if cur.fetchone():
            cur.execute("UPDATE admin SET password_hash = %s WHERE username = %s",
                        (hashed, username))
        else:
            cur.execute("INSERT INTO admin (username, password_hash) VALUES (%s, %s)",
                        (username, hashed))


def main():
    username = input("Username admin [admin]: ").strip() or "admin"
    print("(Password tidak terlihat saat diketik)")
    password = getpass("Password admin (minimal 8 karakter): ")
    if len(password) < 8 or password != getpass("Ulangi password: "):
        raise SystemExit("Password terlalu pendek atau tidak sama. Jalankan lagi.")
    conn = connect()
    try:
        setup(conn, username, password)
    finally:
        conn.close()
    print("Selesai. Tabel dan akun admin siap.")


if __name__ == "__main__":
    main()
