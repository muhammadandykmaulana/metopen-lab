"""Uji fungsional (black box) sebelum pengukuran waktu. Pengukuran waktu tidak ada artinya kalau hasilnya salah.
Nomor uji sama dengan Tabel 5.1 pada outline. Hasil: results/uji_fungsional.json"""
import json, os, random, re, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import config, pq
from kripto import Kripto, InvalidTag

k = Kripto(*config.kunci()); A = pq.Conn(config.dsn(config.DB_A)); B = pq.Conn(config.dsn(config.DB_B))
rnd = random.Random(7); hasil = []
def t(v): return v.decode() if isinstance(v, bytes) else v
def b(v): return pq.dec(v, "bytea")
def baris_a(i):
    r = A.execute("SELECT nip,nik,no_telepon,gaji_pokok FROM pegawai WHERE id=$1", (i,))[1][0]; return [t(x).strip() for x in r]
def baris_b(i):
    r = B.execute("SELECT nip,nik_enc,no_telepon_enc,gaji_pokok_enc FROM pegawai WHERE id=$1", (i,))[1][0]
    nip = t(r[0]).strip(); return [nip, k.dekripsi(b(r[1]), "nik", nip), k.dekripsi(b(r[2]), "no_telepon", nip), k.dekripsi(b(r[3]), "gaji_pokok", nip)]
def catat(no, nama, harapan, aktual, ok):
    hasil.append(dict(no=no, skenario=nama, harapan=harapan, aktual=aktual, status="Valid" if ok else "Tidak Valid"))
    print(f"  [{'LULUS' if ok else 'GAGAL'}] {no}. {nama}\n          -> {aktual}")

N = int(t(A.execute("SELECT count(*) FROM pegawai")[1][0][0]))
nip1, nik1, hp1, g1 = baris_a(1); nip2 = baris_a(2)[0]

c = k.enkripsi(nik1, "nik", nip1)
catat(1, "Enkripsi lalu dekripsi NIK", "Hasil dekripsi sama persis dengan NIK asli",
      f"panjang ciphertext {len(c)} byte; hasil dekripsi {'sama' if k.dekripsi(c,'nik',nip1)==nik1 else 'BEDA'}", k.dekripsi(c, "nik", nip1) == nik1)

c2 = k.enkripsi(nik1, "nik", nip1)
catat(2, "Enkripsi NIK yang sama dua kali", "Dua ciphertext berbeda (nonce acak)",
      f"ciphertext 1 {c.hex()[:16]}..., ciphertext 2 {c2.hex()[:16]}...", c != c2)

rusak = bytearray(c); rusak[20] ^= 0x01
try: k.dekripsi(bytes(rusak), "nik", nip1); ok, akt = False, "dekripsi TETAP berhasil"
except InvalidTag: ok, akt = True, "ditolak: InvalidTag"
catat(3, "Ubah 1 byte ciphertext lalu dekripsi", "Dekripsi ditolak (InvalidTag)", akt, ok)

enc1 = b(B.execute("SELECT nik_enc FROM pegawai WHERE id=1")[1][0][0])
try: k.dekripsi(enc1, "nik", nip2); ok, akt = False, "dekripsi TETAP berhasil"
except InvalidTag: ok, akt = True, "ditolak: InvalidTag (AAD berisi NIP baris asal)"
catat(4, "Pindahkan ciphertext NIK ke baris pegawai lain", "Dekripsi ditolak karena AAD tidak cocok", akt, ok)

i = rnd.randint(1, N); nip_i, nik_i = baris_a(i)[:2]
r = B.execute("SELECT id,nip,nik_enc FROM pegawai WHERE nik_bidx=$1", (k.blind_index(nik_i),))[1]
ok = len(r) == 1 and int(t(r[0][0])) == i and k.dekripsi(b(r[0][2]), "nik", t(r[0][1]).strip()) == nik_i
catat(5, "Cari NIK yang ada lewat blind index", "Tepat 1 data kembali dan isinya benar", f"{len(r)} baris kembali (id {i}), isi {'benar' if ok else 'SALAH'}", ok)

nik_x = "9901010101900001"
r = B.execute("SELECT id FROM pegawai WHERE nik_bidx=$1", (k.blind_index(nik_x),))[1]
catat(6, "Cari NIK yang tidak ada", "Tidak ada data kembali", f"{len(r)} baris kembali", len(r) == 0)

# 7: dump B tidak boleh memuat nilai asli. Kontrol positif: pemeriksaan yang sama pada dump A HARUS menemukan nilainya.
ENV = dict(os.environ, PGHOST=config.PGSOCK, PGPORT=config.PGPORT)
sampel = rnd.sample(range(1, N + 1), 1000); asli = [baris_a(j) for j in sampel]
def periksa_dump(db):
    path = os.path.join(config.RESULTS, f"dump_{db}.sql")
    subprocess.run(["pg_dump", "-U", "postgres", "-t", "pegawai", "-f", path, db], check=True, env=ENV)
    teks = open(path).read(); medan = set(); baris = []
    for ln in teks.split("\n"):
        if ln[:1].isdigit() and "\t" in ln: medan.update(ln.split("\t")); len(baris) < 5 and baris.append(ln)
    cuplikan = [ln for ln in teks.split("\n") if ln.startswith("COPY ")][:1] + baris
    open(os.path.join(config.RESULTS, f"cuplikan_dump_{db}.txt"), "w").write("\n".join(cuplikan) + "\n")
    # Nilai dianggap bocor jika muncul utuh sebagai satu kolom, ATAU terselip di dalam deretan angka mana pun di dump.
    runs = re.findall(r"\d{11,}", teks); sub = {}
    for L in (11, 12, 16):
        sub[L] = {r[i:i+L] for r in runs for i in range(len(r) - L + 1)} if db == config.DB_B else set()
    ada = lambda v: v in medan or v in sub.get(len(v), ())
    hit = dict(nik=sum(ada(a[1]) for a in asli), no_telepon=sum(ada(a[2]) for a in asli), gaji_pokok=sum(a[3] in medan for a in asli))
    os.remove(path); return hit
ha, hb = periksa_dump(config.DB_A), periksa_dump(config.DB_B)
ok = all(v == 1000 for v in ha.values()) and all(v == 0 for v in hb.values())
catat(7, "Periksa hasil pg_dump (1.000 sampel)", "Nilai asli tidak ditemukan di dump B (kontrol: ditemukan di dump A)",
      f"dump A: NIK {ha['nik']}, telepon {ha['no_telepon']}, gaji {ha['gaji_pokok']} | dump B: NIK {hb['nik']}, telepon {hb['no_telepon']}, gaji {hb['gaji_pokok']}", ok)

cocok = sum(baris_a(j) == baris_b(j) for j in sampel)
catat(8, "Bandingkan isi A dan B (1.000 baris acak)", "Setelah didekripsi, isi B sama dengan A", f"{cocok}/1000 baris sama", cocok == 1000)

nip_n = "209901012026011999"; nik_n = "9901010101900002"
nid = int(t(B.execute("INSERT INTO pegawai (nip,nama,jabatan,unit_kerja,nik_enc,nik_bidx,no_telepon_enc,gaji_pokok_enc) VALUES ($1,'Uji Fungsional','Analis Kepegawaian','Sekretariat',$2,$3,$4,$5) RETURNING id",
    (nip_n, k.enkripsi(nik_n, "nik", nip_n), k.blind_index(nik_n), k.enkripsi("081234567890", "no_telepon", nip_n), k.enkripsi(4250000, "gaji_pokok", nip_n)))[1][0][0]))
ok = baris_b(nid) == [nip_n, nik_n, "081234567890", "4250000"]
B.execute("DELETE FROM pegawai WHERE id=$1", (nid,))
catat(9, "Tambah data di B lalu baca kembali", "Data terbaca kembali dengan benar", f"id {nid} terbaca {'benar' if ok else 'SALAH'}, lalu dihapus lagi", ok)

lulus = sum(h["status"] == "Valid" for h in hasil)
print(f"\nHasil: {lulus}/{len(hasil)} uji valid")
json.dump(dict(lulus=lulus, total=len(hasil), uji=hasil), open(os.path.join(config.RESULTS, "uji_fungsional.json"), "w"), indent=1, ensure_ascii=False)
sys.exit(0 if lulus == len(hasil) else 1)
