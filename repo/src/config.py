"""Konfigurasi lab. Kunci enkripsi dibaca dari environment variable (lihat secrets/kunci.env)."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRETS = os.environ.get("LAB_SECRETS", os.path.join(ROOT, "secrets"))
PGHOST = os.environ.get("PGHOST_APP", "127.0.0.1")
PGPORT = os.environ.get("PGPORT", "5433")
PGSOCK = os.environ.get("PGSOCK", "/var/run/postgresql")
PGDATA = os.environ.get("PGDATA_LAB", "/var/lib/pglab-reproduksi/data")
DB_A = "pegawai_a"          # tanpa enkripsi
DB_B = "pegawai_b"          # kolom sensitif terenkripsi
N = int(os.environ.get("N", 500000))
RESULTS = os.path.join(ROOT, "results")

def dbpass():
    return json.load(open(os.path.join(SECRETS, "dbpass.json")))["lab_app"]

def dsn(db):
    # koneksi TCP ke localhost tanpa TLS: yang diukur hanya enkripsi kolom, bukan enkripsi jaringan
    return f"host={PGHOST} port={PGPORT} user=lab_app password={dbpass()} dbname={db} sslmode=disable connect_timeout=5"

def kunci():
    try:
        k_aes = bytes.fromhex(os.environ["LAB_KUNCI_AES"]); k_idx = bytes.fromhex(os.environ["LAB_KUNCI_INDEKS"])
    except KeyError:
        raise SystemExit("Kunci belum dimuat. Jalankan dulu:  source secrets/kunci.env")
    assert len(k_aes) == 32 and len(k_idx) == 32 and k_aes != k_idx, "kunci harus 32 byte dan berbeda"
    return k_aes, k_idx
