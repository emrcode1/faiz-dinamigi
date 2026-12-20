import sqlite3
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt

UFUKLAR = [1, 3, 6, 9, 12, 18, 24]   # kaç ay sonrasına bakacağız

# 1) SQL: bugünkü reel faiz ve h ay SONRAKİ enflasyon (LEAD)
lead_sutunlari = ",\n".join(
    f"LEAD(enf_yillik, {h}) OVER (ORDER BY tarih) AS enf_{h}" for h in UFUKLAR)
con = sqlite3.connect("faiz.db")
df = pd.read_sql(f"""
    SELECT tarih,
           faiz - enf_yillik AS reel,
           enf_yillik        AS enf,
           {lead_sutunlari}
    FROM analiz
    ORDER BY tarih
""", con)
con.close()


# 2) En küçük kareler + örtüşen veriye dayanıklı standart hata (Newey-West)
def tahmin(X_degiskenler, y, gecikme):
    X = np.column_stack([np.ones(len(y))] + X_degiskenler)
    katsayi, *_ = np.linalg.lstsq(X, y, rcond=None)
    u = y - X @ katsayi
    Xu = X * u[:, None]
    S = Xu.T @ Xu
    for k in range(1, gecikme + 1):
        w = 1 - k / (gecikme + 1)
        G = Xu[k:].T @ Xu[:-k]
        S += w * (G + G.T)
    XtX_inv = np.linalg.inv(X.T @ X)
    V = XtX_inv @ S @ XtX_inv
    return katsayi[1], np.sqrt(V[1, 1])


# 3) Her ufuk için: enflasyonun h aydaki değişimi ~ bugünkü reel faiz
#    Kontrol değişkeni: bugünkü enflasyon
sonuclar = []
print(f"{'h (ay)':>7}{'n':>6}{'β_h':>9}{'std.hata':>10}{'%95 alt':>9}{'%95 üst':>9}   Yorum")
print("-" * 72)
for h in UFUKLAR:
    v = df.dropna(subset=["reel", "enf", f"enf_{h}"])
    degisim = (v[f"enf_{h}"] - v["enf"]).to_numpy()
    egim, se = tahmin([v["reel"].to_numpy(), v["enf"].to_numpy()], degisim, gecikme=h)
    beta_h = -egim
    alt, ust = beta_h - 1.96 * se, beta_h + 1.96 * se
    if alt > 0:
        yorum = "reel faiz yüksekse enflasyon düşüyor (anlamlı)"
    elif ust < 0:
        yorum = "ters yönde (anlamlı)"
    else:
        yorum = "belirsiz"
    sonuclar.append((h, beta_h, alt, ust))
    print(f"{h:>7}{len(v):>6}{beta_h:>9.3f}{se:>10.3f}{alt:>9.3f}{ust:>9.3f}   {yorum}")

# 4) Grafik
MAVI, GRI = "#2a78d6", "#52514e"
plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#b5b4ae", "axes.grid": True,
    "grid.color": "#e6e5e1", "grid.linewidth": 0.8,
})
h_, b_, a_, u_ = map(np.array, zip(*sonuclar))
fig, ax = plt.subplots(figsize=(9, 5))
ax.axhline(0, color=GRI, lw=1)
ax.fill_between(h_, a_, u_, color=MAVI, alpha=0.15, lw=0, label="%95 güven aralığı")
ax.plot(h_, b_, color=MAVI, lw=2, marker="o", ms=6, label="β_h tahmini")
ax.set_xticks(UFUKLAR)
ax.set_xlabel("Kaç ay sonra? (h)")
ax.set_ylabel("Enflasyondaki düşüş (puan)")
ax.set_title("Reel faiz 1 puan yüksekken, h ay sonra yıllık enflasyon kaç puan düşüyor?",
             loc="left", fontweight="bold")
ax.legend(frameon=False, loc="upper left")
fig.text(0.01, 0.01, "Kaynak: TCMB EVDS. Hesaplamalar yazara aittir. "
         "Standart hatalar Newey-West yöntemiyle.", fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig("grafik_4_aktarim.png", dpi=200)
print("\nKaydedildi: grafik_4_aktarim.png")
plt.show()
