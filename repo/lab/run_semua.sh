#!/usr/bin/env bash
# Jalur lengkap: siapkan data -> uji fungsional -> pengukuran -> analisis. Semua keluaran disimpan di ../log/
# Pakai:  source secrets/kunci.env && bash lab/run_semua.sh
set -euo pipefail
cd "$(dirname "$0")/.."; LOG="$(cd .. && pwd)/log"; mkdir -p "$LOG"
[ -n "${LAB_KUNCI_AES:-}" ] || { echo "Kunci belum dimuat: source secrets/kunci.env"; exit 1; }
echo "=== 1/4 Data dummy dan basis data A/B ===";   python3 tools/setup_db.py        2>&1 | tee "$LOG/01_setup.txt"
echo "=== 2/4 Uji fungsional (black box) ===";      python3 tests/uji_fungsional.py   2>&1 | tee "$LOG/02_uji_fungsional.txt"
echo "=== 3/4 Pengukuran waktu respons ===";        python3 bench/run_bench.py        2>&1 | tee "$LOG/03_bench.txt"
echo "=== 4/4 Analisis statistik dan grafik ===";   python3 bench/analisis.py         2>&1 | tee "$LOG/04_analisis.txt"
echo "SELESAI. Ringkasan: results/ringkasan.json, grafik: results/fig/"
