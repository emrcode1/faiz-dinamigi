# Türkiye'de Politika Faizinin Dinamiği: Fark Denklemleriyle Kararlılık Analizi

**MAT4001 Bitirme Projesi** · Ankara Üniversitesi Fen Fakültesi Matematik Bölümü · Aralık 2026
**Hazırlayan:** Emre Hamatoğlu ·  **Danışman:** Dr. Öğr. Üyesi Musa Emre Kavgacı

🔗 **Simülatörü tarayıcıda deneyin:** https://emrcode1.github.io/faiz-dinamigi/

---

## Proje ne soruyor?

Merkez bankası faizi enflasyona göre ayarlar, faiz de sonraki aylarda enflasyonu etkiler. Bu karşılıklı ilişki iki denklemli bir **fark denklemi sistemi** olarak yazılabilir. Proje üç soruya cevap arıyor:

1. Bu sistemin bir dengeye yakınsaması için hangi koşul gereklidir?
2. Bu koşul Türkiye'de 2010–2026 döneminin farklı alt dönemlerinde sağlanmış mıdır?
3. Sistem kararlıysa dengeye ne kadar sürede döner?

## Model

- **Faiz denklemi (faiz yumuşatmalı Taylor kuralı):** `r(t) = ρ·r(t−1) + (1−ρ)·[c + φ·π(t)]`
- **Enflasyon denklemi:** `π(t) − π(t−1) = d − β·[r(t−1) − π(t−1)]`

İki denklem birlikte 2×2 lineer bir sistem oluşturur. Sistemin karakteristik denklemine Zhang (2006) kitabındaki Lemma 2.8.1 uygulanarak şu sonuç ispatlanmıştır:

> **Sistemin kararlı olması için merkez bankasının enflasyona tepki katsayısı 1'den büyük olmalıdır (φ > 1).**

Bu, iktisat literatüründe *Taylor ilkesi* olarak bilinen koşulun bu model için matematiksel karşılığıdır.

## Temel bulgular

| Dönem | φ (beklenen enflasyonla) | %95 güven aralığı | Sistem |
|:--|:--:|:--:|:--|
| 2015–2017 | 0,40 | [0,26; 0,59] | Kararsız |
| 2018–2021 | 2,13 | [1,35; 2,90] | Kararlı |
| 2021–2023 | 0,02 | [−1,15; 1,56] | Kararsız |
| 2023 sonrası | 1,70 | [1,07; 2,80] | Kararlı |

- Faiz–enflasyon sistemi **2021–2023 döneminde kararsız bölgedeyken Haziran 2023'ten sonra kararlı bölgeye geçmiştir.**
- Faizin enflasyona etkisini gösteren β, geçmiş veriye kalibrasyonla **≈ 0,044** bulunmuştur; bu değerle dengeden sapmanın yarı ömrü yaklaşık **1,3 yıldır**.
- Taylor kuralı, örneklem dışı testte faizi "faiz sabit kalır" tahmininden yaklaşık **yarı yarıya daha az hatayla** öngörmüştür.

![Politika faizi, enflasyon ve beklenti](grafik_1_genel.png)

![Kararlılık haritası](grafik_5_harita.png)

## Kullanılan araçlar

- **Veri:** TCMB EVDS (politika faizi, TÜFE 2025=100, 12 ay sonrası enflasyon beklentisi)
- **Python:** numpy, pandas, matplotlib
- **SQL:** SQLite; serileri birleştirme, `LAG` pencere fonksiyonuyla yıllık enflasyon ve reel faiz hesabı
- **Yöntemler:** En küçük kareler, bootstrap güven aralığı, özdeğer analizi, kalibrasyon (ızgara araması), geriye dönük ve örneklem dışı test
- **Simülatör:** Tek dosyalık HTML/JavaScript, kurulum gerektirmez

## Dosyalar

| Aşama | Program | Yaptığı iş |
|:--|:--|:--|
| Veri | `01_veri_cek.py` | EVDS'den serileri çekip SQLite veri tabanına yazar |
| | `02_sql_analiz.py` | Serileri SQL ile birleştirir, yıllık enflasyon ve reel faizi hesaplar |
| | `04_grafikler.py` | Faiz, enflasyon ve beklenti grafiklerini çizer |
| | `14_tufe_kontrol.py` | Eski ve yeni TÜFE serilerini karşılaştırır |
| Birinci basamaktan model | `03_birinci_model.py` | Birinci basamaktan faiz denklemini tahmin eder |
| | `05_simulasyon.py` | Faz diyagramı ve simülasyon |
| Taylor kuralı | `06_taylor.py` | Taylor kuralını tahmin eder |
| | `07_guven_araligi.py` | φ için bootstrap güven aralığı |
| | `11_taylor_grafik.py` | Taylor kuralı grafikleri |
| Sistem ve kararlılık | `08_sistem.py` | İki denklemli sistemi kurar ve çözer |
| | `09_aktarim.py` | Faizin enflasyona etkisini (β) inceler |
| | `10_harita.py` | Kararlılık haritası |
| Test ve senaryo | `16_geriye_donuk_test.py` | Geriye dönük test ve β kalibrasyonu |
| | `17_orneklem_disi_test.py` | Örneklem dışı test |
| | `15_senaryo.py` | Senaryo analizi |
| Simülatör | `12_arayuz_veri.py`, `13_tek_dosya.py` | Etkileşimli simülatörü oluşturur |

## Nasıl çalıştırılır?

1. Gerekli kütüphaneleri kurun: `pip install -r requirements.txt`
2. [EVDS](https://evds3.tcmb.gov.tr)'den ücretsiz bir API anahtarı alın ve proje klasöründe `anahtar.txt` adlı bir dosyaya yazın. (Bu dosya `.gitignore` ile depodan hariç tutulmuştur.)
3. Programları numara sırasıyla çalıştırın: `python 01_veri_cek.py`, `python 02_sql_analiz.py`, …

Simülatörü çalıştırmak için hiçbir kurulum gerekmez: `index.html` dosyasını tarayıcıda açmanız yeterlidir.

---

## English summary

This project models the interaction between the Central Bank of the Republic of Türkiye's policy rate and inflation as a two-equation **linear difference-equation system** (an interest-rate-smoothing Taylor rule plus an inflation equation). Using the stability conditions for second-order difference equations (Zhang, 2006, Lemma 2.8.1), it proves that the system is stable **only if the central bank responds to inflation more than one-for-one (φ > 1)**, the Taylor principle.

Monthly data from the CBRT's EVDS database (2010–2026) were collected with Python, organized in SQLite with SQL, and estimated by least squares with bootstrap confidence intervals. The estimates show that the system was **unstable in 2021–2023 (φ ≈ 0)** and became **stable after June 2023 (φ ≈ 1.70)**. The effect of the real rate on inflation expectations was calibrated at β ≈ 0.044, implying a half-life of about 1.3 years. Results are packaged in an interactive browser-based simulator.

**Tools:** Python (numpy, pandas, matplotlib), SQL (SQLite), HTML/JavaScript
