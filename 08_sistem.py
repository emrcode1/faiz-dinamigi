import math
import sqlite3
import numpy as np
import pandas as pd

# 1) SQL: faiz, enflasyon ve bir önceki aydaki değerleri
con = sqlite3.connect("faiz.db")
df = pd.read_sql("""
    WITH g AS (
        SELECT tarih,
               faiz AS r,
               LAG(faiz)       OVER (ORDER BY tarih) AS r_onceki,
               enf_yillik      AS enf,
               LAG(enf_yillik) OVER (ORDER BY tarih) AS enf_onceki,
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


def en_kucuk_kareler(X, y):
    katsayi, *_ = np.linalg.lstsq(X, y, rcond=None)
    hata = y - X @ katsayi
    s2 = (hata ** 2).sum() / (len(y) - X.shape[1])
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    return katsayi, se


# ---------------------------------------------------------------
# 2) ENFLASYON DENKLEMİ (tüm dönem):
#    Geçen ayın reel faizi yüksekse bu ay enflasyon düşer mi?
#    pi(t) - pi(t-1) = d - beta * [ r(t-1) - pi(t-1) ]
# ---------------------------------------------------------------
e = df.dropna(subset=["enf", "enf_onceki"]).copy()
e["enf_degisim"] = e["enf"] - e["enf_onceki"]
e["reel_onceki"] = e["r_onceki"] - e["enf_onceki"]

X = np.column_stack([np.ones(len(e)), e["reel_onceki"]])
(d, eksi_beta), (se_d, se_b) = en_kucuk_kareler(X, e["enf_degisim"].to_numpy())
beta = -eksi_beta

# Kontrol: alfa'yı serbest bırakırsak 1'e yakın mı çıkıyor?
X2 = np.column_stack([np.ones(len(e)), e["enf_onceki"], e["reel_onceki"]])
(_, alfa, _), (_, se_alfa, _) = en_kucuk_kareler(X2, e["enf"].to_numpy())

print("ENFLASYON DENKLEMİ  (n =", len(e), "ay,",
      e["tarih"].iloc[0][:7], "/", e["tarih"].iloc[-1][:7], ")")
print(f"  beta  = {beta:.4f}   (standart hata {se_b:.4f})")
print(f"  Kontrol: serbest bırakılan alfa = {alfa:.3f}  (standart hata {se_alfa:.3f})")
print("  Yorum: reel faiz 1 puan yüksekse, ertesi ay yıllık enflasyon "
      f"{beta:.3f} puan düşüyor.")

if beta <= 0:
    print("  UYARI: beta pozitif çıkmadı, faiz enflasyonu düşürmüyor görünüyor."
          " Sistem yorumunu birlikte değerlendirelim.")

gama = 1 + beta


# ---------------------------------------------------------------
# 3) TAYLOR KURALI (her dönem): rho ve phi  (06 dosyasıyla aynı hesap)
# ---------------------------------------------------------------
def taylor(g, enf_sutunu):
    v = g.dropna(subset=[enf_sutunu])
    if len(v) < 12:
        return None
    X = np.column_stack([np.ones(len(v)), v["r_onceki"], v[enf_sutunu]])
    (b0, b1, b2), _ = en_kucuk_kareler(X, v["r"].to_numpy())
    return b1, b2 / (1 - b1)


# ---------------------------------------------------------------
# 4) SİSTEM: iki denklemi birleştir, kökleri (lambda) bul
#    x(t) = A x(t-1) + sabit,  x = (faiz, enflasyon)
# ---------------------------------------------------------------
def kokler(rho, phi):
    k = 1 - rho
    A = np.array([[rho - k * phi * beta, k * phi * gama],
                  [-beta,                gama]])
    iz = A[0, 0] + A[1, 1]           # T
    det = A[0, 0] * A[1, 1] - A[0, 1] * A[1, 0]   # D
    lam = np.roots([1, -iz, det])    # lambda^2 - T*lambda + D = 0
    return lam, iz, det


print("\nKARAKTERİSTİK KÖKLER  (λ² − T·λ + D = 0)")
print(f"{'Dönem':<6}{'Ölçü':<12}{'ρ':>7}{'φ':>7}{'T':>8}{'D':>8}"
      f"{'λ1':>16}{'λ2':>16}{'en büyük |λ|':>14}   Durum")
print("-" * 112)

for donem, g in df.groupby("donem"):
    kisa = donem.split(")")[0] + ")"
    for olcu, sutun in [("gerçekleşen", "enf"), ("beklenti", "beklenti")]:
        sonuc = taylor(g, sutun)
        if sonuc is None:
            continue
        rho, phi = sonuc
        lam, iz, det = kokler(rho, phi)
        buyuk = max(abs(lam))
        salinim = abs(lam[0].imag) > 1e-9

        if buyuk < 1:
            durum = "kararlı"
            durum += ", salınımlı" if salinim else ", düz"
            yo = math.log(0.5) / math.log(buyuk)
            durum += f" (yarı ömür {yo:.0f} ay)" if yo < 600 else " (çok yavaş, >50 yıl)"
        else:
            durum = "KARARSIZ"

        def yaz(z):
            return f"{z.real:.3f}{z.imag:+.3f}i" if salinim else f"{z.real:.3f}"

        print(f"{kisa:<6}{olcu:<12}{rho:>7.3f}{phi:>7.2f}{iz:>8.3f}{det:>8.3f}"
              f"{yaz(lam[0]):>16}{yaz(lam[1]):>16}{buyuk:>14.3f}   {durum}")