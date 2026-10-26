# WeldEngineAI — pWPS / PQR / WPS Denetim Platformu

API 1104 (22. Baskı) ve ASME Section IX (2023) kapsamında akıllı pWPS üretimi,
PQR tescili ve bağımsız WPS denetimi.

## Kurulum

```bash
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## Çalıştırma

```bash
python3 run.py
# http://127.0.0.1:8055
```

İlk açılışta veritabanı ve örnek kayıtlar otomatik oluşur
(`backend/main.py` → `run_migrations()` + `init_db()`).

## Testler

```bash
python3 -m pytest tests/ -q
```

## Kaynak Katmanı / Çoklu Paso (Split-Pass)

pWPS paso tablosu katman/çoklu-paso (split-pass) modeliyle üretilir:

- **Tek paso genişliği sınırı:** `w_max = clamp(taban, faktör × elektrot_çapı, üst_sınır)`.
  Varsayılanlar: faktör **3.0**, taban **6 mm**, üst sınır **16 mm** ("Katman / Çoklu Paso
  Kuralları" grubundan değiştirilebilir).
- **Bölme:** İlgili "kapsama genişliği" `w_max`'ı aşarsa katman
  `N = clamp(1..4, ceil(w / w_max))` yan yana bead'e bölünür. Kapsama genişliği görünüme
  göre: fillet→bacak, sb_fillet→t_groove, branch→oluk açıklığı W1=max(3B/8, 6.35),
  longitudinal→altlık lamalı V-alın (yüksekliğe bağlı). Kök paso her zaman tek.
- **Katman kalınlığı:** süreç bazlı hedef/maks (örn. SMAW 2.2/3.5 mm), dikey/tepe (3G–6GR)
  pozisyonlarda ×0.9 ile sınırlanır.
- **Veri modeli:** her paso `layer_index`, `bead_count`, `bead_positions_mm`,
  `bead_span_mm` taşır; `expand_beads` ile her bead ayrı düzenlenebilir satır olur.

**Kalıcılık ve tümleşme:** Katman eşikleri pWPS kaydına (`pwps_records.layer_settings`),
tescile ve **proje varsayılanına** (`projects.layer_settings`, `PUT
/api/projects/{id}/layer-settings`) yazılır; proje seçilince otomatik uygulanır.
pWPS kaydı "Forma Yükle" ile geri yüklenir. Katman/bead yapısı pWPS PDF'lerinde, denetim
PDF'inde ve denetimde (ASME **QW-410.9** / API 1104 Sec. 5.2.15; hot-tap Fig B.8)
raporlanır. 3D kuponda her bead bir renkli halka; **Kesit (Yarım)** modu iç yapıyı açar.

> Not: ASME IX ve API 1104 sayısal weave/bead genişliği veya katman kalınlığı sınırı
> vermez. Bu değerler **tarama varsayımıdır**; proje WPS/şartnamesine göre teyit edilmelidir.

## Geliştirme araçları (opencode)

Proje-yerel ajanlar `.opencode/agents/`, beceriler `.opencode/skills/<ad>/SKILL.md`,
yardımcı script'ler `.opencode/hooks/` altındadır. Git hook'ları `.githooks/`
içindedir; klonladıktan sonra bir kez etkinleştirin:

```bash
git config core.hooksPath .githooks
```

- `.githooks/pre-commit` → güvenlik taraması + kod kalitesi (+ değiştiyse termal/API)
- `.githooks/pre-push` → tüm test paketi

Script'leri elle de çalıştırabilirsiniz, örn. `bash .opencode/hooks/security-scan.sh`.

## Arayüz varlıkları (self-host)

Tüm frontend varlıkları **self-host** edilir; harici CDN yoktur ve CSP
`script-src`/`style-src` yalnızca `'self' 'unsafe-inline'` içerir
(`'unsafe-eval'` ve harici origin yok):

| Varlık | Yol | Kaynak |
|---|---|---|
| Tailwind CSS | `static/css/tailwind.css` | derlenmiş (Tailwind CLI) |
| Fontlar | `static/css/fonts.css` + `static/fonts/*.woff2` | Google Fonts (yerelleştirildi) |
| Lucide | `static/vendor/lucide.min.js` | lucide 0.462.0 |
| Three.js | `static/vendor/three.min.js` | three.js r128 |

Tailwind çıktısı repoda commit'lidir; `python3 run.py` Node olmadan çalışır.
Tailwind sınıflarını (`static/index.html` / `static/js`) değiştirdikten sonra CSS'i
**yeniden derleyin**:

```bash
npm install          # yalnızca ilk seferde
npm run build:css    # static/css/tailwind.css üretir
```

Dinamik üretilen sınıflar (ör. `text-${color}-300`) `tailwind.config.js`
`safelist` bölümüne eklenmelidir.

## Ortam değişkenleri

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `WPS_ENV` | `development` | `prod*` ise CORS origin listesi boşalır |
| `CORS_ALLOWED_ORIGINS` | (yerel origin'ler) | Üretimde izinli origin'ler (virgüllü) |
| `WPS_API_KEY` | (kapalı) | Set edilirse `/api/*` için `X-API-Key` zorunlu |
| `WPS_SEED_DEMO` | `1` | `0` ise demo kayıtlar eklenmez |
| `WPS_UPLOAD_DIR` | `<repo>/uploads` | Belge depolama dizini |
| `WPS_RATE_LIMIT_PER_MIN` | `0` (kapalı) | `/api/*` için istemci başına dakikalık istek kotası; üretimde açılmalıdır |
| `WPS_ALLOWED_HOSTS` | `127.0.0.1,localhost,testserver` | TrustedHost allowlist (DNS rebinding koruması); üretimde public host adlarını yazın |

> `WPS_ENV=prod*` veya `WPS_API_KEY` set edildiğinde `/docs`, `/redoc` ve
> `/openapi.json` otomatik kapatılır.

## Git notları

Lisanslı standart PDF'leri (~40 MB), canlı SQLite DB ve `uploads/` içeriği
`.gitignore` ile repo dışında tutulur; GitHub'a yüklenmez. Yeni klonlanan
ortam boş DB ile başlar ve ilk çalıştırmada şemayı kendisi oluşturur.
Standart metinleri lisans sahibinden temin edip proje köküne koyun
(`API_1104_22nd-2021.pdf`, `ASME BPVC 2023 Section IX .pdf`, vb.).
