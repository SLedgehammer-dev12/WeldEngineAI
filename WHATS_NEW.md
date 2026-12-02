# Neler Yeni — WeldEngineAI v1.1.0

**Sürüm:** `v1.1.0`  
**Tarih:** 2026-12-03

---

### v1.1.0 Yenilikleri

- **Köşe Kaynağı (Fillet Weld) `1F`–`6F` & Görselleştirme İyileştirmeleri:**
  - Alın (`1G`–`6G`) ve köşe (`1F`–`6F`) kaynak pozisyonlarının ayrıştırılması, köşe kaynağı 2D kesit güncellemeleri ve 3D pozisyon kılavuzları + canlı pozisyon bilgi kartı.
- **Köşe Kaynağı PQR Test Planı & Simetrik Numune Yerleşimi:**
  - Köşe kaynağı PQR test numune planları ve kupon üzerinde simetrik numune kesim yerleşimi.
- **Kaynakçı & Kaynak Operatörü Yeterlilik (`WPQ` / `WOPQ`) Modülü:**
  - Kaynakçı ve kaynak operatörü yeterlilik kayıt, kapsam ve süreklilik takip modülü.
- **Güncelleme Yöneticisi (GitHub Releases + SHA-256 / Ed25519):**
  - Başlık çubuğundan açılan sürüm & güncelleme modalı, GitHub Releases kontrolü, SHA-256 bütünlük doğrulaması, zip-bomb/path-traversal korumalı çıkarma ve opsiyonel Ed25519 `.sig` imzalama CLI (`tools/update_signing.py`).

---

# Neler Yeni — WeldEngineAI v1.0 (What's New)

**Sürüm:** `v1.0.0` (`v1.0`)  
**Tarih:** 2026-12-02

---

## WeldEngineAI v1.0 Genel Bakış

**WeldEngineAI**, boru hattı ve basınçlı kap kaynak mühendisliği süreçlerini tek çatı altında toplayan, **tamamen çevrimdışı (offline)** masaüstü/web tarayıcı tabanlı akıllı **pWPS / PQR / WPQ / NDT ve WPS Denetim Platformudur**. Uygulama tüm verileri yerel olarak (`127.0.0.1`) işler; internet bağlantısı gerektirmez.

---

### v1.0.0 Öne Çıkan Özellikler ve Yenilikler

#### 1. Çoklu Uluslararası Kaynak Standartları Motoru
- **API Standard 1104 (22nd Ed. + Errata 1 & Addendum 1 / 2026):**
  - Section 5 (Manuel/Yarı-Otomatik), Section 12 (Mekanize/Otomatik), Annex A (Alternatif Kabul ±%10 ısı girdisi), Annex B (Servis İçi / Hot-Tap Kaynak & Tablo B.4) ve Section 10 (Tamir Kaynağı Table 9/10/11).
  - **Addendum 1 (2026) Uyumluluğu:** Tablo 21 Grup 5 metal-özlü teller (`E70C-3M`, `E70C-6M`, `E80C-Ni1`, `E80C-Ni2`), §9.7 / Tablo 8 **3 kademeli yanma oluğu (undercut)** derinlik + sürekli uzunluk kuralı, §10.3.6.4.3 makrokesit → §9.6.2.1 bağlantısı ve §10.6 tamir NDT minimum muayene uzunluğu (`max(L, 50) + 100 mm`).
- **ASME BPVC Section IX (2023) & Section VIII Div. 1:**
  - QW-451.1 kalınlık/dolgu metali yeterlilik aralıkları, QW-403.6 darbe testi alt kalınlık kuralları, QW-290 Temper Bead katman oranları ve UCS-66 / UCS-68(c) MDMT muafiyet motoru.
- **EN ISO 15614-1:2017+A1:2019 (Seviye 1 & Seviye 2):**
  - ISO/TR 15608 malzeme gruplandırması, Tablo 5/6/7 kalınlık/çap aralıkları, Tablo 1 tahribatlı/tahribatsız test matrisi ve EN ISO 15609-1 WPS PDF üretimi.
- **EN 1011-2 & ASME B31.8 Termodinamik Altyapı:**
  - Sürekli `CET`/`HD`/`Q` ön ısıtma hesabı, net ısı girdisi ve birleşik kalınlık (`d_combined`) tabanlı 2D/3D `t8/5` soğuma süresi, hidrojen post-heat / bake-out denetimi ve Annex B PRCI/B31.8 burn-through güvenlik zarfı.

#### 2. Akıllı pWPS Üretimi & Katman / Çoklu-Paso (Split-Pass) Modeli
- Boru çapı (NPS/SCH), et kalınlığı, kaynak ağzı ve elektrot çapına göre otomatik **katman ve yan yana paso (split-pass)** hesaplaması (`layer_index`, `bead_count`, `bead_positions_mm`, `bead_span_mm`).
- **6 Üretici Marka Kataloğu (AS Kaynak, Böhler, ESAB, Gedik/GeKa, Lincoln Electric, Magmaweld)** ile çap bazlı gerçekçi amper/voltaj/ilerleme hızı zarfları ve canlı SVG Isı Girdisi Göstergesi.
- Proje bazlı katman varsayılanlarının kaydedilmesi ve forma tek tıkla geri yüklenmesi.

#### 3. Etkileşimli 2D CAD Kesit & 3D WebGL Görselleştirme + Teardown Simülatörleri
- **2D Kaynak Ağzı Simülatörü:** Single-V, Compound-V, Square, Single-Bevel/U/J ve Hot-Tap (Split-Tee, Saddle, Sleeve, Pad, Branch Groove Fig I-1.1-1) çok pasolu yoğun mod ve yan yana paso görünümü.
- **3D WebGL Görünümler (Three.js r128):** 3D Boru Pozisyon & Torç Yörüngesi (`1G`–`6G`), 3D PQR Numune Kesim Yerleşimi ve yarı kesit çok pasolu kupon görünümü.
- **3 Bağımsız 3D Teardown Simülatörü (`static/sims/`):**
  - **Hot-Tap Teardown** (ASME B31.8 / API 1104 Delme & Kaynak)
  - **PQR Numune Teardown** (ASME IX / API 1104 Patlatılmış Kupon)
  - **Çok Pasolu & HAZ Termal Simülatör** (QW-410 / QW-290 / EN 1011-2)

#### 4. PQR Yönetimi, Bağımsız WPS Denetimi, WPQ & NDT
- **PQR Tescil ve Kanıt Belgesi Arşivi:** Tahribatlı test sonuçları değerlendirme, Excel/CSV dışa aktarma (formül enjeksiyon korumalı), SHA-256 bütünlüklü dosya yükleme ve ISO 3834-2 eksik belge takibi.
- **Bağımsız WPS vs PQR Denetim Motoru:** Çok değişkenli kural taraması, kök neden açıklaması ve tek tıkla **Otomatik Uyumlama (Auto-Fix)**.
- **Resmi PDF Sertifikaları (ReportLab):** API 1104 WPS/PQR, ASME QW-482/QW-483, EN ISO 15609-1/15614-1 WPQR ve WPS Denetim Raporu PDF çıktıları (Unicode DejaVuSans Türkçe karakter destekli).
- **WPQ & NDT Modülleri:** Kaynakçı yeterlilik aralık takibi (QW-452 / API 1104 §6) ve RT/UT/MT/PT/VT kusur kabul hesaplayıcısı.

#### 5. Çapraz Platform Masaüstü Kurulum Paketleri (v1.0)
- **Windows x64 (`Setup.exe` + `Portable.zip`):** PyInstaller tek-klasör + Inno Setup 6 kurulum sihirbazı (yönetici izni gerektirmez, otomatik tarayıcı açılışı).
- **macOS Apple Silicon M1 / M2 / M3 / M4+ (`arm64 .dmg`):** Yerel `arm64` `.app` paketi ve `/Applications` kısayollu `.dmg` disk imajı.
- Kalıcı kullanıcı veritabanı ve belgeler kullanıcı veri klasöründe (`%LOCALAPPDATA%\WeldEngineAI` veya `~/Library/Application Support/WeldEngineAI`) saklanır; güncelleme sırasında veriler korunur.
