"""Analisis hasil pengukuran: rata-rata, median, p95 (nearest-rank), selisih persen, kestabilan antarputaran,
uji Mann-Whitney U, uji Kruskal-Wallis, dan Cliff's delta. Tanpa SciPy (rumus ditulis langsung, pendekatan normal
dengan koreksi ties). Hasil: results/ringkasan.json dan results/fig/*.png (jika matplotlib ada)."""
import glob, gzip, json, math, os, re, statistics, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")); import config
RAW = os.path.join(config.ROOT, "bench", "raw"); FIG = os.path.join(config.RESULTS, "fig"); os.makedirs(FIG, exist_ok=True)
ALPHA = 0.05

data = {}; per_putaran = {}
for f in sorted(glob.glob(os.path.join(RAW, "*.csv.gz"))):
    s, pk, p = re.match(r"(\w+?)_(P\d)_r(\d+)\.csv\.gz", os.path.basename(f)).groups()
    rows = [tuple(map(float, ln.split(","))) for ln in gzip.open(f, "rt").read().split("\n")[1:] if ln]
    data.setdefault((s, pk), []).extend(rows); per_putaran.setdefault((s, pk), {})[int(p)] = [a for a, _ in rows]

def p95(a): a = sorted(a); return a[max(0, math.ceil(0.95 * len(a)) - 1)]
def ranks(vals):
    """peringkat rata-rata untuk nilai kembar; kembalikan peringkat dan faktor koreksi ties sum(t^3 - t)"""
    order = sorted(range(len(vals)), key=vals.__getitem__); r = [0.0] * len(vals); tie = 0; i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]: j += 1
        for q in range(i, j + 1): r[order[q]] = (i + j) / 2 + 1
        t = j - i + 1; tie += t ** 3 - t; i = j + 1
    return r, tie
def mann_whitney(x, y):
    n1, n2 = len(x), len(y); r, tie = ranks(list(x) + list(y)); R1 = sum(r[:n1])
    U1 = R1 - n1 * (n1 + 1) / 2                                   # rumus 2.10
    mu = n1 * n2 / 2; N = n1 + n2
    sd = math.sqrt(n1 * n2 / 12 * ((N + 1) - tie / (N * (N - 1))))
    z = (U1 - mu - math.copysign(0.5, U1 - mu)) / sd if sd else 0.0   # koreksi kontinuitas
    p = math.erfc(abs(z) / math.sqrt(2))                          # dua sisi
    delta = 2 * U1 / (n1 * n2) - 1                                # Cliff's delta (rumus 2.11): P(x>y) - P(x<y)
    return dict(U=round(U1, 1), z=round(z, 2), p=p, cliffs_delta=round(delta, 3))
def kruskal(groups):
    allv = [v for g in groups for v in g]; N = len(allv); r, tie = ranks(allv); H = 0; i = 0
    for g in groups: Rg = sum(r[i:i + len(g)]); H += Rg ** 2 / len(g); i += len(g)
    H = 12 / (N * (N + 1)) * H - 3 * (N + 1); H /= (1 - tie / (N ** 3 - N))
    df = len(groups) - 1
    p = math.exp(-H / 2) if df == 2 else None                     # survival chi-kuadrat df=2 = exp(-H/2)
    return dict(H=round(H, 1), df=df, p=p)
def fp(p): return "< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")
def ringkas(key):
    tot = [a for a, _ in data[key]]; kr = [b for _, b in data[key]]
    med = [statistics.median(v) for _, v in sorted(per_putaran[key].items())]
    cv = statistics.pstdev(med) / statistics.mean(med) * 100 if len(med) > 1 else 0.0
    return dict(n=len(tot), rata=statistics.mean(tot), median=statistics.median(tot), p95=p95(tot), p99=sorted(tot)[math.ceil(.99*len(tot))-1],
                kripto_rata=statistics.mean(kr), porsi_kripto_persen=statistics.mean(kr) / statistics.mean(tot) * 100,
                median_per_putaran=[round(m, 4) for m in med], cv_median_persen=cv)

hasil = dict(meta=json.load(open(os.path.join(config.RESULTS, "bench_meta.json"))), kelompok={}, rm1={}, rm2={})
for key in sorted(data): hasil["kelompok"][f"{key[0]}_{key[1]}"] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in ringkas(key).items()}
G = hasil["kelompok"]

print("== Rumusan masalah 1: A (tanpa enkripsi) vs B (AES-256-GCM)  [waktu dalam ms]")
print(f"{'Pekerjaan':<10}{'n':>6}{'rata A':>9}{'rata B':>9}{'Δ rata':>9}{'p95 A':>9}{'p95 B':>9}{'Δ p95':>9}{'kripto B':>10}{'p':>10}{'δ':>8}")
for pk in ("P1", "P3", "P4"):
    a, b = G[f"A_{pk}"], G[f"B_{pk}"]; uji = mann_whitney([x for x, _ in data[("B", pk)]], [x for x, _ in data[("A", pk)]])
    r = dict(delta_rata_persen=(b["rata"] - a["rata"]) / a["rata"] * 100, delta_p95_persen=(b["p95"] - a["p95"]) / a["p95"] * 100, **uji,
             keputusan="H0 ditolak" if uji["p"] < ALPHA else "H0 gagal ditolak")
    hasil["rm1"][pk] = r
    print(f"{pk:<10}{a['n']:>6}{a['rata']:>9.3f}{b['rata']:>9.3f}{r['delta_rata_persen']:>8.1f}%{a['p95']:>9.3f}{b['p95']:>9.3f}{r['delta_p95_persen']:>8.1f}%"
          f"{b['porsi_kripto_persen']:>9.1f}%{fp(uji['p']):>10}{uji['cliffs_delta']:>8.2f}")

print("\n== Rumusan masalah 2: cari NIK (P2)")
print(f"{'Cara pencarian':<32}{'n':>6}{'rata':>11}{'median':>11}{'p95':>11}")
nama = {"A": "(a) kolom biasa, indeks B-tree", "Bb": "(b) blind index", "Bc": "(c) tanpa blind index"}
for s in ("A", "Bb", "Bc"):
    g = G[f"{s}_P2"]; print(f"{nama[s]:<32}{g['n']:>6}{g['rata']:>11.3f}{g['median']:>11.3f}{g['p95']:>11.3f}")
grp = {s: [x for x, _ in data[(s, "P2")]] for s in ("A", "Bb", "Bc")}
kw = kruskal(list(grp.values())); hasil["rm2"]["kruskal_wallis"] = dict(kw, keputusan="H0 ditolak" if kw["p"] < ALPHA else "H0 gagal ditolak")
print(f"Kruskal-Wallis: H = {kw['H']}, df = {kw['df']}, p {fp(kw['p'])}")
a_bonf = ALPHA / 3; hasil["rm2"]["alpha_bonferroni"] = a_bonf
for x, y in (("Bb", "A"), ("Bc", "Bb"), ("Bc", "A")):
    u = mann_whitney(grp[x], grp[y]); u["berbeda"] = u["p"] < a_bonf; hasil["rm2"][f"{x}_vs_{y}"] = u
    print(f"  {x:>2} vs {y:<2}: p {fp(u['p'])}, Cliff's δ = {u['cliffs_delta']:.2f}, rasio rata-rata = {G[f'{x}_P2']['rata']/G[f'{y}_P2']['rata']:.1f}x")

print("\n== Kestabilan antarputaran (koefisien variasi median, batas 10%)")
for key, g in G.items(): print(f"  {key:<7} CV = {g['cv_median_persen']:5.1f}%  {'OK' if g['cv_median_persen'] <= 10 else 'PERLU DICEK'}   median/putaran: {g['median_per_putaran']}")
json.dump(hasil, open(os.path.join(config.RESULTS, "ringkasan.json"), "w"), indent=1, ensure_ascii=False, default=float)

try:
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
except ImportError:
    print("matplotlib tidak ada: grafik dilewati"); sys.exit(0)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
CA, CB, CC = "#2F6EA5", "#C05621", "#2F855A"
lbl = {"P1": "P1 Baca satu data", "P3": "P3 Tampil daftar 50", "P4": "P4 Tambah data"}
fig, ax = plt.subplots(1, 3, figsize=(10, 3.4))
for i, pk in enumerate(("P1", "P3", "P4")):
    bp = ax[i].boxplot([[x for x, _ in data[("A", pk)]], [x for x, _ in data[("B", pk)]]], tick_labels=["A\ntanpa enkripsi", "B\nAES-256-GCM"],
                       showfliers=False, patch_artist=True, widths=.5, medianprops=dict(color="black"))
    for patch, col in zip(bp["boxes"], (CA, CB)): patch.set_facecolor(col); patch.set_alpha(.55)
    ax[i].set_title(lbl[pk]); ax[i].set_ylabel("waktu respons (ms)" if i == 0 else ""); ax[i].grid(axis="y", alpha=.3)
fig.suptitle("Sebaran waktu respons (kotak = kuartil, garis = median; pencilan tidak ditampilkan)", fontsize=10); fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig_boxplot_rm1.png"), dpi=200); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.5, 3.4)); xs = range(3); w = .2
for j, (s, met, col, hatch) in enumerate((("A", "rata", CA, ""), ("B", "rata", CB, ""), ("A", "p95", CA, "//"), ("B", "p95", CB, "//"))):
    vals = [G[f"{s}_{pk}"][met] for pk in ("P1", "P3", "P4")]
    bars = ax.bar([x + (j - 1.5) * w for x in xs], vals, w, color=col, alpha=.85 if met == "rata" else .45, hatch=hatch, label=f"{s} {'rata-rata' if met=='rata' else 'p95'}")
    for bx, v in zip(bars, vals): ax.text(bx.get_x() + bx.get_width() / 2, v, f"{v:.2f}", ha="center", va="bottom", fontsize=7)
ax.set_xticks(list(xs)); ax.set_xticklabels([lbl[p] for p in ("P1", "P3", "P4")]); ax.set_ylabel("ms"); ax.legend(fontsize=8, ncol=4, frameon=False, loc="upper left")
ax.set_title("Rata-rata dan p95 waktu respons, A vs B"); ax.grid(axis="y", alpha=.3); fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_rata_p95_rm1.png"), dpi=200); plt.close(fig)

fig, ax = plt.subplots(figsize=(7.5, 3)); names = [nama[s] for s in ("A", "Bb", "Bc")]; vals = [G[f"{s}_P2"]["median"] for s in ("A", "Bb", "Bc")]
bars = ax.barh(names, vals, color=(CA, CB, CC)); ax.set_xscale("log"); ax.invert_yaxis(); ax.set_xlabel("median waktu pencarian (ms, skala log)")
for bx, v in zip(bars, vals): ax.text(v * 1.1, bx.get_y() + bx.get_height() / 2, f"{v:,.2f} ms".replace(",", "#").replace(".", ",").replace("#", "."), va="center", fontsize=9)
ax.set_title("P2 Cari berdasarkan NIK"); ax.grid(axis="x", alpha=.3); fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_p2_rm2.png"), dpi=200); plt.close(fig)
print("Grafik: results/fig/")
