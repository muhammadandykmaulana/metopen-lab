#!/usr/bin/env bash
# Membuat SATU klaster PostgreSQL 16 khusus lab di port 5433. Jalankan:  sudo bash lab/01_siapkan_klaster.sh
# PERINGATAN: konfigurasi LAB. Akun postgres memakai "trust" lewat socket lokal. Jangan ditiru di produksi.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Jalankan dengan sudo:  sudo bash $0"; exit 1; }
PGBIN=/usr/lib/postgresql/16/bin; B=/var/lib/pglab-reproduksi
[ -e $B/data/PG_VERSION ] && { echo "$B sudah berisi klaster. Hapus manual bila ingin mulai dari nol."; exit 1; }
mkdir -p $B /var/run/postgresql; chown -R postgres:postgres $B /var/run/postgresql
runuser -u postgres -- $PGBIN/initdb -D $B/data --auth-local=trust --auth-host=reject -E UTF8 --locale=C.UTF-8 >/dev/null
cat >> $B/data/postgresql.conf <<C
# ---- konfigurasi lab-reproduksi (sama untuk basis data A dan B) ----
port = 5433
listen_addresses = 'localhost'
unix_socket_directories = '/var/run/postgresql'
password_encryption = scram-sha-256
shared_buffers = 2GB
log_min_duration_statement = -1
C
cat > $B/data/pg_hba.conf <<'C'
local all       postgres                  trust
host  pegawai_a,pegawai_b lab_app 127.0.0.1/32 scram-sha-256
host  all       all       127.0.0.1/32    reject
C
runuser -u postgres -- $PGBIN/pg_ctl -D $B/data -l $B/pg.log -w start >/dev/null; chmod 644 $B/pg.log
echo "klaster $B berjalan di port 5433 ($($PGBIN/postgres --version))"
echo "OK. Lanjut: python3 lab/02_buat_rahasia.py"
