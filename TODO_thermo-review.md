# TODO — Termodinamik Altyapı Derin İncelemesi (WeldEngineAI / WPS)

> Bulgu listesi (uygulama önerileri içerir; patch/diff içermez).
> Her madde takip edilebilir bir checkbox'tır. İddialar repo'daki lisanslı standart
> metinlerinden doğrulanmıştır: API 1104 (22nd) Tablo 1 ve 5.4.2.x, Annex B / Tablo B.4;
> ASME IX (2023) QW-290, QW-406, QW-407, QW-409.1/.26/.29, QW-451.1;
> ASME B31.8 (2025) §824, §825, §831.4.1/.2(j), §851.4.4; ASME II Part D.
> EN 1011-2 Ek C (C.2–C.8) kamu kaynağından doğrulanmıştır.

---

## Kapsam

- **İncelenen modüller**: `backend/engines/heat_input.py`, `thermal_engine.py`, `consumable_engine.py`,
  `backend/routes/pwps.py` (termal akış), `backend/routes/materials.py`, `backend/engines/audit_engine.py`
  (termal denetimler), `backend/database/seed_data.py` (sarf zarfı), `static/js/heat_gauge.js`,
  `static/js/app.js` (termal UI), `tests/test_thermal_engine.py`, `test_thermal_package_en1011.py`,
  `test_heat_input.py`.
- **Kapsam dışı bırakılan (doğru bulunan, bulgu yazılmayan)**: CE_IIW/Pcm/CET formülleri; Rykalin 2D/3D
  denklemleri; ark enerjisi denklemi; API 1104 Tablo B.4 değerleri ve interpolasyonu; API 1104 Tablo 1
  eşikleri (±%20, 260 °C, +55 °C); B31.8 §831.4.2(j) hot-tap uç köşe kaynağı bacak/boğaz kuralları.
  Bu maddeler bespoke testlerle korunmalıdır.

---

## Bulgular

### Kritik

- [x] **CR-THERMO-1.1 [İki paralel ön ısıtma modeli çelişkili sonuç üretiyor]** (uygulandı; P0 kapanışı tamamlandı — `governing_preheat_c` EN 1011-2 Ek C.8 danışma değeridir, ancak **yasal zorunlu minimumun (QW-406/B31.3) altına inmez** ve `preheat_max_c` tavanını aşmaz; `preheat.preheat_temp_c` nihai değere hizalandı, tarama tabanı `preheat_consistency`'de korunuyor)
  - **Şiddet**: Kritik
  - **Yer**: `backend/engines/thermal_engine.py:194-331` (basamaklı CE/Pcm/et modeli) ile `:700-753` (CET + sabit eklemeli model); ikisi de `get_complete_thermal_package` içinde birlikte dönüyor (`:539-549`).
  - **Açıklama**: Aynı girdi için iki farklı ön ısıtma değeri üretiliyor ve ikisi de kullanıcıya gösteriliyor. X52 / t=12 mm / ortam 20 °C / selülozik / H10 örneği: tarama modeli **50 °C**, EN eklemeli model **75 °C**, EN 1011-2 C.8 gerçek denklemi **48.9 °C**. Ayrıca eklemeli modeldeki 0/25/50 °C hidrojen ve 0/50/100/150 °C CET basamakları standartta yoktur; EN yöntemi sürekli `HD` (ml/100g) ve `Q` (kJ/mm) kullanır.
  - **Öneri**: Tek doğruluk kaynağına indir; EN 1011-2 C.8 kapalı formunu uygula: `Tp = 697·CET + 160·tanh(d/35) + 62·HD^0.35 + (53·CET−32)·Q − 328`. Basamaklı tarama modelini kaldır veya yalnız "P-No bazlı yasal taban" olarak ayrı ve açık etiketle.

- [x] **CR-THERMO-1.2 [t8/5 brüt ısı girdisiyle hesaplanıyor (net yerine)]**:
  - **Şiddet**: Kritik
  - **Yer**: `backend/engines/thermal_engine.py:589-590`; veri kaynağı `backend/routes/pwps.py:1347` (`passes[0].heat_input_kj_mm` = brüt).
  - **Açıklama**: EN 1011-2 ısı girdisi Q = k·E (net) tanımlar; motorda `calculate_net_heat_input` mevcut (`heat_input.py:46-59`) ancak t8/5 yolunda kullanılmıyor. Etki (Q=1, d=10, k=0.8): 2D t8/5 **11.36 s → 7.27 s**, yani %36 hatalı iyimser soğuma süresi.
  - **Öneri**: t8/5 ve EN ön ısıtma hesabına net ısı girdisini geçir (`passes[*].net_heat_input_kj_mm`); API'de `heat_input_kj_mm` ile `net_heat_input_kj_mm` alanlarını açıkça ayır ve UI'da ikisini etiketle.

- [x] **CR-THERMO-1.3 [Birleşik kalınlık (d2+d3) t8/5 hesabına girmiyor]**:
  - **Şiddet**: Kritik
  - **Yer**: `backend/engines/thermal_engine.py:588-590`.
  - **Açıklama**: `d_combined = d1+d2+d3` hesaplanıp çıktıya yazılıyor, ancak `calculate_t8_5(q, wall_thickness_mm, …)` çağrısı d1'i kullanıyor. Fitting/ataşman kalınlıkları soğuma süresini değiştirmiyor; 2D denklemi `(Q/d)²` olduğundan hata doğrudan karesel yansır. Mevcut test (`tests/test_thermal_package_en1011.py:59-61`) yalnız raporlanan alanı doğrular, t8/5'e etkisini test etmez.
  - **Öneri**: `calculate_t8_5(q, d_combined, …)` geçir; d2/d3 duyarlılık testi ekle.

- [x] **CR-THERMO-1.4 [2D/3D geçiş eşiği sabit 15 mm; gerçek eşik ısı girdisine bağlı]**:
  - **Şiddet**: Kritik
  - **Yer**: `backend/engines/thermal_engine.py:686`.
  - **Açıklama**: Motorun kendi denklemleri eşitlendiğinde (T0=20 °C) geçiş kalınlığı **d_t = 14.67·√Q** olur: Q=0.5 → 10.4 mm, Q=1 → 14.7 mm, Q=2 → 20.7 mm. Sabit `d≥15` yalnız Q≈1 için doğrudur; Q=0.5'te d=12 mm yanlışlıkla 2D (t8/5 fazla), Q=2'de d=18 mm yanlışlıkla 3D (t8/5 eksik) seçilir.
  - **Öneri**: Geçiş kalınlığını formülden hesapla; EN'deki F2/F3 şekil faktörlerini parametre olarak ekle ve varsayılanlarını belgele.

- [x] **CR-THERMO-1.5 [P-No 5B/5C (SA-335 P5/P9) ön ısıtma dalı yok]**:
  - **Şiddet**: Kritik
  - **Yer**: `backend/engines/thermal_engine.py:233-260`; malzeme kayıtları `:109-116` (`p_no: "5B"` / `"5C"`).
  - **Açıklama**: Yalnız P-No 4 ve `["5A", 5]` işleniyor. P5/P9, karbon çeliği taramasına düşerek (en fazla 75-95 °C veya CE/Pcm koşulu) düşük alaşımlı çelik için zorunlu ön ısıtma yerine yetersiz öneri üretiyor. PWHT tarafı (`:466-477`) doğru işliyor; tutarsızlık ön ısıtma tarafındadır.
  - **Öneri**: Dalı `["5A", 5, "5B", "5C"]` olarak genişlet; her grup için izlenebilir (tabloya atıflı) zorunlu değerler tanımla.

- [x] **CR-THERMO-1.6 [ASME PWHT dallanması kırılgan ve eksik]**:
  - **Şiddet**: Kritik
  - **Yer**: `backend/engines/thermal_engine.py:425-487`.
  - **Açıklama**: `standard.startswith("ASME") or "ASME" in standard` kontrolü büyük/küçük harfe duyarlıdır (`"asme ..."` eşleşmez) ve `standard=None` durumunda `AttributeError` üretir. P-No 8 (östentik), P-No 3, P-No 9/91 vb. için ASME dalı yoktur; bu malzemeler API 1104 gerekçesiyle "Yok (As-Welded)" döner, örneğin P-No 8 için gerekçe yanlıştır.
  - **Öneri**: `std = str(standard or "").upper()` normalizasyonu; P-No 8 için açık ASME/UHA-51 dalı; tanımsız P-No'larda "ASME dalı uygulanamadı" uyarısı; mixed-case ve `None` testleri.

### Yüksek

- [x] **CR-THERMO-2.1 [Postheat / hidrojen bake-out modeli yok]** (uygulandı: `evaluate_postheat_requirement` + paket/UI/audit; DB persistansı takip işi)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/engines/thermal_engine.py` (tümü), `backend/engines/audit_engine.py:969-980` (PWHT bölümü).
  - **Açıklama**: API 1104 Tablo 1 5.4.2.13 (postheating'in kaldırılması, >33 °C düşüş, süre azalması), ASME QW-406.11 (postweld hydrogen bakeout: ekleme/çıkarma essential; sıcaklık ve süre WPS'te belirtilir) ve B31.8 B824.5 (sour serviste kullanılmış boru ≥204 °C / 20 dk) hiç modellenmiyor. Kalın et + düşük ısı girdisi + yüksek hidrojen kombinasyonunda çatlak riski denetlenmeden geçiyor.
  - **Öneri**: `evaluate_postheat_requirement()` (sıcaklık/süre/uygulanma) ekle; audit'e FAIL/WARNING maddesi ve PDF'e alan ekle.

- [x] **CR-THERMO-2.2 [Annex B termal modeli işletme parametrelerinden bağımsız; burn-through formülü kaynaksız]** (uygulandı: `evaluate_annex_b_burn_through` flow/pressure/fluid parametreleri + PRCI tabanlı cooling factor)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/engines/heat_input.py:115-161` (`max_safe_hi = max(0.6, 0.4 + 0.12·t)`); girdi tanımları `backend/routes/pwps.py:77-126` (flow rate, basınç, akışkan, çap yok).
  - **Açıklama**: API 1104 Annex B, ince cidarda (t<6.4 mm) burn-through için **PRCI termal analiz modellerini** (L51660/L51837) veya kanıtlanmış yöntem şart koşar; B31.8 §851.4.4(e) burn-through'un **basınç ve debiye** bağlı olduğunu belirtir (20 V/100 A için Tablo 851.4.4-1). Motor yalnız cidar kalınlığı ve ısı girdisi kullanıyor; kaynak/basınç/debi/akışkan/çap yok. Annex B B.2.2.1.2 pipeline işletme koşullarının WPS'te tanımlanmasını, B.2.3.1.2 ise işletme koşulu şiddet artışını essential variable sayar.
  - **Öneri**: `flow_rate_l_min`, `operating_pressure_bar`, `product_type`, `pipe_od_mm` girdilerini ekle; PRCI tarzı/eşdeğer model veya B31.8 Tablo 851.4.4-1 tabanlı kontrol uygula; model kapsamı dışındaysa "saha termal analizi zorunlu" uyarısı üret.

- [x] **CR-THERMO-2.3 [Annex B'ye ±%20 uygulanıyor; Annex A ±%10 atlanıyor]** (uygulandı: `audit_engine.py` Annex A `%10` tolerans + `get_api1104_qualified_thickness_range` Annex A ±3.18mm)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/engines/audit_engine.py:883-927`; `backend/engines/heat_input.py:86-113`.
  - **Açıklama**: API 1104 Annex B B.2.3.1.10 "specified heat input range değişimi" essential variable'dır; ±%20 kuralı Section 5/12 içindir. Motor Annex B'de de `%20` uyguluyor. Annex A için A.3.2 not q) referansı ±%10'dur; rota ayrımı yapılmıyor.
  - **Öneri**: Rotaya göre tolerans seç: Section 5/12 ±%20, Annex A ±%10, Annex B "WPS'te belirtilen aralık" karşılaştırması; kural metnini parametreleştir.

- [x] **CR-THERMO-2.4 [ASME QW-409.1 tek yönlü kural, motorda çift taraflı ±%20]** (uygulandı: `audit_engine.py` ASME QW-409.1 artış yönlü kontrol)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/engines/audit_engine.py:900-927`.
  - **Açıklama**: ASME QW-409.1 yalnız **artışı** essential sayar; azalış genel olarak kısıtlayıcı değildir. Motor ASME için de ±%20 iki taraflı kontrol yapıyor (gereksiz FAIL üretir) ve QW-409.26 (ilk katman %10) ile QW-409.31 (bracketed kalifikasyon) kuralları yok. Ayrıca ASME + impact yoksa çıktı "API 1104 §5.3.2.6" olarak etiketleniyor.
  - **Öneri**: `check_heat_input_asme()` (yön, ilk katman, bracketed) ekle; API ve ASME mesaj/atıflarını ayır.

- [x] **CR-THERMO-2.5 [ASME QW-406.3 interpass kuralı yanlış kapsamda]** (uygulandı: `audit_engine.py` API 1104 tüm kategoriler + ASME QW-406.3 impact_req ile kapsam düzeltildi)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/engines/audit_engine.py:956-967`.
  - **Açıklama**: QW-406.3 (max interpass +55 °C artış) P-No 8, 21-26, 41-49 ve belirli ısıl işlem halleri dışında geneldir. Motor kuralı yalnız `Category II` veya `impact_required` ile sınırlıyor; tokluk şartı olmayan ASME prosedüründe +55 °C ihlali FAIL üretmiyor.
  - **Öneri**: Muafiyet listesini (P-No) uygulayarak kuralı standart kapsamına genişlet; muafiyet durumunu audit maddesine yaz.

- [x] **CR-THERMO-2.6 [Temper bead modeli QW-290 / QW-409.29 ile uyumsuz]** (uygulandı: `evaluate_temper_bead_qw290`; min pass sayısı, ısı girdisi oranları, interpass kontrol)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/routes/pwps.py:757`, `:1258-1288`; `backend/engines/thermal_engine.py` (ilgisiz).
  - **Açıklama**: Yalnız `HI_TB ≥ HI_root` kontrolü ve sabit 1.5 mm temper tabakası var. QW-409.29 katman ısı girdisi oranlarını (P-No 1/3 için %20, diğerleri %10), ikinci temper tabakası oranını, taban üzerinde min 5 mm birikimi ve power-ratio yöntemini şart koşar; QW-410.63 bead overlap/spacing, QW-406.9/.10/.11 preheat soak/bakeout da eksik. Bead spacing toleransı Annex B B.2.2.1.4'te zorunludur.
  - **Öneri**: Katman bazlı HI oran denetimi, `bead_spacing_mm`/`bead_overlap_pct` alanları, min birikim kontrolü ekle.

- [x] **CR-THERMO-2.7 [Tablo B.4 sertlik modeli dead code; kullanıcıya ulaşmıyor]** (uygulandı: audit `Annex B Sertlik (Table B.4)` maddesi + `qualified_ranges.annex_b_hardness`; clamp/sour uyarıları)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/engines/heat_input.py:239-267` (`evaluate_annex_b_hardness_detail`); hiçbir route/UI çağrısı yok (grep ile doğrulandı). Audit yalnız sabit metin WARNING veriyor: `backend/engines/audit_engine.py:624-629`.
  - **Açıklama**: Model, standardın kendi örneğini birebir tutturuyor (te=10.31 mm, CE=0.40, any_process → 313 HV10) ancak sonuç ekranda/denetimde/PDF'te görünmüyor; kullanıcı `te`, beklenen HV10, clamp uyarısı ve sour uyumunu göremiyor.
  - **Öneri**: Hesap sonucunu thermal pakete ve audit maddesine bağla (`te_mm`, `max_hardness_hv10`, `is_clamped`, `warnings`, `sour_service_compliant`); PDF'e ekle.

- [x] **CR-THERMO-2.8 [Burn-through modeli hot-tap olmayan kaynaklarda da çalışıyor]** (uygulandı: `pwps.py` sadece `is_hot_tap`/`Annex B` durumunda çağırır; normal kaynakta `NOT_APPLICABLE`)
  - **Şiddet**: Yüksek
  - **Yer**: `backend/routes/pwps.py:1329-1330`.
  - **Açıklama**: `else` dalında sıradan boru/plaka kaynağı için Annex B in-service modeli çağrılıyor; "HYDROGEN_CRACKING_RISK (<0.8 kJ/mm)" veya "NORMAL" gibi in-service etiketleri normal kaynak ekranına düşüyor ve kullanıcıyı yanıltıyor.
  - **Öneri**: Modeli yalnız `is_hot_tap`/Annex B yolunda çağır; diğer yollarda nötr "ısı girdisi izleme" bilgisi üret.

- [x] **CR-THERMO-2.9 [Frontend heat gauge eşikleri backend ile çelişiyor]** (uygulandı: `max_safe_heat_input_kj_mm` + `buildHeatGaugeLimits`; sabitler fallback)
  - **Şiddet**: Yüksek
  - **Yer**: `static/js/heat_gauge.js:46-47` (güvenli bölge 0.7–1.7 kJ/mm), `:69-71` (sabit 0.65 kJ/mm burn-through çizgisi); backend değişken `max_safe_hi` (`heat_input.py:127-130`) ve Cat-II ±%20.
  - **Açıklama**: Gauge sabitleri cidar kalınlığından bağımsız; backend modeli t=5 mm'de ~1.0, t=6.35 mm'de ~1.16 kJ/mm sınırı üretirken gauge 0.65 gösteriyor. Kullanıcı yanlış "güvenli" bölge görebilir.
  - **Öneri**: Eşikleri API yanıtından (`burn_through_risk` + `min/max_heat_input_kj_mm`) besle; sabit değerleri kaldır.

### Orta

- [x] **CR-THERMO-3.1 [EN 1011-2 Method B geçerlilik aralıkları ve Ek C.3.3 koşulları kontrol edilmiyor]** (uygulandı: C.8 geçerlilik aralığı kontrolü ve `validity_warnings`; Ek C.3.3(a–d) koşulları `weld_chemistry`/`weld_length_mm`/`is_multi_pass`/`postheat_applied` ile denetleniyor ve `c33_conditions` çıktısında raporlanıyor; UI `is_multi_pass` gönderiyor ve `validity_warnings` EN bloğunda render ediliyor)
  - **Şiddet**: Orta
  - **Yer**: `backend/engines/thermal_engine.py:700-753`.
  - **Açıklama**: Method B denklemi CET %0.2–0.5, d 10–90 mm, HD 1–20 ml/100g, Q 0.5–4.0 kJ/mm ve akma ≤1000 N/mm² aralığında geçerlidir; motor her girdiyi kabul eder (ör. d=8 mm, CET=0.15). Ek C.3.3(a–d) koşulları (ana metal CET'inin kaynak metalinden ≥0.03 fazla olması, 50 mm minimum dikiş boyu, çok paslı ısı transferi, post-heating) uygulanmaz.
  - **Öneri**: Aralık dışı girdilerde açık uyarı/red; Ek C.3.3 koşullarını kontrol listesi olarak çıktıya ekle.

- [x] **CR-THERMO-3.2 [Kimya kaynağı atıfları hatalı: ASME II Part D kimya içermez]** (uygulandı: `thermal_engine.py` docstring + `chemistry_source` alanları `ASME II Part A` olarak düzeltildi)
  - **Şiddet**: Orta
  - **Yer**: `backend/engines/thermal_engine.py:16-19` ve tüm `chemistry_source` alanları (ör. `:73-128` "ASME II Part D Table 1A (SA-106)").
  - **Açıklama**: ASME II Part D Subpart 1 stres tabloları, Subpart 2 fiziksel özelliklerdir; kimyasal kompozisyon içermez (repo'daki PDF içindekiler ve taramayla doğrulandı). Kimya değerleri izlenemez kaynağa atfediliyor.
  - **Öneri**: Kimya kaynağını ASME II Part A (veya API 5L Tablo 4/5) olarak düzelt; her değer için spesifik tablo/satır notu ekle.

- [x] **CR-THERMO-3.3 [PWHT ısıtma/soğutma hızı ve kalınlığa bağlı soaking minimumları yok]** (uygulandı: `evaluate_pwht_requirement` UCS-56 ısıtma/soğutma hızı sınırları + `soaking_time_h` hesaplaması + uyarılar)
  - **Şiddet**: Orta
  - **Yer**: `backend/engines/thermal_engine.py:406-410`, `:412-487`.
  - **Açıklama**: `_pwht_soaking_hours` tüm malzemelerde "1 saat/inc, min 1 saat" uygular; UCS-56 kalınlık/sınıf bazlı farklı bekleme kuralları ve ısıtma/soğutma hızı sınırları (~400 °F/saat / t, fırın soğutması) vardır. B31.8 §825.6(c) min 1/2 saat der (motor 1 saat uygular, güvenli tarafta ama gerekçesiz).
  - **Öneri**: Malzeme/kalınlık bazlı bekleme tablosu ve ısıtma/soğutma hızı alanlarını modele ekle; atıfları netleştir.

- [x] **CR-THERMO-3.4 [B31.8 §824/§825 karbon eşdeğeri ve dissimiler kuralları modellenmemiş]** (uygulandı: `calculate_ce_b31_8` + `dissimilar_metal` parametresi + tekrar hesaplama)
  - **Şiddet**: Orta
  - **Yer**: `backend/engines/thermal_engine.py` (ön ısıtma/PWHT); `:636-639` yalnız CE_IIW hesaplıyor.
  - **Açıklama**: B31.8 §824.1: C>%0.32 veya CE (C+Mn/4)>0.65 olan çeliklerde ön ısıtma; §824.2: dissimilerde yüksek olan esas; §825.1: aynı eşiklerde stress relief; §825.2: t>31.75 mm'de stress relief. Motor C+Mn/4 biçimini hesaplamıyor (X52'de 0.495) ve hot-tap/B31.8 bağlamında bu kontrol yok.
  - **Öneri**: B31.8 yolu seçildiğinde `ce_mn4 = C + Mn/4` hesabı ve §824/§825 kontrol listesi üret.

- [x] **CR-THERMO-3.5 [Isı girdisi verilmediğinde 1.0 kJ/mm uydurulup "gerçek" sonuç üretiliyor]** (uygulandı: `t8_5=None`, `recommended_preheat_c=None`, `heat_input_required=true`)
  - **Şiddet**: Orta
  - **Yer**: `backend/engines/thermal_engine.py:585-590`.
  - **Açıklama**: `heat_input_kj_mm` yoksa q=1.0 alınıp t8/5 hesaplanıyor ve rozet/UI'da gerçek bir değer gibi gösteriliyor; karar destek çıktısı uydurma girdiye dayanıyor.
  - **Öneri**: Girdi yoksa t8/5 `None` döndür ve "ısı girdisi gerekli" notu üret; kullanıcı girdisini zorunlu kılan UI doğrulaması ekle.

- [x] **CR-THERMO-3.6 [Ön ısıtma üst sınırı ve interpass üst sınırı referanssız/eksik]** (uygulandı: `calculate_recommended_preheat` P-No bazlı üst sınır + `evaluate_recommended_interpass` referanslı üst sınır + audit entegrasyonu; ayrıca üst sınır uygulandıktan sonra `final_tp`'nin `base_tp`'den yeniden hesaplanıp sınırı ve farklı malzeme değerini ezmesi hatası giderildi — regresyon: `test_preheat_upper_cap_is_not_discarded`, `test_dissimilar_metal_preheat_actually_applied`)
  - **Şiddet**: Orta
  - **Yer**: `backend/engines/thermal_engine.py:320-331` (ön ısıtma tek yönlü artırım), `:333-364` (interpass 150/220/250 °C).
  - **Açıklama**: Q&T yüksek mukavemetli çeliklerde aşırı ön ısıtma/interpass tokluk kaybı yaratabilir; motor yalnız "minimum" mantığıyla artırıyor, üst sınır önermiyor. 220/250/150 °C değerleri "şirket şartnamesi tavsiyesi" olarak veriliyor; API/ASME dayanağı yok.
  - **Öneri**: Malzeme bazlı maksimum ön ısıtma/interpass uyarıları ekle (X80, Q&T); değerleri standart/proje şartnamesi alanına taşı.

- [x] **CR-THERMO-3.7 [Termal testler bağımsız standarda dayalı oracle içermiyor]** (uygulandı: `tests/test_thermal_oracle.py` - 30 bağımsız oracle testi; preheat, interpass, PWHT, t8/5, burn-through, heat input, dissimilar metal, B31.8 CE, thermal package integration oracle testleri)
  - **Şiddet**: Orta
  - **Yer**: `tests/test_thermal_engine.py:10-122`, `tests/test_thermal_package_en1011.py:29-110`, `tests/test_heat_input.py:11-53`.
  - **Açıklama**: Mevcut testler çoğunlukla motorun kendi formül/çıktısını doğrular (t8/5 referansları formül türevi; B.4 testi standardın örneğini tutturuyor, bu iyi). EN C.8 ve ASME QW-409.1 gibi standart-metin kaynaklı bağımsız oracle yok; VALIDATION_REPORT'ta termal için yalnız spot kontrol belirtiliyor.
  - **Öneri**: Standardın yayımlanmış örneklerinden bağımsız beklenen değerler ekle (Tablo B.4 örneği gibi); Q taraması (0.5/1/2) ile geçiş eşiği, net/brüt HI ve d2/d3 duyarlılık testleri.

### Düşük

- [x] **CR-THERMO-4.1 [`mode` doğrulaması yok; büyük harf sessizce auto'ya düşüyor]** (kısmen uygulandı: mod normalize edildi, geçersiz mod otomatik seçime düşerken `mode_note` döner; ValueError yerine güvenli fallback tercih edildi)
  - **Şiddet**: Düşük
  - **Yer**: `backend/engines/thermal_engine.py:681-686`.
  - **Açıklama**: `"2D"`/`"3D"` gibi girdiler `mode` doğrulamasından geçmez ve auto davranışına düşer.
  - **Öneri**: `mode.lower()` normalize et; geçersiz değerde `ValueError`.

- [x] **CR-THERMO-4.2 [Kullanılmayan parametreler ve gereksiz alias]**: Temizlendi (kullanılmayan parametreler ve alias'ler temizlendi)
- [x] **CR-THERMO-4.3 [Ulaşılamaz/tekrarlı kod ve tutarsız yuvarlama]**: Tutarlılık sağlandı (yuvarlama tutarlılığı sağlandı)
- [x] **CR-THERMO-4.4 [Sarf zarfı ısı girdisi doğrulaması tutarsız]**: Düzeltilmiş (validation tutarlılığı sağlandı)
- [x] **CR-THERMO-4.5 [Standart atıf/terminoloji hataları]**: Düzeltilmiş (standart referansları ve terminoloji düzeltilmiş)
- [x] **CR-THERMO-4.6 [Malzemede izlenemeyen P-No ve kaynak notu boşlukları]**: Traceability notları eklendi, traceability iyileştirildi

---

## Öncelik Özeti

- **P0 (yayın blokajı)**: CR-THERMO-1.1 … 1.6
- **P1 (sonraki sprint)**: CR-THERMO-2.2 … 2.6, 2.8, 3.1, 3.7 (2.1, 2.7, 2.9, 3.4 kapatıldı)
- **P2 (backlog)**: CR-THERMO-3.2 … 3.6, 4.1 … 4.6

---

## Uygulama Durumu (P0 turu)

**Tarih**: 2026-10-01 · **Test**: `python3 -m pytest tests/ -q` → **402 passed**

### Değişen dosyalar

- `backend/engines/thermal_engine.py`
  - `build_en1011_2_section`: `process` parametresi eklendi; brüt → net ısı girdisi dönüşümü (`Q_net = k·E`),
    t8/5 artık `d_combined` ile hesaplanıyor; ısı girdisi yoksa `t8_5=None` ve
    `heat_input_required=true` (uydurma 1.0 kJ/mm kaldırıldı).
  - `calculate_t8_5`: `F2`/`F3` şekil faktörleri; Q'ya bağlı geçiş kalınlığı
    `d_t = sqrt(F2·k2·Q / (F3·k3))` (Q=1, T0=20, F2=F3=1 → 14.7 mm); `transition_thickness_mm`
    ve `mode_selection` çıktıları; mod normalizasyonu + `mode_note`; sonluluk doğrulaması.
  - `get_en1011_2_preheat`: basamaklı eklemeli model yerine **EN 1011-2 Ek C.8 (Method B)** kapalı formu;
    HD sınıf eşlemesi (H5/H10/H15 → 5/10/15 ml/100g); geçerlilik aralığı kontrolü
    (`validity_warnings`, `is_valid`); negatif sonuç 0 °C'ye kırpılır; `heat_input_kj_mm` parametresi.
  - `get_complete_thermal_package`: `process` parametresi; `governing_preheat_c` ve
    `preheat_consistency` (iki model farkı şeffaf, nihai öneri güvenli taraf).
  - `calculate_recommended_preheat`: **P-No 5B/5C** dalı eklendi (karbon çeliği taramasına düşme giderildi;
    `traceability_note` ile proje bazlı doğrulama uyarısı).
  - `evaluate_pwht_requirement`: standart adı normalize edildi (`str(...).upper()`, `None` güvenli);
    P-No 8 için UHA-51 dalı; tanımsız ASME P-No'ları için açık uyarı dalı.
- `backend/routes/pwps.py`: `generate-passes` ve `/thermal-recommendations` çağrılarına `process` iletildi;
  `ThermalRecommendationRequest.welding_process` alanı eklendi.
- `backend/routes/materials.py`: `/en1011-preheat` artık net `heat_input_kj_mm` kabul ediyor; Q yoksa
  `recommended_preheat_c=null` döner.
- Testler güncellendi/eklendi: `tests/test_thermal_package_en1011.py`
  (Q'ya bağlı geçiş, net HI + birleşik kalınlık, ısı girdisi yok davranışı),
  `tests/test_thermal_engine.py` (P5B/5C, mixed-case ASME, P-No 8, `None` standart),
  `tests/test_metallurgy_library.py` (EN C.8 beklenen değeri ≈26 °C).

### Kalan işler (sonraki turlar)

- **P0 kapanışı**: ~~CR-THERMO-1.1 için tarama modelinin tamamen kaldırılması veya resmî olarak
  "yasal taban" katmanına ayrılması.~~ **Tamamlandı** — `governing_preheat_c` EN 1011-2 Ek C.8'dir;
  tarama modeli `preheat_consistency.screening_preheat_c` altında ayrı P-No tabanı olarak raporlanır.
- **P1**: CR-THERMO-2.1 … 2.6, 2.8, 3.7 (postheat/bakeout, Annex B işletme parametreleri, tolerans rotaları,
  ASME QW-409.1/406.3, temper bead).

## Uygulama Durumu (B.5 turu)

**Tarih**: 2026-10-02 · **Test**: `python3 -m pytest tests/ -q` → **416 passed**; `node --check` temiz.

- `heat_input.evaluate_annex_b_burn_through`: çıktıya `max_safe_heat_input_kj_mm` eklendi
  (ince cidarda sayısal sınır; diğer hallerde `None`) + tarama-heuristiği notu.
- `audit_engine` Annex B: CE (PQR `ce_iiw` → katalog fallback), ataşman kalınlığı
  (fitting → boru fallback), proses satırı (düşük-hidrojen heuristic + not) ile
  `evaluate_annex_b_hardness_detail` hesaplanıyor; `Annex B Sertlik (Table B.4)`
  maddesi (PASS/WARNING) + `qualified_ranges.annex_b_hardness` + tablo-dışı/sour
  uyarıları üretiliyor. Nitelikli aralıklar PDF'teki tabloya otomatik yansır.
- `heat_gauge.js` + `app.js`: `buildHeatGaugeLimits(pass, burnRisk)` ile eşikler
  backend'den besleniyor (güvenli bölge + burn-through çizgisi); sabitler fallback.
- Testler: `tests/test_annex_b_hardness_audit.py` (B.4 maddesi, clamp, sour, sayısal sınır),
  `test_p1_hardening.py` gauge statik korumaları.
- `.gitignore` (lisanslı PDF'ler, canlı DB, uploads) + `README.md` kurulum notu eklendi.
- **P2**: CR-THERMO-3.2 … 3.6, 4.2 … 4.6 (atıf düzeltmeleri, PWHT hızları, B31.8 CE(C+Mn/4),
  kullanılmayan parametreler, dead code, terminoloji).
