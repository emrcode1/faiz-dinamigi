import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# ---------------------------------------------------------------
# GERİYE DÖNÜK TEST
# ---------------------------------------------------------------
KALIBRE_DONEM = "3b"
BETA_IZGARA = np.round(np.arange(0.002, 0.3001, 0.002), 3)
R_IZGARA = np.arange(-10, 20.001, 0.25)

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
con.close()

donemler = {}
for ad, g in df.groupby("donem"):
    X = np.column_stack([np.ones(len(g)), g["r_onceki"], g["beklenti"]])
    (b0, b1, b2), *_ = np.linalg.lstsq(X, g["r"].to_numpy(), rcond=None)
    donemler[ad.split(")")[0]] = dict(g=g.reset_index(drop=True), rho=b1,
                                      phi=b2 / (1 - b1), c=b0 / (1 - b1), ad=ad)


# ---------------------------------------------------------------
# a) Taylor kuralı testi
# ---------------------------------------------------------------
def taylor_yolu(d):
    g = d["g"]
    r = [g["r"].iloc[0]]
    for p in g["beklenti"].iloc[1:]:
        r.append(d["rho"] * r[-1] + (1 - d["rho"]) * (d["c"] + d["phi"] * p))
    return np.array(r)


print("a) Taylor kuralı testi (beklenen enflasyonla)")
print(f"{'Dönem':<26}{'Ay':>5}{'ρ':>8}{'φ':>8}{'c':>8}{'Ort. hata':>12}{'En büyük':>11}")
print("-" * 78)
for k, d in donemler.items():
    d["model"] = taylor_yolu(d)
    hata = np.abs(d["model"] - d["g"]["r"].to_numpy())[1:]
    d["ort"], d["maks"] = hata.mean(), hata.max()
    print(f"{d['ad']:<26}{len(d['g']):>5}{d['rho']:>8.3f}{d['phi']:>8.2f}{d['c']:>8.2f}"
          f"{d['ort']:>10.2f} p{d['maks']:>9.2f} p")


# ---------------------------------------------------------------
# b) Tam sistem ve beta kalibrasyonu
# ---------------------------------------------------------------
d = donemler[KALIBRE_DONEM]
g = d["g"]
r_ger, p_ger = g["r"].to_numpy(), g["beklenti"].to_numpy()
n = len(g)


def sistem(beta, R):
    """R bir dizi olabilir: her R için ayrı yol (numpy ile hepsi birden)."""
    R = np.atleast_1d(R).astype(float)
    r = np.full((n, R.size), np.nan); p = np.full((n, R.size), np.nan)
    r[0], p[0] = r_ger[0], p_ger[0]
    with np.errstate(over="ignore", invalid="ignore"):
        for t in range(1, n):
            p[t] = p[t - 1] + beta * R - beta * (r[t - 1] - p[t - 1])
            r[t] = d["rho"] * r[t - 1] + (1 - d["rho"]) * (d["c"] + d["phi"] * p[t])
    return r, p


profil = []
for beta in BETA_IZGARA:
    r, p = sistem(beta, R_IZGARA)
    kare = ((r[1:] - r_ger[1:, None]) ** 2 + (p[1:] - p_ger[1:, None]) ** 2).sum(axis=0)
    kare[~np.isfinite(kare)] = np.inf
    i = int(np.argmin(kare))
    profil.append((beta, R_IZGARA[i], np.sqrt(kare[i] / (2 * (n - 1)))))
profil = np.array(profil)
eniyi = profil[np.argmin(profil[:, 2])]
beta_e, R_e, rmse_e = eniyi
yakin = profil[profil[:, 2] <= rmse_e * 1.10, 0]
r_m, p_m = (x[:, 0] for x in sistem(beta_e, R_e))

T = d["rho"] + 1 + beta_e - (1 - d["rho"]) * d["phi"] * beta_e
D = d["rho"] * (1 + beta_e)
mod = np.abs(np.roots([1, -T, D])).max()
print(f"\nb) Tam sistem kalibrasyonu ({d['ad']})")
print(f"   En iyi β = {beta_e:.3f}   (denge reel faizi R ≈ {R_e:.2f})")
print(f"   Hatası en iyiye %10'dan yakın β aralığı: {yakin.min():.3f} – {yakin.max():.3f}")
print(f"   Ortalama mutlak hata: faiz {np.abs(r_m - r_ger)[1:].mean():.2f} p, "
      f"enflasyon beklentisi {np.abs(p_m - p_ger)[1:].mean():.2f} p")
print(f"   Bu β ile |λ| = {mod:.4f} -> {'kararlı' if mod < 1 else 'kararsız'}, "
      f"yarı ömür {np.log(0.5) / np.log(mod) / 12:.1f} yıl" if mod < 1 else "")

# ---------------------------------------------------------------
# Grafikler
# ---------------------------------------------------------------
MAVI, TURUNCU, YESIL, GRI, SIYAH = "#2a78d6", "#eb6834", "#0f7b4f", "#52514e", "#0b0b0b"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#b5b4ae", "axes.grid": True,
                     "grid.color": "#e6e5e1", "grid.linewidth": 0.8})

def tarih_ekseni(ax, tarihler):
    """Tarih etiketleri üst üste binmesin: aralığa göre 3 ya da 6 ayda bir."""
    ay = (tarihler.max() - tarihler.min()).days / 30
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10] if ay < 30 else [1, 7]))
    aylar = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
    ax.xaxis.set_major_formatter(plt.FuncFormatter(
        lambda x, _: (lambda t: str(t.year) if t.month == 1 else aylar[t.month - 1])(mdates.num2date(x))))


# grafik 8: dört dönemde Taylor testi
fig, eks = plt.subplots(2, 2, figsize=(12, 7.5))
for ax, (k, dd) in zip(eks.flat, donemler.items()):
    ax.plot(dd["g"]["tarih"], dd["g"]["beklenti"], color=TURUNCU, lw=1.3, alpha=0.9,
            label="Modele verilen enflasyon beklentisi")
    ax.plot(dd["g"]["tarih"], dd["g"]["r"], color=MAVI, lw=2.4, label="Gerçek politika faizi")
    ax.plot(dd["g"]["tarih"], dd["model"], color=MAVI, lw=2, ls="--", label="Modelin ürettiği faiz")
    ax.set_title(f"Dönem {dd['ad']}\nφ = {dd['phi']:.2f}, ortalama hata {dd['ort']:.2f} puan",
                 loc="left", fontsize=10, fontweight="bold")
    ax.set_ylabel("%")
    tarih_ekseni(ax, dd["g"]["tarih"])
eks[0, 0].legend(frameon=False, fontsize=8.5, loc="upper right")
fig.text(0.01, 0.005, "Model her dönemin ilk ayındaki gerçek faizden başlar ve gerçek faize bir daha bakmaz. "
         "Örneklem içi test. 2010–2017 için beklenti serisi 2015'te başlar. "
         "Kaynak: TCMB EVDS, hesaplamalar yazara aittir.", fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig("grafik_8_geriye_donuk.png", dpi=200)
plt.close(fig)

# grafik 9: kalibrasyon
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), gridspec_kw={"width_ratios": [1.5, 1]})
ax1.plot(g["tarih"], r_ger, color=MAVI, lw=2.4, label="Gerçek faiz")
ax1.plot(g["tarih"], r_m, color=MAVI, lw=2, ls="--", label="Model faizi")
ax1.plot(g["tarih"], p_ger, color=TURUNCU, lw=2.4, label="Gerçek enflasyon beklentisi")
ax1.plot(g["tarih"], p_m, color=TURUNCU, lw=2, ls="--", label="Model enflasyon beklentisi")
ax1.set_ylim(0, None); ax1.set_ylabel("%")
tarih_ekseni(ax1, g["tarih"])
ax1.set_title(f"Tam sistem, {d['ad']}: β = {beta_e:.3f} ile model ve gerçek",
              loc="left", fontsize=10, fontweight="bold")
ax1.legend(frameon=False, fontsize=8.5, loc="lower right")

ust = min(profil[:, 2].max(), rmse_e * 6 + 1)
ax2.plot(profil[:, 0], np.minimum(profil[:, 2], ust), color=SIYAH, lw=2)
ax2.axvspan(yakin.min(), yakin.max(), color=YESIL, alpha=0.12, label="en iyiye %10 yakın β'lar")
ax2.plot(beta_e, rmse_e, "o", color=YESIL, ms=9, markeredgecolor="white", markeredgewidth=1.5)
ax2.annotate(f"en iyi β = {beta_e:.3f}", (beta_e, rmse_e), xytext=(10, -26),
             textcoords="offset points", color=YESIL, fontweight="bold")
ax2.set_xlim(0, 0.3); ax2.set_ylim(0, ust * 1.05)
ax2.set_xlabel("β"); ax2.set_ylabel("hata (puan)")
ax2.set_title("Hangi β geçmişe ne kadar uyuyor?", loc="left", fontsize=10, fontweight="bold")
ax2.legend(frameon=False, fontsize=8.5, loc="upper left")
fig.text(0.01, 0.005, "ρ, φ, c veriden tahmin edildi; β ve denge reel faizi R ızgara aramasıyla seçildi. "
         "Örneklem içi kalibrasyon. Kaynak: TCMB EVDS, hesaplamalar yazara aittir.", fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.04, 1, 1))
plt.savefig("grafik_9_kalibrasyon.png", dpi=200)
print("\nKaydedildi: grafik_8_geriye_donuk.png, grafik_9_kalibrasyon.png")
