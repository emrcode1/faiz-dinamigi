import sqlite3

con = sqlite3.connect("faiz.db")

con.executescript("""
DROP VIEW IF EXISTS ana_tablo;
DROP VIEW IF EXISTS analiz;

CREATE VIEW ana_tablo AS
SELECT
    p.tarih AS tarih,
    p.deger AS faiz,
    ROUND((t.deger / LAG(t.deger, 12) OVER (ORDER BY p.tarih) - 1) * 100, 2)
        AS enf_yillik,
    b.deger AS beklenti,
    ROUND(k.deger, 2) AS kur,
    ROUND((k.deger / LAG(k.deger, 12) OVER (ORDER BY p.tarih) - 1) * 100, 2)
        AS kur_yillik,
    p.deger - LAG(p.deger) OVER (ORDER BY p.tarih) AS delta_faiz
FROM politika_faizi AS p
LEFT JOIN tufe         AS t ON p.tarih = t.tarih
LEFT JOIN enf_beklenti AS b ON p.tarih = b.tarih
LEFT JOIN dolar_kur    AS k ON p.tarih = k.tarih;

CREATE VIEW analiz AS
SELECT *,
       ROUND(faiz - enf_yillik, 2) AS reel_expost,
       ROUND(faiz - beklenti, 2)   AS reel_exante
FROM ana_tablo;
""")


def goster(baslik, sutunlar, sorgu):
    print("\n==", baslik, "==")
    print(sutunlar)
    for satir in con.execute(sorgu):
        print(satir)


goster("1) Her sütunda kaç dolu değer var?",
       "(toplam, enflasyon, beklenti, kur_yillik)",
       """SELECT COUNT(*), COUNT(enf_yillik), COUNT(beklenti), COUNT(kur_yillik)
          FROM analiz""")

goster("2) Beklenti serisi ne zaman başlıyor?",
       "(ilk dolu tarih)",
       "SELECT MIN(tarih) FROM analiz WHERE beklenti IS NOT NULL")

goster("3) Son 6 ay",
       "(tarih, faiz, enflasyon, beklenti, kur, kur_yillik, reel_exante)",
       """SELECT tarih, faiz, enf_yillik, beklenti, kur, kur_yillik, reel_exante
          FROM analiz ORDER BY tarih DESC LIMIT 6""")

goster("4) Yıllık ortalamalar",
       "(yıl, faiz, enflasyon, beklenti, kur_yillik, reel_expost, reel_exante)",
       """SELECT SUBSTR(tarih, 1, 4) AS yil,
                 ROUND(AVG(faiz), 2),
                 ROUND(AVG(enf_yillik), 2),
                 ROUND(AVG(beklenti), 2),
                 ROUND(AVG(kur_yillik), 2),
                 ROUND(AVG(reel_expost), 2),
                 ROUND(AVG(reel_exante), 2)
          FROM analiz
          GROUP BY yil
          ORDER BY yil""")

con.close()
print("\nBitti.")