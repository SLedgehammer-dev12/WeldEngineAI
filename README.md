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

## Git notları

Lisanslı standart PDF'leri (~40 MB), canlı SQLite DB ve `uploads/` içeriği
`.gitignore` ile repo dışında tutulur; GitHub'a yüklenmez. Yeni klonlanan
ortam boş DB ile başlar ve ilk çalıştırmada şemayı kendisi oluşturur.
Standart metinleri lisans sahibinden temin edip proje köküne koyun
(`API_1104_22nd-2021.pdf`, `ASME BPVC 2023 Section IX .pdf`, vb.).
