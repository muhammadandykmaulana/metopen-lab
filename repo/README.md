# lab-reproduksi: Enkripsi Kolom AES-GCM vs Waktu Respons Query PostgreSQL

Paket uji untuk skripsi *Analisis Dampak Enkripsi Kolom AES-GCM terhadap Waktu Respons Query pada Basis Data
PostgreSQL (Studi Kasus: Data Dummy Kepegawaian)*. Semua data adalah data dummy buatan script; tidak ada data asli.

Isinya sengaja dibuat kecil: dua basis data (A tanpa enkripsi, B dengan kolom sensitif terenkripsi),
satu program uji fungsional, satu program pengukuran, dan satu program analisis.

## 1. Lingkungan yang dipakai

| Komponen | Versi |
|---|---|
| Sistem operasi | Ubuntu Server (LTS) |
| Basis data | PostgreSQL 16 (paket `postgresql-16`, `postgresql-client-16`) |
| Python | >= 3.11, library `cryptography` (wajib), `matplotlib` (opsional, untuk grafik) |
| Penghubung ke PostgreSQL | `src/pq.py` (pembungkus libpq dengan ctypes, tanpa driver tambahan) |

Spesifikasi mesin yang benar-benar dipakai dicatat otomatis ke `results/bench_meta.json`
(CPU, jumlah vCPU, RAM, ada tidaknya AES-NI, versi PostgreSQL, Python, dan cryptography).

## 2. Susunan folder

    /var/opt/lab-reproduksi/
        repo/   isi paket ini
        log/    keluaran tiap langkah (disimpan dengan tee)

    repo/
        lab/      00_cek_prasyarat.sh, 01_siapkan_klaster.sh, 02_buat_rahasia.py, run_semua.sh
        src/      config.py, pq.py, kripto.py (AES-256-GCM + blind index HMAC-SHA256)
        sql/      skema dan indeks basis data A dan B
        tools/    gen_pegawai.py (data dummy, seed tetap), setup_db.py
        tests/    uji_fungsional.py (9 uji, sama dengan Tabel 5.1 outline)
        bench/    run_bench.py (P1-P4), analisis.py (statistik + grafik), raw/ (data mentah)
        results/  hasil JSON, cuplikan dump, grafik
        secrets/  dibuat oleh 02_buat_rahasia.py; TIDAK ikut dikirim

## 3. Langkah menjalankan

    mkdir -p /var/opt/lab-reproduksi/{repo,log}      # salin isi paket ini ke repo/
    cd /var/opt/lab-reproduksi/repo
    python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

    bash lab/00_cek_prasyarat.sh                     # cek paket, AES-NI, port 5433, disk
    sudo bash lab/01_siapkan_klaster.sh              # klaster lab PostgreSQL 16 di port 5433
    python3 lab/02_buat_rahasia.py                   # kata sandi lab_app + 2 kunci acak 256 bit
    source secrets/kunci.env                         # kunci masuk ke environment variable
    bash lab/run_semua.sh                            # data -> uji fungsional -> pengukuran -> analisis

Atau satu per satu:

| Langkah | Perintah | Hasil yang diharapkan | Perkiraan waktu* |
|---|---|---|---|
| Data dan basis data A/B | `python3 tools/setup_db.py` | 500.000 baris di A dan B, `results/setup.json` | ±1 menit |
| Uji fungsional | `python3 tests/uji_fungsional.py` | 9/9 valid, `results/uji_fungsional.json` | ±30 detik |
| Pengukuran | `python3 bench/run_bench.py` | `bench/raw/*.csv.gz`, `results/bench_meta.json` | ±25 menit |
| Analisis | `python3 bench/analisis.py` | `results/ringkasan.json`, `results/fig/*.png` | ±10 detik |

\*Diukur pada mesin 2 vCPU. Hampir seluruh waktu pengukuran dipakai oleh P2 tanpa blind index
(setiap pencarian mendekripsi 500.000 NIK).

Parameter pengukuran bisa diubah lewat environment variable:
`PUTARAN=5 ULANG=1000 PEMANASAN=100 ULANG_P2C=30 SEED=2026`. Jumlah baris: `N=500000`.
Contoh uji cepat: `N=20000 python3 tools/setup_db.py && PUTARAN=1 ULANG=100 ULANG_P2C=5 python3 bench/run_bench.py`.

## 4. Skenario uji

| Kode | Pekerjaan | A (tanpa enkripsi) | B (terenkripsi) |
|---|---|---|---|
| P1 | Baca satu data | `WHERE id = $1` | query sama + dekripsi 3 kolom |
| P2 | Cari berdasarkan NIK | `WHERE nik = $1` (B-tree) | (b) `WHERE nik_bidx = HMAC(NIK)`; (c) dekripsi semua NIK lalu cocokkan |
| P3 | Daftar 50 data | `WHERE id > $1 ORDER BY id LIMIT 50` | query sama + dekripsi 50 x 3 kolom |
| P4 | Tambah satu data | `INSERT`, langsung commit | enkripsi 3 kolom + blind index, lalu `INSERT` |

Urutan A/B dibalik tiap putaran, 100 permintaan pertama dibuang (pemanasan), masukan sama untuk A dan B,
dan baris hasil P4 dihapus lalu `VACUUM` setelah tiap putaran.

## 5. Catatan keamanan lab

- Kunci hanya ada di `secrets/kunci.env` dan environment variable; kunci tidak pernah disimpan di basis data.
- Akun `postgres` memakai `trust` lewat socket lokal. Ini konfigurasi lab, jangan dipakai di produksi.
- Koneksi aplikasi ke PostgreSQL lewat `127.0.0.1` tanpa TLS, karena yang diukur hanya enkripsi kolom.

## 6. Mulai dari nol

    sudo -u postgres /usr/lib/postgresql/16/bin/pg_ctl -D /var/lib/pglab-reproduksi/data stop
    sudo rm -rf /var/lib/pglab-reproduksi
    rm -rf secrets bench/raw results/*
