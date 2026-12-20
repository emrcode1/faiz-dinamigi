import sqlite3

def yillik_enflasyon(dosya):
    con = sqlite3.connect(dosya)
    satirlar = con.execute("""
        SELECT substr(tarih, 1, 7) AS ay,
               100.0 * (deger / LAG(deger, 12) OVER (ORDER BY tarih) - 1) AS enf
        FROM tufe
        ORDER BY tarih
    """).fetchall()
    con.close()
    return {ay: enf for ay, enf in satirlar if enf is not None}


eski = yillik_enflasyon("faiz_eski.db")
yeni = yillik_enflasyon("faiz.db")
ortak = sorted(set(eski) & set(yeni))

farklar = [abs(eski[a] - yeni[a]) for a in ortak]
print(f"Ortak ay sayısı: {len(ortak)}  ({ortak[0]} – {ortak[-1]})")
print(f"Ortalama fark : {sum(farklar) / len(farklar):.3f} puan")
print(f"En büyük fark : {max(farklar):.3f} puan "
      f"({ortak[farklar.index(max(farklar))]})")

print("\nÖrnek aylar (eski / yeni yıllık enflasyon, %):")
for a in ortak[::24] + [ortak[-1]]:
    print(f"  {a}:  {eski[a]:6.2f}  /  {yeni[a]:6.2f}")

sadece_yeni = sorted(set(yeni) - set(eski))
if sadece_yeni:
    print(f"\nYeni seriyle eklenen aylar: {sadece_yeni[0]} – {sadece_yeni[-1]}"
          f" ({len(sadece_yeni)} ay)")
    for a in sadece_yeni:
        print(f"  {a}:  {yeni[a]:6.2f}")
