"""Membuat basis data A (tanpa enkripsi) dan B (kolom sensitif terenkripsi) berisi data dummy yang SAMA.
Pakai:  source secrets/kunci.env && python3 tools/setup_db.py   (N baris, default 500000, bisa diubah: N=20000 ...)"""
import csv, json, os, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, gen_pegawai
from kripto import Kripto

ROOT = config.ROOT; SQL = os.path.join(ROOT, "sql"); W = os.path.join(ROOT, "bench"); os.makedirs(config.RESULTS, exist_ok=True)
ENV = dict(os.environ, PGHOST=config.PGSOCK, PGPORT=config.PGPORT)
def psql(db, text, out=False):
    r = subprocess.run(["psql", "-X", "-v", "ON_ERROR_STOP=1", "-q", "-At", "-U", "postgres", "-d", db], input=text.encode(), check=True, env=ENV, capture_output=True)
    return r.stdout.decode().strip()
t_all = time.time(); N = config.N
print(f"[1] Membuat peran dan basis data (N = {N:,} baris)".replace(",", "."))
pw = config.dbpass()
psql("postgres", f"""DO $$BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='lab_app') THEN CREATE ROLE lab_app LOGIN; END IF; END$$;
ALTER ROLE lab_app PASSWORD '{pw}';
DROP DATABASE IF EXISTS {config.DB_A}; DROP DATABASE IF EXISTS {config.DB_B};
CREATE DATABASE {config.DB_A} OWNER lab_app; CREATE DATABASE {config.DB_B} OWNER lab_app;""")
for db, f in ((config.DB_A, "10_skema_a.sql"), (config.DB_B, "20_skema_b.sql")):
    psql(db, "SET ROLE lab_app;\n" + open(os.path.join(SQL, f)).read())

csv_a = os.path.join(W, "data_a.csv"); csv_b = os.path.join(W, "data_b.csv")
t = time.time(); gen_pegawai.gen(N, csv_a)
print(f"[2] Data dummy dibuat: {N} baris, seed 2026 ({time.time()-t:.1f} dtk)")

t = time.time()
psql(config.DB_A, f"\\copy pegawai (id,nip,nama,jabatan,unit_kerja,nik,no_telepon,gaji_pokok,dibuat_pada) FROM '{csv_a}' CSV\n")
print(f"[3] Basis data A dimuat apa adanya ({time.time()-t:.1f} dtk)")

k = Kripto(*config.kunci()); t = time.time()
with open(csv_a) as fi, open(csv_b, "w", newline="") as fo:
    w = csv.writer(fo); hx = lambda b: "\\x" + b.hex()
    for i, nip, nama, jab, unit, nik, hp, gaji, ts in csv.reader(fi):
        w.writerow([i, nip, nama, jab, unit, hx(k.enkripsi(nik, "nik", nip)), hx(k.blind_index(nik)),
                    hx(k.enkripsi(hp, "no_telepon", nip)), hx(k.enkripsi(gaji, "gaji_pokok", nip)), ts])
t_enc = time.time() - t
t = time.time()
psql(config.DB_B, f"\\copy pegawai (id,nip,nama,jabatan,unit_kerja,nik_enc,nik_bidx,no_telepon_enc,gaji_pokok_enc,dibuat_pada) FROM '{csv_b}' CSV\n")
print(f"[4] Basis data B: {N} baris dienkripsi di aplikasi ({t_enc:.1f} dtk, waktu kripto murni {k.ns/1e9:.1f} dtk), lalu dimuat ({time.time()-t:.1f} dtk)")

t = time.time()
for db, f in ((config.DB_A, "11_indeks_a.sql"), (config.DB_B, "21_indeks_b.sql")):
    psql(db, "SET ROLE lab_app;\n" + open(os.path.join(SQL, f)).read() + "\nVACUUM ANALYZE pegawai;")
print(f"[5] Indeks dibuat dan VACUUM ANALYZE selesai ({time.time()-t:.1f} dtk)")
os.remove(csv_b)          # berisi ciphertext saja, tapi tidak diperlukan lagi

ukuran = {}
for db in (config.DB_A, config.DB_B):
    r = psql(db, "SELECT count(*), pg_relation_size('pegawai'), pg_indexes_size('pegawai'), pg_total_relation_size('pegawai') FROM pegawai;").split("|")
    ukuran[db] = dict(baris=int(r[0]), tabel_mb=round(int(r[1])/2**20, 1), indeks_mb=round(int(r[2])/2**20, 1), total_mb=round(int(r[3])/2**20, 1))
print("[6] Ukuran tabel (pelengkap):")
print(f"      {'basis data':<12}{'baris':>10}{'tabel MB':>11}{'indeks MB':>11}{'total MB':>10}")
for db, u in ukuran.items(): print(f"      {db:<12}{u['baris']:>10}{u['tabel_mb']:>11}{u['indeks_mb']:>11}{u['total_mb']:>10}")
json.dump(dict(N=N, seed=2026, detik_enkripsi_b=round(t_enc, 1), ukuran=ukuran), open(os.path.join(config.RESULTS, "setup.json"), "w"), indent=1)
print(f"Selesai dalam {time.time()-t_all:.1f} dtk. Hasil: results/setup.json")
