# Değişiklik Günlüğü (Changelog)

Bu projedeki önemli değişiklikler [Semantic Versioning](https://semver.org/lang/tr/) kurallarına göre belgelenir.

## [1.0.0] - 2026-12-02

### Eklendi
- **Çekirdek Kaynak Mühendisliği Motorları:** API 1104 (22nd Ed. + Addendum 1 / 2026), ASME BPVC Section IX (2023), ASME Section VIII Div. 1 (UCS-66 / App. 12), EN ISO 15614-1:2017+A1:2019 ve EN 1011-2 motorları.
- **API 1104 Addendum 1 (2026) Desteği:** Tablo 21 Grup 5 metal-özlü teller (`E70C-3M`, `E70C-6M`, `E80C-Ni1`, `E80C-Ni2`), §9.7 / Tablo 8 kademeli yanma oluğu (undercut) derinlik ve sürekli boy kuralı, §10.3.6.4.3 makrokesit → §9.6.2.1 bağlantısı ve §10.6 tamir NDT minimum boy hesabı.
- **Akıllı pWPS, PQR, WPQ, NDT ve Bağımsız WPS Denetimi:** Çok pasolu split-pass üretimi, 6 üretici sarf malzeme kataloğu, PQR tahribatlı numune planlayıcı/arşiv/belge bütünlüğü, tek tık Auto-Fix denetimi, ReportLab resmi PDF formları ve XLSX/CSV dışa aktarma.
- **3D & 2D Görselleştirme + Teardown Simülatörleri:** Three.js boru pozisyon/kupon/tahribatlı numune görünümleri, 2D kaynak kesit simülatörü ve `static/sims/` altında 3 bağımsız 3D Teardown simülatörü.
- **Çapraz Platform Masaüstü Dağıtımı:** `run_app.py` yerel tarayıcı başlatıcısı, `backend/version.py` paketli veri/kaynak çözücüsü, `WeldEngineAI.spec`, Windows Inno Setup (`installer/weldengineai.iss`), macOS Apple Silicon `arm64` `.dmg` ve GitHub Actions CI/Release iş akışları (`.github/workflows/ci.yml`, `.github/workflows/release.yml`).

### Güvenlik ve Kalite
- **Sertleştirme:** `WPS_TRUST_PROXY` korumalı CSRF Origin doğrulaması, `TrustedHostMiddleware`, isteğe bağlı `WPS_API_KEY` ve hız sınırlama, ReportLab XML kaçışlama (`_sanitize_tree`), DOM XSS `SecurityUtils.escapeHtml`, `db_connection()` context manager ve Alembic `0001`–`0004` migrasyon zinciri.
- **Doğrulama:** 645 pytest testi (`0` hata), `ruff` ve `mypy` temiz.
