import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# ---------------------------------------------------------------
# ÖRNEKLEM DIŞI TEST
# ---------------------------------------------------------------
EGITIM_PAYI = 2 / 3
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


def taylor_tahmin(g):
    X = np.column_stack([np.ones(len(g)), g["r_onceki"], g["beklenti"]])
    (b0, b1, b2), *_ = np.linalg.lstsq(X, g["r"].to_numpy(), rcond=None)
    return b1, b2 / (1 - b1), b0 / (1 - b1)          # rho, phi, c


def taylor_yolu(r_bas, pi, rho, phi, c):
    """r_bas'tan başlayıp pi dizisiyle faizi ay ay üret (pi[0] başlangıç ayı)."""
    r = [r_bas]
    for p in pi[1:]:
        r.append(rho * r[-1] + (1 - rho) * (c + phi * p))
    return np.array(r)


def sistem_yolu(r_bas, p_bas, n, rho, phi, c, beta, R):
    R = np.atleast_1d(R).astype(float)
    r = np.empty((n, R.size)); p = np.empty((n, R.size))
    r[0], p[0] = r_bas, p_bas
    with np.errstate(over="ignore", invalid="ignore"):
        for t in range(1, n):
            p[t] = p[t - 1] + beta * R - beta * (r[t - 1] - p[t - 1])
            r[t] = rho * r[t - 1] + (1 - rho) * (c + phi * p[t])
    return r, p


# ---------------------------------------------------------------
# a) Taylor kuralı, dört dönem
# ---------------------------------------------------------------
sonuclar = {}
print("a) Taylor kuralı: örneklem dışı test (beklenen enflasyonla)")
print(f"{'Dönem':<24}{'Eğitim':>8}{'Test':>6}{'φ (eğitim)':>12}"
      f"{'Model hata':>13}{'Sabit hata':>13}  Kazanan")
print("-" * 92)
for ad, g in df.groupby("donem"):
    g = g.reset_index(drop=True)
    k = int(round(len(g) * EGITIM_PAYI))
    egitim, test = g.iloc[:k], g.iloc[k - 1:]          # test, eğitimin son ayından başlar
    rho, phi, c = taylor_tahmin(egitim)
    model = taylor_yolu(test["r"].iloc[0], test["beklenti"].to_numpy(), rho, phi, c)
    gercek = test["r"].to_numpy()
    sabit = np.full_like(gercek, gercek[0])
    h_m = np.abs(model - gercek)[1:].mean()
    h_s = np.abs(sabit - gercek)[1:].mean()
    sonuclar[ad] = dict(g=g, k=k, test=test, model=model, sabit=sabit,
                        phi=phi, h_m=h_m, h_s=h_s)
    print(f"{ad:<24}{k:>8}{len(test) - 1:>6}{phi:>12.2f}"
          f"{h_m:>11.2f} p{h_s:>11.2f} p  {'model' if h_m < h_s else 'sabit tahmin'}")

# ---------------------------------------------------------------
# b) Tam sistem, 2023 sonrası
# ---------------------------------------------------------------
ad3b = [a for a in sonuclar if a.startswith("3b")][0]
g = sonuclar[ad3b]["g"]; k = sonuclar[ad3b]["k"]
egitim, test = g.iloc[:k], g.iloc[k - 1:]
rho, phi, c = taylor_tahmin(egitim)
r_e, p_e = egitim["r"].to_numpy(), egitim["beklenti"].to_numpy()

en = (np.inf, None, None)
for beta in BETA_IZGARA:
    r, p = sistem_yolu(r_e[0], p_e[0], len(egitim), rho, phi, c, beta, R_IZGARA)
    kare = ((r[1:] - r_e[1:, None]) ** 2 + (p[1:] - p_e[1:, None]) ** 2).sum(axis=0)
    kare[~np.isfinite(kare)] = np.inf
    i = int(np.argmin(kare))
    if kare[i] < en[0]:
        en = (kare[i], beta, R_IZGARA[i])
_, beta_e, R_e = en

r_t, p_t = test["r"].to_numpy(), test["beklenti"].to_numpy()
rm, pm = (x[:, 0] for x in sistem_yolu(r_t[0], p_t[0], len(test), rho, phi, c, beta_e, R_e))
hm_r, hm_p = np.abs(rm - r_t)[1:].mean(), np.abs(pm - p_t)[1:].mean()
hs_r, hs_p = np.abs(r_t[0] - r_t)[1:].mean(), np.abs(p_t[0] - p_t)[1:].mean()
print(f"\nb) Tam sistem: {ad3b}")
print(f"   Eğitim: {egitim['tarih'].iloc[0]:%Y-%m} – {egitim['tarih'].iloc[-1]:%Y-%m}   "
      f"Test: {test['tarih'].iloc[1]:%Y-%m} – {test['tarih'].iloc[-1]:%Y-%m}")
print(f"   Eğitimden: ρ = {rho:.3f}, φ = {phi:.2f}, β = {beta_e:.3f}, R = {R_e:.2f}")
print(f"   {'':<22}{'Model':>9}{'Sabit':>9}")
print(f"   {'Faiz hatası':<22}{hm_r:>7.2f} p{hs_r:>7.2f} p")
print(f"   {'Beklenti hatası':<22}{hm_p:>7.2f} p{hs_p:>7.2f} p")

# ---------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------
MAVI, TURUNCU, GRI, SIYAH = "#2a78d6", "#eb6834", "#52514e", "#0b0b0b"
AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#b5b4ae", "axes.grid": True,
                     "grid.color": "#e6e5e1", "grid.linewidth": 0.8})


def tarih_ekseni(ax, tarihler):
    ay = (tarihler.max() - tarihler.min()).days / 30
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10] if ay < 30 else [1, 7]))
    ax.xaxis.set_major_formatter(plt.FuncFormatter(
        lambda x, _: (lambda t: str(t.year) if t.month == 1 else AYLAR[t.month - 1])(mdates.num2date(x))))


fig, eks = plt.subplots(2, 2, figsize=(12, 7.5))
for ax, (ad, s) in zip(eks.flat, sonuclar.items()):
    g, test = s["g"], s["test"]
    ax.axvspan(test["tarih"].iloc[0], test["tarih"].iloc[-1], color="#f1f0ec", zorder=0)
    ax.plot(g["tarih"], g["r"], color=MAVI, lw=2.4, label="Gerçek politika faizi")
    ax.plot(test["tarih"], s["model"], color=MAVI, lw=2, ls="--", label="Model tahmini")
    ax.plot(test["tarih"], s["sabit"], color=GRI, lw=1.6, ls=":", label="Sabit tahmin")
    ax.set_title(f"Dönem {ad}\nmodel {s['h_m']:.2f} p, sabit {s['h_s']:.2f} p (test dönemi ort. hata)",
                 loc="left", fontsize=10, fontweight="bold")
    ax.set_ylabel("%")
    ax.text(test["tarih"].iloc[0], 0.02, " test dönemi", transform=ax.get_xaxis_transform(),
            va="bottom", fontsize=9, color=GRI)
    tarih_ekseni(ax, g["tarih"])
eks[0, 0].legend(frameon=False, fontsize=8.5, loc="center left")
fig.text(0.01, 0.005, "Gri zemin: test dönemi. Parametreler yalnızca beyaz kısımdan (ilk 2/3) tahmin edildi; "
         "model gri kısımda gerçek faize hiç bakmaz, enflasyon beklentisini bilinen dizi olarak alır. "
         "Kaynak: TCMB EVDS, hesaplamalar yazara aittir.", fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig("grafik_10_orneklem_disi.png", dpi=200)
print("\nKaydedildi: grafik_10_orneklem_disi.png")
