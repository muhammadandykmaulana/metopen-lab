#!/usr/bin/env bash
# Memeriksa prasyarat sebelum mulai. Tidak mengubah apa pun.
ok=1; chk(){ if command -v "$1" >/dev/null 2>&1; then echo "  [ok]  $1 -> $(command -v $1)"; else echo "  [!!]  $1 TIDAK ADA: $2"; ok=0; fi; }
echo "== Perintah yang dibutuhkan"
chk python3 "pasang python3 (>= 3.11)"; chk psql "apt install postgresql-client-16"; chk pg_dump "apt install postgresql-client-16"
PGBIN=$(ls -d /usr/lib/postgresql/16/bin 2>/dev/null); if [ -n "$PGBIN" ]; then echo "  [ok]  PostgreSQL 16 di $PGBIN ($($PGBIN/postgres --version))"; else echo "  [!!]  PostgreSQL 16 belum terpasang (apt install postgresql-16)"; ok=0; fi
[ -e /usr/lib/x86_64-linux-gnu/libpq.so.5 ] || ldconfig -p | grep -q libpq.so.5 && echo "  [ok]  libpq.so.5" || { echo "  [!!]  libpq.so.5 tidak ada (apt install libpq5)"; ok=0; }
echo "== Python"; python3 - <<'PY'
import sys; print("  versi", sys.version.split()[0])
for m, wajib in (("cryptography", True), ("matplotlib", False)):
    try: mod = __import__(m); print(f"  [ok]  {m} {getattr(mod, '__version__', '')}")
    except Exception: print(f"  [{'!!' if wajib else '..'}]  {m} belum terpasang (pip install {m}){'' if wajib else '  -> opsional, hanya untuk grafik'}")
PY
echo "== Prosesor"
echo "  $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2 | xargs) | $(nproc) vCPU | RAM $(free -g | awk '/Mem:/{print $2}') GB"
if grep -qw aes /proc/cpuinfo; then echo "  [ok]  instruksi AES-NI tersedia (flag 'aes')"; else echo "  [..]  AES-NI TIDAK tersedia: AES akan jauh lebih lambat, catat di laporan"; fi
echo "== Port 5433 (harus bebas sebelum langkah 01)"; if (exec 3<>/dev/tcp/127.0.0.1/5433) 2>/dev/null; then echo "  [..]  port 5433 sudah dipakai (wajar jika klaster lab sudah berjalan)"; else echo "  [ok]  port 5433 bebas"; fi
echo "== Ruang disk bebas di /var/lib:"; df -h /var/lib | tail -1
echo; [ $ok -eq 1 ] && echo "Siap lanjut." || echo "Ada yang kurang: lengkapi dulu (lihat [!!])."
