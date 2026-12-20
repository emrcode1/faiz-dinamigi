import sqlite3
import numpy as np
import pandas as pd

TEKRAR = 2000                      # kaç kez yeniden tahmin edeceğiz
rng = np.random.default_rng(42)    # sabit tohum: her çalıştırmada aynı sonuç

# 1) SQL: 06 dosyasındaki sorgunun aynısı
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


# 2) Bir veri setinden phi'yi hesaplayan küçük fonksiyon
def phi_hesapla(X, y):
    (b0, b1, b2), *_ = np.linalg.lstsq(X, y, rcond=None)
    return b2 / (1 - b1), np.array([b0, b1, b2])


# 3) Bootstrap: hataları karıştırıp sahte veri üret, phi'yi tekrar hesapla
def guven_araligi(g, enf_sutunu):
    v = g.dropna(subset=[enf_sutunu])
    n = len(v)
    if n < 12:
        return None

    X = np.column_stack([np.ones(n), v["r_onceki"], v[enf_sutunu]])
    y = v["r"].to_numpy()

    phi, beta = phi_hesapla(X, y)
    tahmin = X @ beta
    hata = y - tahmin

    philer = []
    for _ in range(TEKRAR):
        sahte_hata = rng.choice(hata, size=n, replace=True)
        sahte_y = tahmin + sahte_hata
        phi_yeni, _ = phi_hesapla(X, sahte_y)
        philer.append(phi_yeni)
    philer = np.array(philer)

    alt, ust = np.percentile(philer, [2.5, 97.5])
    oran = (philer > 1).mean() * 100
    return n, phi, alt, ust, oran


# 4) Sonuç tabloları
for baslik, sutun in [("A) Gerçekleşen enflasyonla", "enf_yillik"),
                      ("B) Beklenen enflasyonla (2015 sonrası)", "beklenti")]:
    print("\n" + baslik)
    print(f"{'Dönem':<8}{'n':>4}{'φ':>8}{'%95 alt':>10}{'%95 üst':>10}"
          f"{'φ>1 olan deneme':>18}   Karar")
    print("-" * 74)
    for donem, g in df.groupby("donem"):
        sonuc = guven_araligi(g, sutun)
        kisa = donem.split(")")[0] + ")"
        if sonuc is None:
            print(f"{kisa:<8}yeterli veri yok")
            continue
        n, phi, alt, ust, oran = sonuc
        if alt > 1:
            karar = "φ > 1 (güvenle)"
        elif ust < 1:
            karar = "φ < 1 (güvenle)"
        else:
            karar = "belirsiz"
        print(f"{kisa:<8}{n:>4}{phi:>8.2f}{alt:>10.2f}{ust:>10.2f}"
              f"{oran:>16.0f} %   {karar}")