# Buku Tamu Digital Balmon Mataram (Flask + MySQL)

## Menjalankan di laptop (Windows, VS Code)

1. Pasang Python 3.10 atau lebih baru. Centang "Add python.exe to PATH".
2. Ekstrak zip, lalu di VS Code pilih File > Open Folder > `absen_balmon`.
3. Buka Terminal > New Terminal, pilih tipe **Command Prompt**, lalu jalankan:

       python -m venv venv
       venv\Scripts\activate
       pip install -r requirements.txt
       copy .env.example .env

4. Buka file `.env`, isi `DB_PASSWORD` (password absen_user) dan `SECRET_KEY`
   (teks acak panjang). Buat teks acak dengan:

       python -c "import secrets; print(secrets.token_hex(32))"

5. Buat tabel dan akun admin (sekali saja):

       python init_db.py

6. Jalankan:

       python app.py

   Pengunjung: http://127.0.0.1:5000
   Admin:      http://127.0.0.1:5000/panel/login

## Mencoba scan QR dari HP (HP dan laptop di Wi-Fi yang sama)

1. Cari IP laptop dengan `ipconfig` (IPv4 Address), misalnya 192.168.1.10.
2. Di `.env`: `BASE_URL=http://192.168.1.10:5000`
3. Jalankan: `flask --app app run --host=0.0.0.0`
   (izinkan jika Windows Firewall bertanya). Hanya untuk uji coba di jaringan sendiri.

## Deploy ke PythonAnywhere

MySQL tersedia di akun berbayar, atau akun gratis lama (dibuat sebelum 15 Januari 2026).

1. Upload folder, buat virtualenv, `pip install -r requirements.txt`.
2. Tab Databases: buat database `absen_balmon`.
3. Isi `.env`:

       DB_HOST=USERNAME.mysql.pythonanywhere-services.com
       DB_PORT=3306
       DB_NAME=USERNAME$absen_balmon
       DB_USER=USERNAME
       DB_PASSWORD=password_database
       SECRET_KEY=teks_acak_baru
       BASE_URL=https://USERNAME.pythonanywhere.com

   Tulis `DB_NAME` dengan tanda kutip tunggal: `DB_NAME='USERNAME$absen_balmon'`
4. Di Bash console: `python init_db.py`
5. Tab Web: Add a new web app > Manual configuration. Isi lokasi virtualenv,
   lalu ubah file WSGI menjadi:

       import sys
       sys.path.insert(0, "/home/USERNAME/absen_balmon")
       from app import app as application

6. Aktifkan "Force HTTPS", lalu klik Reload.

Jangan mengunggah `.env` ke GitHub.

## Catatan
- Pegawai "(contoh)" bisa dinonaktifkan setelah pegawai asli ditambahkan.
- Jenis layanan tersimpan di tabel `layanan`.
