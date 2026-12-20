import sqlite3
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # pencere açma, sadece dosyaya kaydet
import matplotlib.pyplot as plt

# 1) Veriyi SQL'den oku
con = sqlite3.connect("faiz.db")
df = pd.read_sql(
    "SELECT tarih, faiz, enf_yillik, beklenti, reel_expost, reel_exante FROM analiz",
    con, parse_dates=["tarih"])
donemler = pd.read_sql("SELECT ad, baslangic, bitis FROM donemler ORDER BY baslangic",
                       con, parse_dates=["baslangic", "bitis"])
con.close()

# 2) Renkler ve genel görünüm
MAVI, TURUNCU, YESIL = "#2a78d6", "#eb6834", "#1baf7a"
GRI = "#52514e"
plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#b5b4ae",
    "axes.grid": True,
    "grid.color": "#e6e5e1",
    "grid.linewidth": 0.8,
})

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 8), sharex=True)

# 3) Üst panel: faiz, enflasyon, beklenti
ax1.plot(df["tarih"], df["faiz"], color=MAVI, lw=2, label="Politika faizi")
ax1.plot(df["tarih"], df["enf_yillik"], color=TURUNCU, lw=2,
         label="Yıllık enflasyon (TÜFE)")
ax1.plot(df["tarih"], df["beklenti"], color=YESIL, lw=2,
         label="12 ay sonrası enflasyon beklentisi")
ax1.set_title("Politika faizi, enflasyon ve beklenti (%)",
              loc="left", fontweight="bold", pad=26)
ax1.legend(frameon=False, loc="upper left")

# 4) Alt panel: iki tür reel faiz
ax2.axhline(0, color=GRI, lw=1)
ax2.plot(df["tarih"], df["reel_expost"], color=MAVI, lw=2,
         label="Ex-post: faiz − gerçekleşen enflasyon")
ax2.plot(df["tarih"], df["reel_exante"], color=TURUNCU, lw=2,
         label="Ex-ante: faiz − beklenen enflasyon")
ax2.set_title("Reel faiz (yüzde puan)", loc="left", fontweight="bold")
ax2.legend(frameon=False, loc="lower left")

# 5) Dönem sınırları: modelde kullandığımız dört dönem (donemler tablosundan)
for ax in (ax1, ax2):
    for bas in donemler["baslangic"].iloc[1:]:
        ax.axvline(bas, color=GRI, lw=1, ls="--", alpha=0.6)

for _, d in donemler.iterrows():
    kod = d["ad"].split(")")[0]
    ax1.text(d["baslangic"] + pd.DateOffset(months=2), 1.01, f"Dönem {kod}",
             color=GRI, va="bottom", ha="left", fontsize=9,
             transform=ax1.get_xaxis_transform())

fig.text(0.01, 0.005,
         "Kaynak: TCMB EVDS (BIS politika faizi, TÜİK TÜFE 2025=100, Piyasa Katılımcıları Anketi). "
         "Kesikli çizgiler dönem sınırlarıdır: 2018/01, 2021/09, 2023/06. Hesaplamalar yazara aittir.",
         fontsize=8, color=GRI)

plt.tight_layout(rect=(0, 0.02, 1, 1))
plt.savefig("grafik_1_genel.png", dpi=200)
print("Kaydedildi: grafik_1_genel.png")
