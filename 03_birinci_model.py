import math
import sqlite3
import pandas as pd
import numpy as np

# Dönem sınırları: grafiğe bakarak belirlendi (faizin yön değiştirdiği aylar)
DONEMLER = [
    ("1) 2010-01 / 2017-12", "2010-01-01", "2017-12-01"),
    ("2) 2018-01 / 2021-08", "2018-01-01", "2021-08-01"),
    ("3a) 2021-09 / 2023-05", "2021-09-01", "2023-05-01"),
    ("3b) 2023-06 / 2026-10", "2023-06-01", "2026-10-01"),
]

con = sqlite3.connect("faiz.db")

# 1) Dönemleri SQL'de ayrı bir tabloya yaz
con.execute("DROP TABLE IF EXISTS donemler")
con.execute("CREATE TABLE donemler (ad TEXT, baslangic TEXT, bitis TEXT)")
con.executemany("INSERT INTO donemler VALUES (?, ?, ?)", DONEMLER)
con.commit()

# 2) KONTROL: sınır aylarında faiz ne yapıyor?
print("KONTROL - sınır ayları:")
for satir in con.execute("""
    SELECT tarih, deger FROM politika_faizi
    WHERE tarih BETWEEN '2021-07-01' AND '2021-10-01'
       OR tarih BETWEEN '2023-04-01' AND '2023-07-01'
    ORDER BY tarih"""):
    print("  ", satir)

# 3) r(t) ve r(t-1)'i yan yana getir, her aya dönemini ekle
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
""", con)
con.close()

tum = df.copy()
tum["donem"] = "0) Tüm dönem"
df = pd.concat([tum, df])

# 4) Her dönem için r(t) = a * r(t-1) + b denklemini tahmin et
print()
print(f"{'Dönem':<23}{'n':>4}{'a':>8}{'se(a)':>8}{'b':>8}"
      f"{'r*':>9}{'Yarı ömür':>12}{'R²':>7}")
print("-" * 79)

for donem, g in df.groupby("donem"):
    x = g["r_onceki"].to_numpy()
    y = g["r"].to_numpy()
    n = len(x)

    # En küçük kareler: veriye en iyi uyan doğru
    a, b = np.polyfit(x, y, 1)

    # Uyum ve belirsizlik ölçüleri
    hata = y - (a * x + b)
    s2 = (hata ** 2).sum() / (n - 2)
    se_a = math.sqrt(s2 / ((x - x.mean()) ** 2).sum())
    r2 = 1 - (hata ** 2).sum() / ((y - y.mean()) ** 2).sum()

    r_yildiz = b / (1 - a) if abs(1 - a) > 1e-9 else float("nan")
    yari_omur = math.log(0.5) / math.log(a) if 0 < a < 1 else float("nan")

    print(f"{donem:<23}{len(g):>4}{a:>8.3f}{se_a:>8.3f}{b:>8.3f}"
          f"{r_yildiz:>9.2f}{yari_omur:>9.1f} ay{r2:>7.3f}")
    