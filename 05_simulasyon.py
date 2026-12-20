import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# 1) Veriyi oku: r(t), r(t-1) ve dönem (03 dosyasının oluşturduğu donemler tablosu)
con = sqlite3.connect("faiz.db")
df = pd.read_sql("""
    WITH gecikmeli AS (
        SELECT tarih,
               deger AS r,
               LAG(deger) OVER (ORDER BY tarih) AS r_onceki
        FROM politika_faizi
    )
    SELECT d.ad AS donem, g.tarih, g.r, g.r_onceki
    FROM gecikmeli AS g
    JOIN donemler AS d ON g.tarih BETWEEN d.baslangic AND d.bitis
    WHERE g.r_onceki IS NOT NULL
    ORDER BY g.tarih
""", con, parse_dates=["tarih"])
con.close()

# 2) Her dönem için a, b ve denge r*
katsayi = {}
for donem, g in df.groupby("donem"):
    a, b = np.polyfit(g["r_onceki"], g["r"], 1)
    katsayi[donem] = (a, b, b / (1 - a))

# Görünüm
MAVI, TURUNCU, GRI, SIYAH = "#2a78d6", "#eb6834", "#52514e", "#0b0b0b"
plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#b5b4ae",
    "axes.grid": True,
    "grid.color": "#e6e5e1",
    "grid.linewidth": 0.8,
})
KAYNAK = ("Kaynak: TCMB EVDS (BIS politika faizi). "
          "Hesaplamalar yazara aittir.")

# ---------------------------------------------------------------
# GRAFİK 2: Faz diyagramı, her dönem ayrı panel
# ---------------------------------------------------------------
fig, eksenler = plt.subplots(2, 2, figsize=(10, 10), sharex=True, sharey=True)
x = np.linspace(0, 55, 100)

for ax, (donem, g) in zip(eksenler.flat, df.groupby("donem")):
    a, b, r_yildiz = katsayi[donem]
    ax.plot(x, x, color=GRI, lw=1, ls="--", label="45° çizgisi: r(t) = r(t−1)")
    ax.scatter(g["r_onceki"], g["r"], s=24, color=MAVI, alpha=0.75,
               edgecolor="white", linewidth=0.6, label="Gerçek aylar")
    ax.plot(x, a * x + b, color=TURUNCU, lw=2,
            label="Tahmin: r(t) = a·r(t−1) + b")
    ax.scatter([r_yildiz], [r_yildiz], s=80, color=SIYAH, zorder=5,
               edgecolor="white", linewidth=1.5, label="Denge noktası r*")
    ax.set_title(f"{donem}\na = {a:.3f}   r* = %{r_yildiz:.1f}",
                 loc="left", fontsize=10)
    ax.set_xlim(0, 55)
    ax.set_ylim(0, 55)
    ax.set_aspect("equal")

for ax in eksenler[1]:
    ax.set_xlabel("r(t−1): geçen ayın faizi (%)")
for ax in eksenler[:, 0]:
    ax.set_ylabel("r(t): bu ayın faizi (%)")

eksenler[0, 0].legend(frameon=False, loc="upper left", fontsize=8)
fig.suptitle("Faz diyagramı: her rejimde faizin dengesi",
             x=0.02, ha="left", fontweight="bold", fontsize=12)
fig.text(0.01, 0.005, KAYNAK, fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.02, 1, 1))
plt.savefig("grafik_2_faz.png", dpi=200)
print("Kaydedildi: grafik_2_faz.png")

# ---------------------------------------------------------------
# GRAFİK 3: Simülasyon (dönem içi + ileriye 24 ay)
# ---------------------------------------------------------------

# a) Dönem içi: her dönemin ilk değerinden başla, denklemi ay ay çalıştır
simulasyon = []
for donem, g in df.groupby("donem"):
    a, b, _ = katsayi[donem]
    r_sim = g["r_onceki"].iloc[0]
    yol = []
    for _ in range(len(g)):
        r_sim = a * r_sim + b
        yol.append(r_sim)
    simulasyon.append((g["tarih"], yol))

# b) İleriye: son gerçek değerden başla, son dönemin denklemiyle 24 ay
son_donem = sorted(katsayi)[-1]
a, b, r_yildiz = katsayi[son_donem]
r = df["r"].iloc[-1]
tarihler = pd.date_range(df["tarih"].iloc[-1] + pd.DateOffset(months=1),
                         periods=24, freq="MS")
ileri = []
for _ in range(24):
    r = a * r + b
    ileri.append(r)

print(f"\nİleri simülasyon ({son_donem} denklemi, başlangıç %{df['r'].iloc[-1]:.2f}):")
for ay in (1, 3, 6, 12, 24):
    print(f"  {ay:>2} ay sonra: %{ileri[ay - 1]:.2f}")
print(f"  Denge r*: %{r_yildiz:.2f}")

fig, ax = plt.subplots(figsize=(11, 5.5))
ax.plot(df["tarih"], df["r"], color=MAVI, lw=2, label="Gerçek politika faizi")
for i, (t, yol) in enumerate(simulasyon):
    ax.plot(t, yol, color=TURUNCU, lw=2,
            label="Model simülasyonu (her dönemin başından)" if i == 0 else None)
ax.plot(tarihler, ileri, color=TURUNCU, lw=2, ls="--",
        label=f"İleri simülasyon: {son_donem.split(')')[0]}) rejimi sürerse")
ax.axhline(r_yildiz, color=GRI, lw=1, ls=":")
ax.text(tarihler[-1], r_yildiz + 1, f"r* = %{r_yildiz:.1f}", color=GRI,
        ha="right", va="bottom", fontsize=9)

for donem in sorted(katsayi)[1:]:
    baslangic = df.loc[df["donem"] == donem, "tarih"].iloc[0]
    ax.axvline(baslangic, color=GRI, lw=1, ls="--", alpha=0.6)

ax.set_title("Fark denklemi simülasyonu: model faizin yolunu ne kadar izliyor?",
             loc="left", fontweight="bold")
ax.set_ylabel("%")
ax.legend(frameon=False, loc="upper left")
fig.text(0.01, 0.01, KAYNAK, fontsize=8, color=GRI)
plt.tight_layout(rect=(0, 0.03, 1, 1))
plt.savefig("grafik_3_simulasyon.png", dpi=200)
print("Kaydedildi: grafik_3_simulasyon.png")

plt.show()
