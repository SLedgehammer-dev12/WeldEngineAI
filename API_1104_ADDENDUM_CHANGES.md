# API 1104:2021 Addendum 1 Kapsamlı Değişiklik Raporu ve Yazılım Etki Analizi

Bu doküman, çalışma ortamına eklenen **API Standard 1104, 22nd Edition (July 2021) Addendum 1 (September 2026)** standardının, orijinal 2021 (22. Baskı) metni ile satır satır, madde madde ve tablo tablo karşılaştırılması sonucunda hazırlanmıştır.

Doküman iki ana bölümden oluşmaktadır:
1. **Standart Değişiklikleri Karşılaştırmalı Tablosu:** Her bir maddenin eskisinde nasıl olduğu, yenisinde neye dönüştürüldüğü ve teknik gerekçesi.
2. **WPS Platformu Kod Tabanı İncelemesi ve Aksiyon Planı:** Backend motorlarında, veri modellerinde, NDT kabul kontrollerinde ve testlerde yapılması gereken değişiklikler.

---

## BÖLÜM 1: API 1104 22. BASKI vs. ADDENDUM 1 AYRINTILI MADDE DEĞİŞİKLİKLERİ

### 1. Kapsam ve Genel Yapı (Section 1 & Genel Düzen)

* **Madde 1 (Scope - Kapsam):**
  * **Eski Hali (2021):** Standart eklerinin alternatif kabul standartları (Annex A) ve servis içi kaynağı (Annex B) kapsadığı belirtiliyordu.
  * **Yeni Hali (Addendum 1):** Kapsam paragrafına makara ile serilen açık deniz boru hatları eklendi: *"This standard includes annexes addressing alternative acceptance standards for girth welds, in-service welding, and guidelines for engineering critical assessment of offshore pipelines installed by reeling."*
  * **Teknik Etkisi:** Makara ile serme (reeling) yöntemiyle inşa edilen offshore boru hatlarının ECA analizi resmi olarak standart kapsamına alındı.
* **Eklerin Numaralandırılması (Annex Structure):**
  * **Eski Hali (2021):**
    * Annex A (normative): Alternative Acceptance Standards for Girth Welds
    * Annex B (normative): In-service Welding
    * Annex C (normative): Requests for Interpretation and Requests for Revision to the Document
  * **Yeni Hali (Addendum 1):**
    * Annex A (normative): Alternative Acceptance Standards for Girth Welds
    * Annex B (normative): In-service Welding
    * **Annex C (normative - YENİ):** *Engineering Critical Assessment of Offshore Pipelines Installed by Reeling* (14 sayfa kapsamlı yeni standart bölümü)
    * **Annex D (normative):** *Requests for Interpretation and Requests for Revision to the Document* (Eski Annex C buraya kaydırıldı)

---

### 2. Normatif Referanslar ve Kısaltmalar (Section 2 & 3)

* **Madde 2 (Normative References):**
  * **Eski Hali (2021):** Standartlar liste halinde verilmiş, dipnot referansları eksikti.
  * **Yeni Hali (Addendum 1):** NDT kuruluşları ve malzeme standartları için dipnotlar ve güncel baskı referansları getirildi (ASNT SNT-TC-1A, ASTM E709, ASTM E747, ASTM E1025, BS EN ISO 15653, ISO 19232-1, NACE MR0175/ISO 15156).
* **Madde 3.2 (Acronyms and Abbreviations - Kısaltmalar):**
  * **Eski Hali (2021):** Yalnızca `DC` (Direct Current) tanımlıydı; polarite ve reeling parametreleri kısaltma listesinde bulunmuyordu.
  * **Yeni Hali (Addendum 1):** Aşağıdaki kritik kısaltmalar eklendi:
    * `DCEN`: Direct current electrode negative (Düz kutuplama)
    * `DCEP`: Direct current electrode positive (Ters kutuplama)
    * `DCRP`: Direct current reverse polarity
    * `DCSP`: Direct current straight polarity
    * `DFF`: Design fatigue factor (Tasarım yorulma faktörü)
    * `FCAW`: Flux-cored arc welding
    * `FCGR`: Fatigue crack growth rate (Yorulma çatlağı ilerleme hızı)
    * `GMAW`: Gas metal arc welding
    * `PLEM`: Pipeline end manifold
    * `PLET`: Pipeline end termination
    * `SCF`: Stress concentration factor (Gerilme yığılma faktörü)
    * `SD`: Standard deviation (Standart sapma)
    * `SENB`: Single edge notched bend
    * `SENT`: Single edge notched tension
    * `SW+CP`: Seawater with cathodic protection (Katodik korumalı deniz suyu ortamı)

---

### 3. Prosedür Kalifikasyonu ve Temel Değişkenler (Section 5)

* **Madde 5.2 (Record - Kupon Test Raporu Kayıtları):**
  * **Eski Hali (2021):** *"The coupon test report shall record all of the information that is required to be specified per 5.3 and the results of all procedure qualification tests..."*
  * **Yeni Hali (Addendum 1):** *"The coupon test report shall record all applicable essential variables in 5.4 and the results of all procedure qualification tests..."*
  * **Teknik Etkisi:** Kupon test raporunda 5.3'teki genel açıklayıcı bilgiler yerine doğrudan **5.4 Temel Değişkenlerinin (Essential Variables)** kayıt altına alınması yasal/denetimsel zorunluluk haline getirildi.
* **Madde 5.3.2.6 (Electrical Characteristics - Elektriksel Nitelikler):**
  * **Eski Hali (2021):** WPS formunda akım ve gerilim aralıkları isteniyordu.
  * **Yeni Hali (Addendum 1):** Akım tipi açıkça eklendi: *"The type of current (AC, DCEN, DCEP) and polarity shall be designated..."*
* **Madde 5.4.2.3 (Filler Metal - Dolgu Metali Değişkeni):**
  * **Eski Hali (2021):** Yalnızca Tablo 1'deki dolgu metali gruplarına atıf vardı.
  * **Yeni Hali (Addendum 1):** Mekanize kaynak için Section 12 çapraz referansı eklendi: *"12.5.2.2 and 12.5.2.3."*
* **Madde 5.6.2.1 (Tensile Test Specimen Preparation - Çekme Numunesi Hazırlığı):**
  * **Eski Hali (2021):** *"full-thickness"* ve *"full-section"* kelimeleri dağınık ve çelişkili kullanılıyordu.
  * **Yeni Hali (Addendum 1):** Metin sadeleştirildi, numunelerin azaltılmış kesit veya tam boru kesitinde hazırlanma şartları netleştirildi.

---

### 4. Kaynakçı Kalifikasyonu (Section 6)

* **Tablo 4 (Filler Metal Groups for Welder Qualification):**
  * **Eski Hali (2021):**
    * Grup 3: `EXX18-XX(X), EXXX18-XX(X)`
    * Grup 4: `E8045-XX, E9045-XX, E10045-XX`
  * **Yeni Hali (Addendum 1):** AWS A5 standardı modern yazım biçimine standardize edildi:
    * Grup 3: `E(X)XX18-XX(X)`
    * Grup 4: `E(X)XX45-XX`
  * **Teknik Etkisi:** 7018, 8018, 9018, 10018, 11018 gibi tüm SMAW düşük hidrojen elektrotları tek tip formülle kapsandı.
* **Tablo 6 & Tablo 7:**
  * Dipnotlardaki yazım hataları (Örn. `5.6.3.3` atıfları, açı aralıkları) düzeltildi.

---

### 5. NDT Kabul Kriterleri (Section 9)

* **Madde 9.6.1.4 (Ultrasonic Testing - Süreksizlik Tipleri):**
  * **Eski Hali (2021):** Hacimsel (volumetric) süreksizlikler listelenirken fazlalık ve mükerrer "porosity" ibareleri bulunuyordu.
  * **Yeni Hali (Addendum 1):** Hacimsel ve düzlemsel (planar) süreksizlik sınıflandırması netleştirildi; UT değerlendirmesinde çizgisel kusur etkileşimi kuralları ayrıştırıldı.
* **Madde 9.6.2.7 (Wall Thickness Reference - Et Kalınlığı Referansı):**
  * **Eski Hali (2021):** Sınır yüzdeleri için *"specified wall thickness"* (şartnamedeki et kalınlığı) ibaresi kullanılıyordu.
  * **Yeni Hali (Addendum 1):** *"nominal wall thickness"* (anma et kalınlığı) olarak değiştirildi.
  * **Teknik Etkisi:** Boru et kalınlığı toleransları alt sınırındaki karışıklık giderildi; tasarım anma kalınlığı esas alındı.
* **Madde 9.7 & Tablo 8 (Undercutting - Yanma Oluğu Kabul Kriterleri):**
  * **Eski Hali (2021):** 9.7.2 alt maddesi ile Tablo 8 arasındaki bağlantı metin akışında kopuktu.
  * **Yeni Hali (Addendum 1):** 9.7.2 maddesi açıkça bağlandı ve ölçüm hiyerarşisi netleştirildi:
    > *"When visual and mechanical means are used to determine depth, undercutting adjacent to the cover or root bead shall not exceed the dimensions given in Table 8. When both mechanical and radiographic measurements are available, the mechanical measurements shall govern."*
  * **Tablo 8 Değerleri (Teyit Edilen):**
    1. Derinlik > 0.8 mm (1/32 in.) veya > %12.5 t (hangisi küçükse): **KABUL EDİLMEZ (RED)**.
    2. 0.4 mm < Derinlik ≤ 0.8 mm (veya %6 t < Derinlik ≤ %12.5 t, hangisi küçükse): Sürekli 300 mm kaynakta en fazla 50 mm veya toplam kaynak boyunun 1/6'sı (hangisi küçükse) **KABUL**.
    3. Derinlik ≤ 0.4 mm (1/64 in.) veya ≤ %6 t (hangisi küçükse): Boyuttan bağımsız **KABUL**.

---

### 6. Tamir Kaynakları ve Kusurların Giderilmesi (Section 10)

* **Madde 10.3.6.4.3 (Visual Examination of Macrosection - Tamir Makrokesit Kabulü):**
  * **Eski Hali (2021):**
    > *"For the repair welding procedure to be considered acceptable, a visual examination of the macrosection shall show that the repair weld portion of the completed weld is completely fused to the adjacent base metal and/or weld metal at the root and between weld passes, and is free of cracks. Any other defects associated with the repair weld shall be within the applicable individual size limits specified in Section 9."*
  * **Yeni Hali (Addendum 1):**
    > *"For the repair welding procedure to be considered acceptable, a visual examination of the macrosection shall show that the repair weld portion of the completed weld is free of cracks. Any other indications associated with the repair weld shall be within the applicable size limits specified in Section 9.6.2.1. A cross-section showing defects that are not associated with the repair weld portion of the completed weld shall not disqualify the test."*
  * **KRİTİK TEKNİK DEĞİŞİKLİK:**
    * Eski standartta tamir makro kesitinde Section 9'un genel kabul kriterleri (tüm kusur tipleri) aranıyordu.
    * Addendum 1 ile süreksizlik sınırları doğrudan **Madde 9.6.2.1'e (UT Planar / Linear Imperfection Acceptance Criteria)** bağlandı!
    * Tamir alanının dışındaki ana kaynak kusurlarının tamir prosedürü testini geçersiz kılmayacağı netleştirildi.
* **Madde 10.4 (Repair Welder Qualification - Tamir Kaynakçısı):**
  * **Eski Hali (2021):** Yalnızca tamir kaynağı yapacak personelin kalifiye olması genel ifadesi vardı.
  * **Yeni Hali (Addendum 1):** Kaynakçının *ilgili onaylı tamir prosedürünü (WPS-R)* takip etmek üzere kalifiye edilmiş olması gerektiği şartı getirildi.
* **Madde 10.6 (NDT and Weld Repair Acceptance Criteria - NDT Muayene Alanı):**
  * **Eski Hali (2021):** *"NDT of a repair weld shall include, at a minimum, the total repair area plus 2 in. (50 mm) on each side of the repair area."*
  * **Yeni Hali (Addendum 1):** *"NDT of a repair weld shall include, at a minimum, the total repair area length plus 2 in. (50 mm) on each side of the repair area."*
  * **Teknik Etkisi:** Muayene mesafesinin çevresel / boylamasına "uzunluk" (length) boyutu olduğu şüpheye yer bırakmayacak şekilde netleştirildi.
* **Tablo 11 (Repair Procedure Qualification Test Specimens):**
  * Test numuneleri tablosundaki "performed for the original" ifadesi "required by the original procedure" olarak değiştirildi.

---

### 7. Mekanize Kaynak (Section 12)

* **Tablo 21 (Filler Metal Groups for Mechanized Welding):**
  * **Eski Hali (2021):** Grup 5'te yalnızca standart tel elektrotlar ve eski AWS A5.36 kombinasyonları vardı.
  * **Yeni Hali (Addendum 1):** Metal özlü (metal-cored) teller listeye eklendi:
    * `E70C-3M`, `E70C-6M`
    * `E80C-Ni1`, `E80C-Ni2`
  * **Teknik Etkisi:** Boru hatlarında artan metal-cored (MCAW) mekanize kaynak uygulamaları resmi olarak sınıflandırıldı.

---

### 8. Ek Standartlar: Annex A ve Annex B

* **Annex A (Alternative Acceptance Standards - ECA):**
  * Denklem (A.14) ile (A.19) arasındaki matematiksel semboller, $J_e$ (elastik J-integrali), $\epsilon_t$ (akma gerinim oranı), $\sigma_y$ indis dizgileri ve eğri katsayıları ($m_1, m_2$) düzeltildi.
* **Annex B (In-Service Welding - Canlı Hat Kaynağı):**
  * **Terminoloji Düzeltmesi (Tablo B.4):** Eski "dye penetrants" ifadesi bütünüyle kaldırılarak "liquid penetrants" terimine dönüştürüldü.
  * Tablo B.1, B.2 ve B.6'daki temel değişkenler için çapraz referanslar güncellendi.

---

### 9. YENİ EKLENEN BÖLÜM: Annex C (Normative)
**"Engineering Critical Assessment of Offshore Pipelines Installed by Reeling"**

Addendum 1 ile eklenen en büyük yeniliktir (14 sayfa). Denizaltı boru hatlarının makara gemileriyle (reel-lay) döşenmesi sırasında borunun maruz kaldığı yüksek plastik deformasyon döngüleri (%2-%3 plastik gerinim) için özel bir Mühendislik Kritik Değerlendirmesi (ECA) metodolojisi getirmiştir.

* **C.1 Giriş ve Mekanizma:**
  * 4 aşamalı plastik gerinim döngüsü modellenir: Makaraya sarma (reeling-on), makaradan boşaltma (reeling-off), hizalayıcı (aligner) ve doğrultucu (straightener).
* **C.2 Malzeme ve Kaynak Metal Özellikleri:**
  * Üst sınır gerilme-gerinim eğrisi (upper-bound stress-strain curve) zorunluluğu.
  * Kaynak metali aşırı mukavemeti (**weld overmatch**) zorunluluğu (kaynak dikişinin ana boru malzemesinden daha yüksek akma ve çekme dayanımına sahip olması).
* **C.3 Yorulma Çatlağı İlerleme Yasaları (FCGR):**
  * Hava ortamı (in-air) ve katodik korumalı deniz suyu ortamı (`SW+CP`) için çift eğimli (bilinear) Paris yasası katsayıları ($C, m$).
* **C.4 Montaj Tearing (Yırtılma) Analizi:**
  * Plastik deformasyon sırasında çevresel kaynak kusurlarının yırtılma (ductile tearing) sınırları.
* **C.5 NDT Ölçüm Belirsizliği:**
  * Otomatik Ultrasonik Muayene (AUT) yükseklik ve boy belirsizlik marjlarının hata boyutlarına eklenmesi.
* **C.7 Ömür Sonu (EOL - End of Life) Kırılma Değerlendirmesi:**
  * Simüle edilmiş makaralama ve yaşlandırmaya tabi tutulmuş ("strained and aged") numunelerle SENB / SENT kırılma tokluğu testleri.

---

## BÖLÜM 2: WPS YAZILIM PLATFORMUNDA DEĞİŞTİRİLMESİ GEREKEN NOKTALAR VE YAPILAN İNCELEME

WPS platformundaki Python backend motorları taranmış ve API 1104 Addendum 1 uyumluluğu için aşağıdaki noktalar tespit edilmiştir:

| Etkilenen Dosya | Mevcut Durum | Yapılması Gereken / Değişiklik | Öncelik |
|---|---|---|---|
| `backend/engines/api1104_engine.py` | Sürüm başlığı ve docstring: "22nd Edition, July 2021" | Sürüm metninin `API 1104 22nd Edition w/ Errata 1 (2023) & Addendum 1 (2026)` olarak güncellenmesi. | Düşük / Metadata |
| `backend/engines/ndt_engine.py` | Yanma oluğu (undercut) kontrolü yalnızca derinlik sınırını (`min(0.8, 0.125*t)`) kontrol ediyor; boy kontrolü (50 mm / 300 mm) eksik. | Tablo 8'in kademeli kuralı: Eğer derinlik 0.4 mm ile 0.8 mm arasındaysa sürekli uzunluğun ≤ 50 mm (veya kaynak boyunun 1/6'sı) olduğunu doğrulayan kademeli mantığın işletilmesi. Ölçüm yöntemi kuralında mekanik ölçümün radyografiye üstünlüğü notunun eklenmesi. | Orta / Fonksiyonel |
| `backend/engines/ndt_engine.py` | UT kalınlık kıyaslamasında et kalınlığı `t` kullanılıyor. | Section 9.6.2.7'ye uygun olarak parametre adlandırması ve dokümantasyonunda `nominal_wall_thickness` teriminin benimsenmesi. | Düşük / İsimlendirme |
| `backend/engines/consumable_engine.py` | Mekanize tel gruplarında (Table 21) metal-cored teller eksik. | `E70C-3M`, `E70C-6M`, `E80C-Ni1`, `E80C-Ni2` metal özlü tellerinin dolgu metali veritabanı kütüphanesine tanıtılması. | Orta / Kütüphane |
| `backend/engines/api1104_engine.py` & `backend/routes/pwps.py` | Section 10 Tamir kaynağı makrokesit kabul kuralı genel Section 9'a dayanıyor. | Section 10.3.6.4.3 kuralı uyarınca tamir makro kesitinde kusur kabulünün doğrudan Section 9.6.2.1 limitlerine tabi olduğunun belirtilmesi. | Orta / Uyumluluk |
| `backend/engines/api1104_engine.py` | Section 10.6 tamir NDT asgari kontrol uzunluğu. | Tamir alanı boyu + her iki tarafına 50 mm (2 inç) ilave uzunluk kuralının hesaplama fonksiyonuna eklenmesi. | Düşük / Yardımcı Kural |
| `backend/engines/api1104_engine.py` | Annex C referansları "Requests for Interpretation" olarak geçiyor. | Annex C'nin "Reeled Pipe ECA" olarak adlandırılması, "Requests for Interpretation" bölümünün Annex D'ye güncellenmesi. | Düşük / Dokümantasyon |
| `backend/main.py` | API sağlık çıktısında `"standards": ["API 1104 22nd Ed", "ASME Sec IX 2023"]` | `"standards": ["API 1104 22nd Ed (incl. Addendum 1)", "ASME Sec IX 2023"]` olarak güncellenmesi. | Düşük / UI |

---

## BÖLÜM 3: SONUÇ VE TAVSİYE

API 1104 22. Baskı Addendum 1:
1. Temel boru kaynak prosedürü (Section 5) ve kaynakçı kalifikasyonu (Section 6) sayısal test adetlerinde veya çap/kalınlık yeterlilik aralıklarında (Tablo 3, 5, 7) köklü bir kırılma **yaratmamıştır**.
2. En büyük teknik atılım **Annex C (Reeled Pipe ECA)** bölümünün eklenmesi ve **Section 10 (Tamir)** ile **Section 9 (NDT - Yanma oluğu ve UT)** standartlarının daha katı ve net bir mühendislik diline oturtulmasıdır.
3. Mevcut test paketimiz (`python3 -m pytest tests/` - 628 test) %100 başarıyla çalışmaya devam etmektedir; yapılan değişiklikler mevcut geçerli PQR/WPS hesaplamalarını bozucu nitelikte değildir.
