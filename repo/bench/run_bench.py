"""Pengukuran waktu respons basis data A (tanpa enkripsi) dan B (kolom sensitif terenkripsi).
Satu klien, berurutan. Waktu dihitung dari aplikasi mulai menyiapkan permintaan (termasuk enkripsi/blind index)
sampai hasil siap dipakai (termasuk dekripsi). Waktu kripto dicatat terpisah.

Pekerjaan (Tabel 3.2 outline):
  P1  baca satu data berdasarkan id                 -> A, B
  P2  cari berdasarkan NIK                          -> A (indeks biasa), Bb (blind index), Bc (tanpa blind index)
  P3  tampilkan daftar 50 data (keyset id)          -> A, B
  P4  tambah satu data, langsung commit             -> A, B

Parameter (environment variable): PUTARAN=5  ULANG=1000  PEMANASAN=100  ULANG_P2C=30  SEED=2026
Hasil mentah tiap permintaan: bench/raw/<skenario>_<pekerjaan>_r<putaran>.csv.gz  (total_ms, kripto_ms)"""
import gzip, json, os, platform, random, statistics, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import config, pq
from kripto import Kripto
sys.path.insert(0, os.path.join(config.ROOT, "tools")); import gen_pegawai

PUTARAN = int(os.environ.get("PUTARAN", 5)); ULANG = int(os.environ.get("ULANG", 1000))
PEMANASAN = int(os.environ.get("PEMANASAN", 100)); ULANG_P2C = int(os.environ.get("ULANG_P2C", 30)); SEED = int(os.environ.get("SEED", 2026))
RAW = os.path.join(config.ROOT, "bench", "raw"); os.makedirs(RAW, exist_ok=True)
k = Kripto(*config.kunci())
dec = lambda v: v.decode()
byt = lambda v: pq.dec(v, "bytea")

def lingkungan():
    sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
    c = pq.Conn(config.dsn(config.DB_A))
    pgv = dec(c.execute("SHOW server_version")[1][0][0]); sb = dec(c.execute("SHOW shared_buffers")[1][0][0]); c.close()
    import cryptography
    return dict(cpu=sh("grep -m1 'model name' /proc/cpuinfo | cut -d: -f2").strip(), vcpu=os.cpu_count(),
                ram_gb=round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1),
                aes_ni="aes" in open("/proc/cpuinfo").read().split(), os=sh(". /etc/os-release; echo $PRETTY_NAME"),
                kernel=platform.release(), postgresql=pgv, shared_buffers=sb, python=platform.python_version(),
                cryptography=cryptography.__version__)

# ---------------------------------------------------------------- pekerjaan
KOL_A = "id,nip,nama,jabatan,unit_kerja,nik,no_telepon,gaji_pokok"
KOL_B = "id,nip,nama,jabatan,unit_kerja,nik_enc,no_telepon_enc,gaji_pokok_enc"
def baris_a(r): return [dec(x) for x in r]
def baris_b(r):
    v = [dec(x) for x in r[:5]]; nip = v[1].strip()
    return v + [k.dekripsi(byt(r[5]), "nik", nip), k.dekripsi(byt(r[6]), "no_telepon", nip), k.dekripsi(byt(r[7]), "gaji_pokok", nip)]

def P1(s, c, x):
    if s == "A": return [baris_a(r) for r in c.execute(f"SELECT {KOL_A} FROM pegawai WHERE id=$1", (x,))[1]]
    return [baris_b(r) for r in c.execute(f"SELECT {KOL_B} FROM pegawai WHERE id=$1", (x,))[1]]
def P2(s, c, nik):
    if s == "A": return [baris_a(r) for r in c.execute(f"SELECT {KOL_A} FROM pegawai WHERE nik=$1", (nik,))[1]]
    if s == "Bb": return [baris_b(r) for r in c.execute(f"SELECT {KOL_B} FROM pegawai WHERE nik_bidx=$1", (k.blind_index(nik),))[1]]
    # Bc: tanpa blind index -> ambil semua NIK terenkripsi, dekripsi SEMUANYA, cocokkan di aplikasi (tanpa berhenti di temuan pertama)
    cocok = [dec(r[0]) for r in c.execute("SELECT id,nip,nik_enc FROM pegawai")[1] if k.dekripsi(byt(r[2]), "nik", dec(r[1]).strip()) == nik]
    return [baris_b(r) for i in cocok for r in c.execute(f"SELECT {KOL_B} FROM pegawai WHERE id=$1", (i,))[1]]
def P3(s, c, x):
    kol = KOL_A if s == "A" else KOL_B; f = baris_a if s == "A" else baris_b
    return [f(r) for r in c.execute(f"SELECT {kol} FROM pegawai WHERE id > $1 ORDER BY id LIMIT 50", (x,))[1]]
def P4(s, c, row):
    _, nip, nama, jab, unit, nik, hp, gaji, _ = row
    if s == "A":
        return c.execute("INSERT INTO pegawai (nip,nama,jabatan,unit_kerja,nik,no_telepon,gaji_pokok) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id",
                         (nip, nama, jab, unit, nik, hp, gaji))[1]
    return c.execute("INSERT INTO pegawai (nip,nama,jabatan,unit_kerja,nik_enc,nik_bidx,no_telepon_enc,gaji_pokok_enc) VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id",
                     (nip, nama, jab, unit, k.enkripsi(nik, "nik", nip), k.blind_index(nik), k.enkripsi(hp, "no_telepon", nip), k.enkripsi(gaji, "gaji_pokok", nip)))[1]
FUNGSI = dict(P1=P1, P2=P2, P3=P3, P4=P4)

def ukur(fungsi, s, c, masukan, simpan):
    out = []
    for x in masukan:
        k.ns = 0; t0 = time.perf_counter_ns()
        hasil = fungsi(s, c, x)
        dt = time.perf_counter_ns() - t0
        if not hasil: raise SystemExit(f"hasil kosong: {s} {fungsi.__name__} {x}")   # setiap permintaan uji harus menemukan data
        out.append((dt / 1e6, k.ns / 1e6))
    return out if simpan else None

def p95(a):
    a = sorted(a); return a[max(0, -(-95 * len(a) // 100) - 1)]          # nearest-rank, rumus 2.8

if __name__ == "__main__":
    env = lingkungan(); print("Lingkungan:", json.dumps(env, ensure_ascii=False))
    A0 = pq.Conn(config.dsn(config.DB_A))
    N = int(dec(A0.execute("SELECT count(*) FROM pegawai WHERE id <= $1", (config.N,))[1][0][0]))
    NIK = [dec(r[0]) for r in A0.execute("SELECT nik FROM pegawai WHERE id <= $1 ORDER BY id", (config.N,))[1]]; A0.close()
    print(f"Data: {N} baris | PUTARAN={PUTARAN} ULANG={ULANG} PEMANASAN={PEMANASAN} ULANG_P2C={ULANG_P2C} SEED={SEED}")
    t_all = time.time(); seq_baru = [0]
    def data_baru(rnd, n):
        rows = []
        for _ in range(n):
            seq_baru[0] += 1; r = gen_pegawai.buat_baris(rnd, 0, set(), set(), prov="99")
            r[1] = "2099" + f"{seq_baru[0]:014d}"; rows.append(r)   # NIP & NIK (provinsi 99) dijamin tidak bentrok dengan data awal
        return rows
    for p in range(1, PUTARAN + 1):
        rnd = random.Random(SEED * 100 + p)
        urut_ab = ["A", "B"] if p % 2 else ["B", "A"]
        urut_p2 = ["A", "Bb", "Bc"] if p % 2 else ["Bc", "Bb", "A"]
        # masukan SAMA untuk semua skenario dalam satu putaran
        masuk = dict(P1=[rnd.randint(1, N) for _ in range(PEMANASAN + ULANG)],
                     P2=[rnd.choice(NIK) for _ in range(PEMANASAN + ULANG)],
                     P3=[rnd.randint(0, N - 50) for _ in range(PEMANASAN + ULANG)],
                     P4=data_baru(rnd, PEMANASAN + ULANG))
        con = {"A": pq.Conn(config.dsn(config.DB_A)), "B": pq.Conn(config.dsn(config.DB_B))}
        for pk in ("P1", "P2", "P3", "P4"):
            for s in (urut_p2 if pk == "P2" else urut_ab):
                c = con[s[0]]; n_ukur = ULANG_P2C if s == "Bc" else ULANG; n_panas = min(PEMANASAN, 2) if s == "Bc" else PEMANASAN
                xs = masuk[pk]
                ukur(FUNGSI[pk], s, c, xs[:n_panas], False)                       # pemanasan: dibuang
                hasil = ukur(FUNGSI[pk], s, c, xs[n_panas:n_panas + n_ukur], True)
                f = gzip.open(os.path.join(RAW, f"{s}_{pk}_r{p}.csv.gz"), "wt")
                f.write("total_ms,kripto_ms\n" + "\n".join(f"{a:.4f},{b:.4f}" for a, b in hasil) + "\n"); f.close()
                tot = [a for a, _ in hasil]
                print(f"putaran {p}/{PUTARAN} | {pk} | {s:<2} | n={len(tot):<5} | rata-rata {statistics.mean(tot):8.3f} ms | median {statistics.median(tot):8.3f} ms | p95 {p95(tot):8.3f} ms", flush=True)
        # pemulihan kondisi: hapus baris hasil uji tambah data, lalu VACUUM, supaya ukuran tabel kembali sama
        for s, c in con.items():
            c.execute("DELETE FROM pegawai WHERE id > $1", (config.N,)); c.execute("VACUUM ANALYZE pegawai"); c.close()
    json.dump(dict(lingkungan=env, N=N, PUTARAN=PUTARAN, ULANG=ULANG, PEMANASAN=PEMANASAN, ULANG_P2C=ULANG_P2C, SEED=SEED,
                   durasi_detik=round(time.time() - t_all, 1)), open(os.path.join(config.RESULTS, "bench_meta.json"), "w"), indent=1, ensure_ascii=False)
    print(f"Selesai dalam {time.time() - t_all:.0f} dtk. Data mentah: bench/raw/")
