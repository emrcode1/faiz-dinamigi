import sqlite3
import json
import re
import numpy as np

# ---------------------------------------------------------------
# Arayüz için verileri hazırla.
# ---------------------------------------------------------------
con = sqlite3.connect("faiz.db")
satirlar = con.execute(
    "SELECT tarih, faiz, enf_yillik, beklenti FROM analiz ORDER BY tarih"
).fetchall()
donemler = con.execute(
    "SELECT ad, baslangic, bitis FROM donemler ORDER BY baslangic"
).fetchall()
con.close()


def ay_kodu(tarih):
    """Tarihi "YYYY-MM" biçimine getir ("2026-10-01" ya da "10-2026" gelebilir)."""
    tarih = str(tarih)
    m = re.match(r"(\d{4})-(\d{1,2})", tarih)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    m = re.match(r"(\d{1,2})-(\d{4})", tarih)
    return f"{m.group(2)}-{int(m.group(1)):02d}"


def yuvarla(x, n=4):
    return None if x is None else round(float(x), n)


# 1) Geçmiş ve başlangıç değerleri
gecmis = [[ay_kodu(t), yuvarla(f), yuvarla(e), yuvarla(b)] for t, f, e, b in satirlar]
son = [s for s in satirlar if s[1] is not None and s[2] is not None][-1]
baslangic = {"tarih": ay_kodu(son[0]), "faiz": round(son[1], 2), "enf": round(son[2], 2)}

# 2) Dönem tahminleri (Taylor kuralı, 06_taylor.py ile aynı)
#    r(t) = b0 + b1*r(t-1) + b2*pi(t)  ->  rho = b1, phi = b2/(1-b1), c = b0/(1-b1)
ADLAR = {"1": "2010–2017", "2": "2018–2021", "3a": "2021–2023", "3b": "2023 sonrası"}
donem_sonuc = []
for ad, bas, bit in donemler:
    kod = ad.split(")")[0].strip()
    kayit = {"ad": ADLAR.get(kod, ad), "baslangic": ay_kodu(bas), "bitis": ay_kodu(bit)}
    for olcu, sutun in [("gerceklesen", 2), ("beklenti", 3)]:
        # dönemdeki aylar; r(t-1) bir önceki ayın faizi (SQL'deki LAG ile aynı)
        X, y = [], []
        for i in range(1, len(satirlar)):
            t, r, r_onceki, pi = satirlar[i][0], satirlar[i][1], satirlar[i - 1][1], satirlar[i][sutun]
            if bas <= t <= bit and None not in (r, r_onceki, pi):
                X.append([1.0, r_onceki, pi])
                y.append(r)
        if len(y) < 12:
            continue
        (b0, b1, b2), *_ = np.linalg.lstsq(np.array(X), np.array(y), rcond=None)
        kayit[olcu] = {"rho": round(b1, 4), "phi": round(b2 / (1 - b1), 4),
                       "c": round(b0 / (1 - b1), 4), "n": len(y)}
    donem_sonuc.append(kayit)

veri = {**baslangic, "gecmis": gecmis, "donemler": donem_sonuc}

with open("arayuz_veri.js", "w", encoding="utf-8") as f:
    f.write("// 12_arayuz_veri.py tarafından otomatik oluşturuldu. Elle değiştirmeyin.\n")
    f.write("const VERI = " + json.dumps(veri, ensure_ascii=False) + ";\n")

print("Başlangıç ayı :", baslangic["tarih"])
print("Politika faizi: %", baslangic["faiz"])
print("Enflasyon     : %", baslangic["enf"])
print("Geçmiş        :", len(gecmis), "ay")
print("\nDönem tahminleri (beklenen enflasyonla):")
for d in donem_sonuc:
    b = d.get("beklenti")
    if b:
        print(f"  {d['ad']:<14} rho = {b['rho']:.3f}   phi = {b['phi']:.2f}   c = {b['c']:.2f}   n = {b['n']}")
print("\nKaydedildi: arayuz_veri.js")
