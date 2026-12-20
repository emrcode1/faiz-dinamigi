import sqlite3
import numpy as np
import pandas as pd

# 1) SQL: her ay için r(t), r(t-1), enflasyon, beklenti ve dönem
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


# 2) Taylor kuralını tahmin eden fonksiyon
#    Model:  r(t) = b0 + b1 * r(t-1) + b2 * pi(t)
#    Sonra:  rho = b1,  phi = b2 / (1 - b1),  c = b0 / (1 - b1)
def taylor(g, enf_sutunu):
    v = g.dropna(subset=[enf_sutunu])
    n = len(v)
    if n < 12:
        return None

    X = np.column_stack([np.ones(n), v["r_onceki"], v[enf_sutunu]])
    y = v["r"].to_numpy()
    (b0, b1, b2), *_ = np.linalg.lstsq(X, y, rcond=None)

    rho = b1
    phi = b2 / (1 - b1)
    c = b0 / (1 - b1)

    hata = y - X @ np.array([b0, b1, b2])
    r2 = 1 - (hata ** 2).sum() / ((y - y.mean()) ** 2).sum()
    aralik = f"{v['tarih'].iloc[0][:7]} / {v['tarih'].iloc[-1][:7]}"
    return aralik, n, rho, phi, c, r2


# 3) İki tablo: gerçekleşen enflasyonla ve beklentiyle
for baslik, sutun in [("A) Gerçekleşen enflasyonla (enf_yillik)", "enf_yillik"),
                      ("B) Beklenen enflasyonla (beklenti, 2015 sonrası)", "beklenti")]:
    print("\n" + baslik)
    print(f"{'Dönem':<8}{'Veri aralığı':<19}{'n':>4}{'ρ':>8}{'φ':>8}"
          f"{'c':>8}{'R²':>7}   φ > 1 ?")
    print("-" * 74)
    for donem, g in df.groupby("donem"):
        sonuc = taylor(g, sutun)
        kisa = donem.split(")")[0] + ")"
        if sonuc is None:
            print(f"{kisa:<8}yeterli veri yok")
            continue
        aralik, n, rho, phi, c, r2 = sonuc
        karar = "Evet" if phi > 1 else "Hayır"
        print(f"{kisa:<8}{aralik:<19}{n:>4}{rho:>8.3f}{phi:>8.2f}"
              f"{c:>8.2f}{r2:>7.3f}   {karar}")