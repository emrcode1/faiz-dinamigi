import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt

TEKRAR = 2000
rng = np.random.default_rng(42)   # 07 ve 10 dosyalarıyla aynı güven aralıkları

# 1) Veri (06 dosyasıyla aynı sorgu)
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
""", con, parse_dates=["tarih"])
con.close()


def katsayilar(X, y):
    (b0, b1, b2), *_ = np.linalg.lstsq(X, y, rcond=None)
    return np.array([b0, b1, b2])


# 2) Her dönem ve her enflasyon ölçüsü için: rho, phi, c, güven aralığı
#    ve HEDEF FAİZ = c + phi * enflasyon
sonuc = []                       # (ölçü, dönem, phi, alt, ust)
df["hedef_enf_yillik"] = np.nan
df["hedef_beklenti"] = np.nan

for sutun in ["enf_yillik", "beklenti"]:
    for donem, g in df.groupby("donem"):
        v = g.dropna(subset=[sutun])
        n = len(v)
        if n < 12:
            continue
        X = np.column_stack([np.ones(n), v["r_onceki"], v[sutun]])
        y = v["r"].to_numpy()
        b = katsayilar(X, y)
        rho, phi, c = b[1], b[2] / (1 - b[1]), b[0] / (1 - b[1])

        df.loc[v.index, "hedef_" + sutun] = c + phi * v[sutun]

        tahmin = X @ b
        hata = y - tahmin
        philer = []
        for _ in range(TEKRAR):
            bb = katsayilar(X, tahmin + rng.choice(hata, size=n, replace=True))
            philer.append(bb[2] / (1 - bb[1]))
        alt, ust = np.percentile(philer, [2.5, 97.5])
        sonuc.append((sutun, donem.split(")")[0], phi, alt, ust))

# 3) Grafik
MAVI, TURUNCU, YESIL, GRI, SIYAH = "#2a78d6", "#eb6834", "#1baf7a", "#52514e", "#0b0b0b"
plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#b5b4ae", "axes.grid": True,
    "grid.color": "#e6e5e1", "grid.linewidth": 0.8,
})
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8.5),
                               gridspec_kw={"height_ratios": [2, 1.1]})

# Üst panel: gerçek faiz ve kuralın hedef faizi
for i, (donem, g) in enumerate(df.groupby("donem")):
    ax1.plot(g["tarih"], g["hedef_enf_yillik"], color=TURUNCU, lw=1.8,
             label="Hedef faiz, gerçekleşen enflasyonla" if i == 0 else None)
    ax1.plot(g["tarih"], g["hedef_beklenti"], color=YESIL, lw=1.8,
             label="Hedef faiz, beklenen enflasyonla" if i == 0 else None)
    if i > 0:
        ax1.axvline(g["tarih"].iloc[0], color=GRI, lw=1, ls="--", alpha=0.6)
ax1.plot(df["tarih"], df["r"], color=MAVI, lw=2.2, label="Gerçek politika faizi")
ax1.set_ylim(0, 80)
ax1.set_ylabel("%")
ax1.set_title("Taylor kuralı: gerçek faiz ve kuralın hedeflediği faiz  (hedef = c + φ·π)",
              loc="left", fontweight="bold")
ax1.legend(frameon=False, loc="upper left")

# Alt panel: her dönemin phi tahmini ve %95 güven aralığı
donemler = sorted({d for _, d, *_ in sonuc})
konum = {d: i for i, d in enumerate(donemler)}
for sutun, d, phi, alt, ust in sonuc:
    renk, isaret, kayma = ((TURUNCU, "o", -0.12) if sutun == "enf_yillik"
                           else (YESIL, "s", 0.12))
    x = konum[d] + kayma
    ax2.plot([x, x], [alt, ust], color=renk, lw=2)
    ax2.plot(x, phi, marker=isaret, ms=8, color=renk,
             markeredgecolor="white", markeredgewidth=1.2)
    ax2.text(x + 0.06, phi, f"{phi:.2f}".replace(".", ","), fontsize=9,
             color=SIYAH, va="center")
ax2.axhline(1, color=SIYAH, lw=1.2, ls="--")
ax2.text(-0.47, 1.08, "φ = 1", fontsize=9, color=SIYAH)
ax2.set_ylim(-1.5, 3.5)
ax2.set_xticks(range(len(donemler)))
ax2.set_xticklabels([f"Dönem {d}" for d in donemler])
ax2.set_xlim(-0.5, len(donemler) - 0.4)
ax2.set_ylabel("φ")
ax2.set_title("Enflasyona tepki katsayısı φ ve %95 güven aralığı "
              "(daire: gerçekleşen, kare: beklenen enflasyon)",
              loc="left", fontweight="bold")

fig.text(0.01, 0.005, "Kaynak: TCMB EVDS. Hesaplamalar yazara aittir.",
         fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.02, 1, 1))
plt.savefig("grafik_6_taylor.png", dpi=200)
print("Kaydedildi: grafik_6_taylor.png")