import json
import sqlite3
import urllib.request
import urllib.error
from datetime import datetime

SERILER = {
    "politika_faizi": ("TP.BISPOLFAIZ.TUR", None),
    "tufe": ("TP.TUKFIY2025.GENEL", None),
    "enf_beklenti": ("TP.ENFBEK.PKA12ENF", "5"),
    "dolar_kur": ("TP.DK.USD.A.YTL", "5"),
}
BASLANGIC = "01-01-2010"
BITIS = datetime.today().strftime("%d-%m-%Y")   # bugüne kadar: her çalıştırmada güncel veri

TABANLAR = [
    "https://evds3.tcmb.gov.tr/igmevdsms-dis/",
    "https://evds2.tcmb.gov.tr/service/evds/",
]

with open("anahtar.txt") as f:
    ANAHTAR = f.read().strip()


def tarih_coz(s):
    for bicim in ("%d-%m-%Y", "%Y-%m", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, bicim).date().isoformat()
        except ValueError:
            pass
    return None


def sayi(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cek(kod, frekans):
    for taban in TABANLAR:
        url = (f"{taban}series={kod}&startDate={BASLANGIC}"
               f"&endDate={BITIS}&type=json")
        if frekans:
            url += f"&frequency={frekans}&aggregationTypes=avg"
        istek = urllib.request.Request(url, headers={"key": ANAHTAR})
        try:
            with urllib.request.urlopen(istek, timeout=60) as r:
                govde = r.read().decode("utf-8")
                print("Durum:", r.status, "|", taban)
            return json.loads(govde)["items"]
        except urllib.error.HTTPError as e:
            print("Durum:", e.code, "|", taban)
            print(e.read()[:300])
        except Exception as e:
            print("Hata:", taban, e)
    return None


con = sqlite3.connect("faiz.db")

for isim, (kod, frekans) in SERILER.items():
    print("\n==", isim, kod, "==")
    items = cek(kod, frekans)
    if not items:
        print("Bu seri çekilemedi.")
        continue

    deger_anahtari = [k for k in items[0].keys()
                      if k not in ("Tarih", "UNIXTIME")][0]
    satirlar = []
    for it in items:
        t = tarih_coz(it["Tarih"])
        if t:
            satirlar.append((t, sayi(it[deger_anahtari])))

    con.execute(f"DROP TABLE IF EXISTS {isim}")
    con.execute(f"CREATE TABLE {isim} (tarih TEXT, deger REAL)")
    con.executemany(f"INSERT INTO {isim} VALUES (?, ?)", satirlar)
    con.commit()

    print(len(satirlar), "satır | ilk:", satirlar[0][0], "| son:", satirlar[-1][0])
    print("İlk 2 satır:", satirlar[:2])
    print("Son 3 satır:", satirlar[-3:])

con.close()
print("\nBitti.")
