"""Pembuat data dummy kepegawaian (tanpa data asli). Seed tetap -> data bisa dibuat ulang persis sama.
NIK 16 digit: kode provinsi(2) + kab/kota(2) + kecamatan(2) + tanggal lahir DDMMYY (perempuan: DD+40) + nomor urut(4).
NIP 18 digit: tanggal lahir YYYYMMDD + TMT YYYYMM + jenis kelamin(1) + nomor urut(3).
Kode provinsi 99 sengaja TIDAK dipakai, supaya bisa dipakai untuk NIK baru saat uji tambah data dan uji 'NIK tidak ada'."""
import csv, random, sys

PROV = ["11","12","13","14","15","16","17","18","19","21","31","32","33","34","35","36","51","52","53",
        "61","62","63","64","65","71","72","73","74","75","76","81","82","91","92","94"]
DEPAN = ["Agus","Budi","Citra","Dewi","Eko","Fitri","Gilang","Hana","Indra","Joko","Kartika","Lestari","Made","Nur",
         "Putri","Rizky","Sari","Teguh","Utami","Wahyu","Yusuf","Zahra","Andi","Bayu","Dian","Fajar","Galih","Intan",
         "Rina","Siti","Taufik","Yogi","Ayu","Bagus","Desi","Hendra","Ratna","Arif","Novi","Ilham"]
BELAKANG = ["Santoso","Wijaya","Saputra","Lestari","Pratama","Hidayat","Nugroho","Kusuma","Siregar","Nasution",
            "Simanjuntak","Rahman","Setiawan","Susanto","Gunawan","Halim","Purnomo","Wibowo","Hasibuan","Harahap",
            "Utomo","Permana","Ramadhan","Maulana","Firmansyah","Putra","Sembiring","Tanjung","Lubis","Marpaung"]
JABATAN = ["Analis Kepegawaian","Pranata Komputer","Arsiparis","Bendahara","Pengadministrasi Umum","Kepala Seksi",
           "Kepala Subbagian","Kepala Bidang","Auditor","Perencana","Pengelola Keuangan","Analis Kebijakan"]
UNIT = ["Sekretariat","Bidang Mutasi","Bidang Pengembangan SDM","Bidang Informasi Kepegawaian","Subbagian Keuangan",
        "Subbagian Umum","Inspektorat","Bidang Perencanaan","Bidang Data dan Informasi","Bagian Hukum"]
AWAL_HP = ["0811","0812","0813","0821","0822","0852","0853","0855","0856","0857","0858","0877","0878",
           "0881","0882","0895","0896","0897","0898","0899"]

def buat_baris(rnd, i, nik_set, nip_set, prov=None):
    pr = rnd.random() < 0.5
    th, bl, tg = rnd.randint(1965, 2001), rnd.randint(1, 12), rnd.randint(1, 28)
    while True:
        nik = (prov or rnd.choice(PROV)) + f"{rnd.randint(1,20):02d}{rnd.randint(1,30):02d}" \
              + f"{tg + (40 if pr else 0):02d}{bl:02d}{th % 100:02d}" + f"{rnd.randint(1,9999):04d}"
        if nik not in nik_set: nik_set.add(nik); break
    while True:
        nip = f"{th}{bl:02d}{tg:02d}" + f"{rnd.randint(max(th+20, 1990), 2025)}{rnd.randint(1,12):02d}" \
              + ("2" if pr else "1") + f"{rnd.randint(1,999):03d}"
        if nip not in nip_set: nip_set.add(nip); break
    nama = f"{rnd.choice(DEPAN)} {rnd.choice(BELAKANG)}"
    hp = rnd.choice(AWAL_HP) + "".join(rnd.choice("0123456789") for _ in range(rnd.choice((7, 8))))
    gaji = rnd.randint(17000, 65000) * 100           # Rp1.700.000 - Rp6.500.000
    return [i, nip, nama, rnd.choice(JABATAN), rnd.choice(UNIT), nik, hp, gaji, "2026-01-01 00:00:00"]

def gen(n, path, seed=2026):
    rnd = random.Random(seed); nik_set, nip_set = set(), set()
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        for i in range(1, n + 1): w.writerow(buat_baris(rnd, i, nik_set, nip_set))
    return n

if __name__ == "__main__":
    print(gen(int(sys.argv[1]), sys.argv[2]), "baris ditulis ke", sys.argv[2])
