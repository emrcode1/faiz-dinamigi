import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt

# ---------------------------------------------------------------
# SENARYO ANALİZİ
# ---------------------------------------------------------------
AY = 60                      # kaç ay ileri
BETALAR = [0.01, 0.05, 0.10] # faizin enflasyona etkisi: üç varsayım
PI_YILDIZ = 5.0              # denge enflasyonu (TCMB hedefi), %
R_REEL = 3.0                 # denge reel faizi, puan
GECMIS_AY = 36               # grafikte gösterilecek geçmiş

con = sqlite3.connect("faiz.db")
df = pd.read_sql("""
    WITH g AS (
        SELECT tarih, faiz AS r,
               LAG(faiz) OVER (ORDER BY tarih) AS r_onceki,
               beklenti
        FROM analiz
    )
    SELECT d.ad AS donem, g.*
    FROM g JOIN donemler AS d ON g.tarih BETWEEN d.baslangic AND d.bitis
    WHERE g.r_onceki IS NOT NULL AND g.beklenti IS NOT NULL
    ORDER BY g.tarih
""", con, parse_dates=["tarih"])
gecmis = pd.read_sql("SELECT tarih, faiz, beklenti FROM analiz ORDER BY tarih",
                     con, parse_dates=["tarih"])
con.close()


def taylor(g):
    """r = b0 + b1*r(t-1) + b2*pi  ->  rho = b1, phi = b2/(1-b1)"""
    X = np.column_stack([np.ones(len(g)), g["r_onceki"], g["beklenti"]])
    (b0, b1, b2), *_ = np.linalg.lstsq(X, g["r"].to_numpy(), rcond=None)
    return b1, b2 / (1 - b1)


param = {d.split(")")[0]: taylor(g) for d, g in df.groupby("donem")}
SENARYOLAR = {"A": ("2023 sonrası tepki biçimi sürer", *param["3b"]),
              "B": ("2021–2023 tepki biçimine dönülür", *param["3a"])}

# başlangıç: faizin ve beklentinin bilindiği son ay
son = gecmis.dropna(subset=["faiz", "beklenti"]).iloc[-1]
r0, pi0, t0 = son["faiz"], son["beklenti"], son["tarih"]


def simule(rho, phi, beta):
    c = PI_YILDIZ + R_REEL - phi * PI_YILDIZ
    d = beta * R_REEL
    r, pi = [r0], [pi0]
    for _ in range(AY):
        p = pi[-1] + d - beta * (r[-1] - pi[-1])
        r.append(rho * r[-1] + (1 - rho) * (c + phi * p))
        pi.append(p)
    return np.array(r), np.array(pi)


def ozdeger(rho, phi, beta):
    T = rho + 1 + beta - (1 - rho) * phi * beta
    D = rho * (1 + beta)
    return np.abs(np.roots([1, -T, D])).max(), T * T - 4 * D < 0


# ---------------------------------------------------------------
# Tablo
# ---------------------------------------------------------------
print(f"Başlangıç: {t0:%Y-%m}  faiz = %{r0:.2f}  enflasyon beklentisi = %{pi0:.2f}")
print(f"Varsayımlar: denge enflasyonu %{PI_YILDIZ}, denge reel faizi {R_REEL} puan\n")
print(f"{'Senaryo':<9}{'ρ':>7}{'φ':>7}{'β':>7}{'|λ|':>9}  {'Durum':<22}{'Süre':<24}"
      f"{'5 yıl sonra faiz':>18}{'enf. bekl.':>12}")
print("-" * 116)
tarihler = pd.date_range(t0, periods=AY + 1, freq="MS")
sonuc = {}
for ad, (aciklama, rho, phi) in SENARYOLAR.items():
    for beta in BETALAR:
        r, pi = simule(rho, phi, beta)
        sonuc[(ad, beta)] = (r, pi)
        mod, karmasik = ozdeger(rho, phi, beta)
        if mod < 1:
            durum = "kararlı (salınımlı)" if karmasik else "kararlı (düz)"
            sure = f"yarı ömür {np.log(0.5) / np.log(mod) / 12:.1f} yıl"
        else:
            durum = "kararsız"
            sure = f"ikiye katlanma {np.log(2) / np.log(mod) / 12:.1f} yıl"
        print(f"{ad:<9}{rho:>7.3f}{phi:>7.2f}{beta:>7.2f}{mod:>9.4f}  {durum:<22}{sure:<24}"
              f"{r[-1]:>18.1f}{pi[-1]:>12.1f}")

# ---------------------------------------------------------------
# Grafik: satırlar senaryo, sütunlar değişken, çizgiler beta
# ---------------------------------------------------------------
GRI, SIYAH = "#52514e", "#0b0b0b"
BETA_RENK = {0.01: "#9ec5f0", 0.05: "#2a78d6", 0.10: "#123f78"}   # açıktan koyuya: küçük β → büyük β
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#b5b4ae", "axes.grid": True,
                     "grid.color": "#e6e5e1", "grid.linewidth": 0.8})
fig, eks = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
g = gecmis[gecmis["tarih"] > t0 - pd.DateOffset(months=GECMIS_AY)]

for i, (ad, (aciklama, rho, phi)) in enumerate(SENARYOLAR.items()):
    for j, (sutun, baslik, denge) in enumerate([("faiz", "Politika faizi", PI_YILDIZ + R_REEL),
                                               ("beklenti", "Enflasyon beklentisi", PI_YILDIZ)]):
        ax = eks[i, j]
        ax.axvspan(g["tarih"].iloc[0], t0, color="#f1f0ec", zorder=0)
        ax.plot(g["tarih"], g[sutun], color=GRI, lw=2, label="Gerçek veri")
        for beta in BETALAR:
            y = sonuc[(ad, beta)][0 if j == 0 else 1]
            ax.plot(tarihler, y, color=BETA_RENK[beta], lw=2, label=f"Simülasyon, β = {beta:.2f}")
        ax.axhline(denge, color=SIYAH, lw=1, ls="--", alpha=0.6)
        ax.text(tarihler[-1], denge, f" denge %{denge:.0f}", va="center", fontsize=8.5, color=GRI)
        tum = np.concatenate([g[sutun].dropna().to_numpy()] +
                             [sonuc[(ad, b)][0 if j == 0 else 1] for b in BETALAR])
        alt, ust = min(0, tum.min()), max(tum.max(), 10)
        if ad == "B":                       # kararsız senaryoda ekseni sınırla
            ust = min(ust, 120)
        ax.set_ylim(alt - 2, ust * 1.05)
        ax.set_title(f"Senaryo {ad}: {aciklama} (ρ = {rho:.2f}, φ = {phi:.2f})\n{baslik} (%)",
                     loc="left", fontsize=10, fontweight="bold")
eks[0, 0].legend(frameon=False, loc="upper right", fontsize=8.5)
fig.text(0.01, 0.005, f"Gri zemin: gerçek veri. Simülasyon {t0:%Y-%m} ayından başlar. "
         f"Varsayımlar: denge enflasyonu %{PI_YILDIZ:.0f}, denge reel faizi {R_REEL:.0f} puan. "
         "Senaryo B'de eksen %120'de kesilmiştir. Kaynak: TCMB EVDS, hesaplamalar yazara aittir.",
         fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig("grafik_7_senaryo.png", dpi=200)
print("\nKaydedildi: grafik_7_senaryo.png")
