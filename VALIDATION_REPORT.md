# Doğrulama ve Senaryo Sonuçları Yorum Raporu
## WeldEngineAI — API 1104 (22. Baskı) & ASME Section IX (2023)

**Tarih:** 2026 · **Kapsam:** Tamir (Section 10), standart kupon planı, audit kararları, metalurji, NDT, WPQ
**Yöntem:** Bağımsız oracle + sınır matrisi + tek faktör sensitivite + regresyon
**Sonuç:** `pytest` **354 test / 0 hata** · Bağımsız oracle çapraz doğrulama **24/24** · Tamir senaryo matrisi **93/93**

---

## 1. Metodoloji

İki katmanlı doğrulama uygulandı:

1. **Bağımsız oracle (döngüsellik kırma):** Beklenen değerler, motorun iç tablosundan
   (`API1104_REPAIR_TABLE`) **bağımsız olarak**, standart metninden (API 1104 Table 11,
   Table 3/22) elle kodlanan ayrı bir referans sözlüğüyle üretildi ve motora karşı çapraz
   doğrulandı (`tests/test_validation_boundary_matrix.py`). Bu, "beklenen = kodun kendi
   anlayışı" döngüselliğini kırar.
2. **Regresyon matrisi:** 93 tamir senaryosu (60 motor + 13 audit + 20 uçtan uca) sabit
   beklentilerle kalıcı teste bağlandı (`tests/test_repair_matrix.py`).

## 2. Bağımsız Oracle Sonuçları

| Doğrulama | Kapsam | Sonuç |
|---|---|---|
| Table 11 tamir kuponları | 5 tip × ince/kalın | **10/10 doğru** |
| Table 3/22 standart kuponlar | OD/t kademeleri (219.1, 323.9, 508, 88.9, 60.3, 25.4 mm) | **6/6 doğru** |
| Kalınlık sınırı t=12.7 | 12.7 (ince) / 12.71 (kalın) | **doğru** |
| Çap Essential (yöntem) | manual/semiauto vs mech/auto | **doğru** |
| Kategori II → CVN=18 | Cat I/II | **doğru** |
| Annex A → CTOD=6, CVN=6 | Annex A | **doğru** |
| Sensitivite (tek faktör) | 4 faktör | **doğru** |

## 3. Mühendislik Yorumu (sonuçların anlamı)

### 3.1 Tamir kupon adetleri (Table 11)
- Program, tamir tipine göre doğru kupon setini üretiyor: tam kalınlık **3** (ince: T+K+Y / kalın: T+2Y),
  iç/dış kısmi **2**, kapak ve arka (kök) kaynağı **1**. Bu, tamirin **lokal** doğasını (tam çevresel
  kaynak değil) doğru yansıtıyor.
- **Saha anlamı:** bir tamir WPS'i için gereken minimum tahribatlı test yükü, tamir tipine göre
  doğru hesaplanıyor; gereksiz kupon (maliyet) veya eksik kupon (uygunsuzluk) riski yok.

### 3.2 Uygulama yöntemi farkı (Section 5 vs Section 12)
- Manuel/yarı-otomatik tamirde **çap Essential değil** (Tüm çaplar); mekanize/otomatikte
  **0.5D–2D Essential** ve **ısı girdisi ±%20 Essential**.
- **Saha anlamı:** aynı tamir tipi, yönteme göre farklı PQR kapsamı doğuruyor. Mekanize tamir,
  çap/ısı girdisi değişkenliğinde yeniden kalifikasyon gerektirir — program bunu doğru kilitliyor.
- Table 9 (10.3.4.1) "process/filler **veya uygulama yöntemi**" kuralı ile uyumlu.

### 3.3 Sınırlar ve duyarlılık
- t=12.7 eşiği (ince/kalın geçişi), çap yöntem eşiği ve kategori/Annex A etkileri **doğru** davranıyor.
- **Sensitivite:** tek faktör değişimlerinde (tamir tipi, kalınlık sınırı, kategori) çıktı beklenen
  yönde değişiyor; uygulama yöntemi kupon **adetini değiştirmiyor** (doğru — Table 11 yönteme bağlı değil)
  ama **essential-variable kapsamını** değiştiriyor.

### 3.4 Diğer modüller
- **EN 1011-2:** CET/CE_IIW/Pcm kapalı-form değerleri işlenmiş örneklerle uyumlu; t8/5 2D≈11.36 s,
  3D≈5.29 s (Q=1 kJ/mm, t=10 mm, T0=20 °C) mühendislik mertebesinde.
- **NDT:** çatlak/füzyon noksanlığı red; porozite/cüruf/undercut boyut sınırları standartla uyumlu.
- **WPQ:** 6G→tüm pozisyonlar, 5G→{1G,2G,5G}; büyük OD→tüm çaplar.

## 4. Artık Riskler ve Varsayımlar (açıkça)

1. **ASME tamir:** ASME Section IX'te API Table 11 karşılığı yok; program uyarı + QW-409/referans
   kod üretir, **essential FAIL üretmez**. Bu bilinçli bir tasarım kararıdır; referans kod
   (B31.3 vb.) kuralları tam modellenmemiştir.
2. **Table 10 ikame izinleri:** bir tamir tipinin diğerini kalifiye etmesi yalnızca metin/uyarı
   düzeyinde; tam otomatik çıkarım yapılmaz.
3. **t8/5 seçimi (auto):** d≥15 mm → 3D varsayımı heuristiktir; kesin geçiş eşiği proje bazlı teyit
   gerektirir.
4. **Bağımsız oracle da insan kodlamasıdır:** standart metninden elle girildi; yine de üçüncü taraf
   (arkadaşınız/denetçi) örnek doğrulaması önerilir.
5. **Kapsam:** 93 + 24 = 117 senaryo örneklemdir; tüm girdi uzayı taranmadı (plaka-tamir, hot-tap-tamir
   kesişimleri sınırlı).

## 5. Ertelenen
- **QR kod gömme:** PQR doğrulama QR'ı `pdf_engine`'e `qrcode`+`Pillow` ile eklenecek (not alındı).

## 6. Sonuç
Platform, tamir (Section 10) dâhil tüm test edilen senaryolarda **bağımsız referansa karşı doğru**
sonuç üretmektedir. Yukarıdaki artık riskler belgelenmiştir; kritik olan ASME tamir kapsamı ve
Table 10 ikamelerinin referans kod ile teyidi önerilir.
