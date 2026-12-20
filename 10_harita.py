import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

BETALAR = [0.01, 0.05, 0.10]   # enflasyonun reel faize tepkisi: üç farklı varsayım
TEKRAR = 2000
rng = np.random.default_rng(42)   # 07 dosyasıyla aynı tohum: aynı güven aralıkları

# ---------------------------------------------------------------
# 1) Veri ve her dönem için rho, phi ve phi'nin güven aralığı
#    (07_guven_araligi.py ile aynı hesap)
# ---------------------------------------------------------------
con = sqlite3.connect("faiz.db")
df = pd.read_sql("""
    WITH g AS (
        SELECT tarih,
               faiz AS r,
               LAG(faiz) OVER (ORDER BY tarih) AS r_onceki,
               enf_yillik,
               beklenti
        FROM analiz
    )
    SELECT d.ad AS donem, g.*
    FROM g
    JOIN donemler AS d ON g.tarih BETWEEN d.baslangic AND d.bitis
    WHERE g.r_onceki IS NOT NULL
    ORDER BY g.tarih
""", con)
con.close()


def katsayilar(X, y):
    (b0, b1, b2), *_ = np.linalg.lstsq(X, y, rcond=None)
    return np.array([b0, b1, b2])


def tahmin_ve_aralik(g, sutun):
    v = g.dropna(subset=[sutun])
    n = len(v)
    if n < 12:
        return None
    X = np.column_stack([np.ones(n), v["r_onceki"], v[sutun]])
    y = v["r"].to_numpy()
    b = katsayilar(X, y)
    rho, phi = b[1], b[2] / (1 - b[1])
    tahmin = X @ b
    hata = y - tahmin
    philer = []
    for _ in range(TEKRAR):
        bb = katsayilar(X, tahmin + rng.choice(hata, size=n, replace=True))
        philer.append(bb[2] / (1 - bb[1]))
    alt, ust = np.percentile(philer, [2.5, 97.5])
    return rho, phi, alt, ust


noktalar = []   # (ölçü, dönem, rho, phi, alt, ust)
for olcu, sutun in [("gerçekleşen", "enf_yillik"), ("beklenti", "beklenti")]:
    for donem, g in df.groupby("donem"):
        s = tahmin_ve_aralik(g, sutun)
        if s:
            noktalar.append((olcu, donem.split(")")[0], *s))


# ---------------------------------------------------------------
# 2) Kararlılık bölgesi: verilen (phi, rho, beta) için sistemin durumu
#    lambda^2 - T*lambda + D = 0
#    T = rho + 1 + beta - (1 - rho)*phi*beta,   D = rho*(1 + beta)
#    0 = kararsız, 1 = kararlı (düz), 2 = kararlı (salınımlı)
# ---------------------------------------------------------------
def bolge(phi, rho, beta):
    T = rho + 1 + beta - (1 - rho) * phi * beta
    D = rho * (1 + beta)
    disk = T ** 2 - 4 * D
    karmasik = disk < 0
    kok = np.sqrt(np.abs(disk))
    buyuk = np.where(karmasik, np.sqrt(np.abs(D)),
                     np.maximum(np.abs((T + kok) / 2), np.abs((T - kok) / 2)))
    sonuc = np.where(buyuk < 1, np.where(karmasik, 2, 1), 0)
    return sonuc


ADLAR = {0: "kararsız", 1: "kararlı (düz)", 2: "kararlı (salınımlı)"}

# ---------------------------------------------------------------
# 3) Tablo
# ---------------------------------------------------------------
print("Her dönemin bölgesi (üç farklı β varsayımıyla):")
print(f"{'Ölçü':<13}{'Dönem':<7}{'ρ':>7}{'φ':>7}{'φ %95 aralık':>18}   "
      + "".join(f"β={b:<19}" for b in BETALAR))
print("-" * 120)
for olcu, donem, rho, phi, alt, ust in noktalar:
    durumlar = "".join(f"{ADLAR[int(bolge(phi, rho, b))]:<21}" for b in BETALAR)
    dis = "" if (-1.0 <= phi <= 3.5 and 0 <= rho < 1) else "  (haritanın dışında)"
    print(f"{olcu:<13}{donem:<7}{rho:>7.3f}{phi:>7.2f}"
          f"{f'[{alt:.2f}, {ust:.2f}]':>18}   {durumlar}{dis}")

# ---------------------------------------------------------------
# 4) Harita: üç panel, her biri bir beta varsayımı
# ---------------------------------------------------------------
MAVI, TURUNCU, GRI, SIYAH = "#2a78d6", "#eb6834", "#52514e", "#0b0b0b"
BOLGE_RENK = ListedColormap(["#dcdad4", "#f4f8fd", "#dff3ea"])
plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#b5b4ae"})

phi_eks = np.linspace(-1.0, 3.5, 451)
rho_eks = np.linspace(0.0, 0.999, 400)
PHI, RHO = np.meshgrid(phi_eks, rho_eks)

fig, eksenler = plt.subplots(1, 3, figsize=(15, 5.8), sharey=True)
for ax, beta in zip(eksenler, BETALAR):
    ax.pcolormesh(PHI, RHO, bolge(PHI, RHO, beta), cmap=BOLGE_RENK,
                  vmin=-0.5, vmax=2.5, shading="auto", rasterized=True)
    ax.axvline(1, color=SIYAH, lw=1.2, ls="--")
    ax.text(1.05, 0.02, "φ = 1", color=SIYAH, fontsize=9, va="bottom")

    for olcu, donem, rho, phi, alt, ust in noktalar:
        if not (-1.0 <= phi <= 3.5 and 0 <= rho < 1):
            continue   # haritanın dışında kalan tahmin (tabloda görünür)
        renk, isaret = (MAVI, "o") if olcu == "gerçekleşen" else (TURUNCU, "s")
        ax.plot([alt, ust], [rho, rho], color=renk, lw=1.5, alpha=0.8)
        ax.plot(phi, rho, marker=isaret, ms=8, color=renk,
                markeredgecolor="white", markeredgewidth=1.2, zorder=5)
        if olcu == "gerçekleşen":
            ax.text(phi, rho + 0.025, donem, color=SIYAH, fontsize=8.5,
                    ha="center", va="bottom", zorder=6)
        else:
            ax.text(phi, rho - 0.03, donem, color=SIYAH, fontsize=8.5,
                    ha="center", va="top", zorder=6)

    ax.set_xlim(-1.0, 3.5)
    ax.set_ylim(0, 1)
    ax.set_xticks([-1, 0, 1, 2, 3])
    ax.set_title(f"β = {beta}", loc="left", fontsize=10, pad=14)
    ax.set_xlabel("φ: enflasyona tepki")
eksenler[0].set_ylabel("ρ: faiz yumuşatma")

lejant = [
    Patch(facecolor="#dcdad4", label="Kararsız bölge"),
    Patch(facecolor="#f4f8fd", edgecolor="#b5b4ae", label="Kararlı (düz yakınsama)"),
    Patch(facecolor="#dff3ea", label="Kararlı (salınımlı yakınsama)"),
    Line2D([], [], color=MAVI, marker="o", lw=1.5, markeredgecolor="white",
           label="Dönem tahmini, gerçekleşen enflasyonla (%95 aralık)"),
    Line2D([], [], color=TURUNCU, marker="s", lw=1.5, markeredgecolor="white",
           label="Dönem tahmini, beklenen enflasyonla (%95 aralık)"),
]
fig.legend(handles=lejant, loc="lower center", ncol=3, frameon=False,
           bbox_to_anchor=(0.5, 0.0), fontsize=9)
fig.suptitle("Kararlılık haritası: TCMB'nin dört rejimi, faiz–enflasyon sisteminin hangi bölgesindeydi?",
             x=0.01, ha="left", fontweight="bold", fontsize=12)
fig.text(0.01, 0.905,
         "Dönemler: 1) 2010–2017   2) 2018–2021/08   3a) 2021/09–2023/05   3b) 2023/06 sonrası",
         fontsize=9, color=GRI)
fig.text(0.99, 0.905, "Kaynak: TCMB EVDS. Hesaplamalar yazara aittir.",
         fontsize=8, color=GRI, ha="right")
plt.tight_layout(rect=(0, 0.11, 1, 0.9))
plt.savefig("grafik_5_harita.png", dpi=200)
print("\nKaydedildi: grafik_5_harita.png")