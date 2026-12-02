# WeldEngineAI — Akıllı pWPS / PQR / WPS Denetim Platformu

**API 1104 (22. Baskı + Addendum 1 / 2026)**, **ASME BPVC Section IX (2023) & Section VIII Div. 1**, **EN ISO 15614-1:2017** ve **EN 1011-2** standartlarına tam uyumlu, çevrimdışı (offline) çalışan kaynak mühendisliği ve kalite koordinasyon platformu.

> Yeniliklerin tam listesi için [WHATS_NEW.md](WHATS_NEW.md) ve sürüm geçmişi için [CHANGELOG.md](CHANGELOG.md) dosyalarına bakın.

---

## İndirme ve Kurulum (Son Kullanıcılar)

[GitHub Releases](../../releases) sayfasından işletim sisteminize uygun paketi indirin. Uygulama yerel `127.0.0.1:8055` üzerinde çalışır ve varsayılan web tarayıcınızı otomatik açar; hiçbir veri dışarı gönderilmez.

### Windows (64-bit)
- **Kurulum Sihirbazı (Önerilen):** `WeldEngineAI-v1.0.0-Windows-x64-Setup.exe` — Yönetici izni gerektirmez; Başlat Menüsü ve Masaüstü kısayolu oluşturur.
- **Taşınabilir Sürüm:** `WeldEngineAI-v1.0.0-Windows-x64-Portable.zip` — Arşivi çıkarıp `WeldEngineAI.exe` dosyasını doğrudan çalıştırın.

### macOS (Apple Silicon M1 / M1 Pro / M2 / M3 / M4+)
- `WeldEngineAI-v1.0.0-macOS-arm64.dmg` dosyasını açın ve **WeldEngineAI v1.0.0.app** uygulamasını **Applications** klasörüne sürükleyin.
- **İlk Açılış Notu:** Paket ad-hoc imzalıdır. İlk çalıştırmada macOS Gatekeeper uyarısı çıkarsa uygulama simgesine **Sağ Tık → Aç** deyin veya Terminal'de şu komutu çalıştırın:
  ```bash
  xattr -cr "/Applications/WeldEngineAI v1.0.0.app"
  ```

> **Kalıcı Veri Konumu (Paketli Sürüm):** SQLite veritabanı ve yüklenen PQR/Proje belgeleri Windows'ta `%LOCALAPPDATA%\WeldEngineAI\`, macOS'ta `~/Library/Application Support/WeldEngineAI/` altında saklanır.

---

## Geliştirici Kurulumu

```bash
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 run.py
# veya masaüstü başlatıcısı ile:
python3 run_app.py
# Tarayıcı: http://127.0.0.1:8055
```

İlk açılışta veritabanı şeması (`backend/main.py` → `run_migrations()` + `init_db()`) ve örnek PQR kayıtları otomatik oluşturulur.

## Testler ve Kalite Kontrolleri

```bash
python3 -m pytest tests/ -q
ruff check backend/
mypy backend/
bash .opencode/hooks/security-scan.sh
```

## Kaynak Katmanı / Çoklu Paso (Split-Pass)

pWPS paso tablosu katman/çoklu-paso (split-pass) modeliyle üretilir:

- **Tek paso genişliği sınırı:** `w_max = clamp(taban, faktör × elektrot_çapı, üst_sınır)` (varsayılanlar: faktör **3.0**, taban **6 mm**, üst sınır **16 mm**).
- **Bölme:** İlgili kapsama genişliği `w_max`'ı aşarsa katman `N = clamp(1..4, ceil(w / w_max))` yan yana bead'e bölünür.
- **Kalıcılık:** Katman eşikleri `pwps_records.layer_settings` ve `projects.layer_settings` üzerinden kaydedilir; pWPS ve denetim PDF'lerinde raporlanır.

> Not: ASME IX ve API 1104 sayısal weave/bead genişliği veya katman kalınlığı sınırı vermez; bu değerler tarama varsayımıdır ve proje WPS/şartnamesine göre teyit edilmelidir.

## Arayüz Varlıkları (Self-Host)

Tüm frontend varlıkları self-host edilir; harici CDN yoktur:
- Tailwind CSS: `static/css/tailwind.css` (`npm run build:css` ile yeniden derlenir)
- Fontlar: `static/css/fonts.css` + `static/fonts/*.woff2`
- Lucide (`0.462.0`) & Three.js (`r128`): `static/vendor/`
- 3D Teardown Simülatörleri: `static/sims/`

## Ortam Değişkenleri

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `WPS_ENV` | `development` | `prod*` ise CORS origin listesi boşalır ve `/docs` kapanır |
| `CORS_ALLOWED_ORIGINS` | (yerel origin'ler) | Üretimde izinli origin'ler (virgüllü) |
| `WPS_API_KEY` | (kapalı) | Set edilirse `/api/*` için `X-API-Key` zorunlu |
| `WPS_SEED_DEMO` | `1` | `0` ise demo kayıtlar eklenmez |
| `WPS_UPLOAD_DIR` | (uygulama veri dizini) | Belge depolama dizini |
| `WPS_RATE_LIMIT_PER_MIN` | `0` (kapalı) | `/api/*` için istemci başına dakikalık istek kotası |
| `WPS_ALLOWED_HOSTS` | `127.0.0.1,localhost,testserver` | TrustedHost allowlist |
| `WPS_TRUST_PROXY` | (kapalı) | `1` ise `X-Forwarded-Proto` / `X-Forwarded-Host` başlıklarına güvenir |
