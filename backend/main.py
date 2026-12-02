"""
Main FastAPI Server Application
Welding Engineering Intelligent pWPS, PQR Specimen Guide and Independent WPS Audit Platform
"""

import hmac
import os
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from backend.database.db import init_db, db_connection
from backend.database.migrate import run_migrations
from backend.version import APP_VERSION, get_resource_root
from backend.validation import MAX_BODY_BYTES
from backend.routes.materials import router as materials_router
from backend.routes.pwps import router as pwps_router
from backend.routes.pqr import router as pqr_router
from backend.routes.audit import router as audit_router
from backend.routes.ndt import router as ndt_router
from backend.routes.wpq import router as wpq_router
from backend.routes.projects import router as projects_router
from backend.routes.system import router as system_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()
    init_db()
    seed_demo_records()
    yield

# Prod'da veya API anahtari etkinken dokumantasyon/OpenAPI uclarini kapat (kesif yuzeyini daralt).
_DOCS_DISABLED = (
    os.environ.get("WPS_ENV", "development").lower().startswith("prod")
    or bool(os.environ.get("WPS_API_KEY", "").strip())
)

app = FastAPI(
    title="Kaynak Mühendisliği Akıllı pWPS, PQR ve WPS Denetim Platformu",
    description="API 1104 (22. Baskı + Addendum 1) & ASME Section VIII / IX (2023) & EN ISO 15614-1 Kapsamında Akıllı Kaynak Koordinasyon Platformu",
    version=APP_VERSION,
    lifespan=lifespan,
    docs_url=None if _DOCS_DISABLED else "/docs",
    redoc_url=None if _DOCS_DISABLED else "/redoc",
    openapi_url=None if _DOCS_DISABLED else "/openapi.json",
)

# CORS — uretimde CORS_ALLOWED_ORIGINS env ile kisitlanir (or. "https://wps.sirket.com,https://erp.sirket.com")
def _cors_origins():
    raw = os.environ.get("CORS_ALLOWED_ORIGINS", "").strip()
    if raw:
        return [o.strip() for o in raw.split(",") if o.strip()]
    if os.environ.get("WPS_ENV", "development").lower().startswith("prod"):
        return []  # uretimde explicit origin zorunlu; bos liste = tumu kapali (dokumana bakin)
    # Gelistirmede wildcard yerine yalniz yerel arayuz origin'leri (drive-by riskini azaltir).
    return ["http://127.0.0.1:8055", "http://localhost:8055"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# JSON/HTML/JS yanıtlarını sıkıştır (1 KB üstü); transfer boyutunu belirgin azaltır.
app.add_middleware(GZipMiddleware, minimum_size=1024)

# DNS rebinding koruması: Host başlığı allowlist dışındaysa 400. Üretimde WPS_ALLOWED_HOSTS set edin.
_ALLOWED_HOSTS = [h.strip() for h in os.environ.get(
    "WPS_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver"
).split(",") if h.strip()]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=_ALLOWED_HOSTS)

# Opsiyonel API anahtari: WPS_API_KEY set edilirse tum /api/* istekleri X-API-Key ister.
# Varsayilan olarak kapali (geriye donuk uyumluluk); uretimde mutlaka set edilmelidir.
API_KEY = os.environ.get("WPS_API_KEY", "").strip()

# Opsiyonel rate limit: WPS_RATE_LIMIT_PER_MIN > 0 ise /api/* için istemci başına dakikalık kota.
# Varsayılan 0 (kapalı) — testler ve yerel geliştirme etkilenmez; üretimde açılmalıdır.
_RATE_LIMIT_PER_MIN = int(os.environ.get("WPS_RATE_LIMIT_PER_MIN", "0") or 0)
_rate_buckets: dict[tuple[str, int], int] = {}


def _rate_limited(client_key: str) -> bool:
    if _RATE_LIMIT_PER_MIN <= 0:
        return False
    window = int(time.time() // 60)
    key = (client_key, window)
    if len(_rate_buckets) > 10000:
        # Yalnızca süresi geçmiş pencereleri sil; aktif kotaları sıfırlama.
        for stale in [k for k in _rate_buckets if k[1] < window]:
            _rate_buckets.pop(stale, None)
    count = _rate_buckets.get(key, 0) + 1
    _rate_buckets[key] = count
    return count > _RATE_LIMIT_PER_MIN

def _apply_security_headers(response, path: str, query: str) -> None:
    try:
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        _csp_extra = "frame-ancestors 'none'; form-action 'self'; object-src 'none'; base-uri 'self'"
        _existing_csp = response.headers.get("Content-Security-Policy")
        response.headers["Content-Security-Policy"] = (
            f"{_existing_csp}; {_csp_extra}" if _existing_csp else _csp_extra
        )
        if path.startswith("/static/"):
            # Yalnız sürümlü (?v=) varlıklar immutable; sürümsüzler her zaman doğrulanır.
            response.headers["Cache-Control"] = (
                "public, max-age=31536000, immutable" if "v=" in (query or "") else "no-cache"
            )
        elif path == "/":
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
    except (AttributeError, TypeError):
        pass


def _json_error(status_code: int, detail: str, path: str, query: str = "") -> JSONResponse:
    resp = JSONResponse(status_code=status_code, content={"detail": detail})
    _apply_security_headers(resp, path, query)
    return resp


@app.middleware("http")
async def _api_key_guard(request: Request, call_next):
    path = request.url.path
    query = request.url.query
    # Kota kontrolü auth'tan ÖNCE: 401/403 denemeleri de sayılır.
    if path.startswith("/api/"):
        client_key = request.client.host if request.client else "unknown"
        if _rate_limited(client_key):
            resp = _json_error(429, "İstek kotası aşıldı.", path, query)
            resp.headers["Retry-After"] = "60"
            return resp
    if API_KEY and path.startswith("/api/"):
        provided = request.headers.get("X-API-Key") or ""
        try:
            ok = hmac.compare_digest(
                provided.encode("utf-8", "surrogateescape"),
                API_KEY.encode("utf-8", "surrogateescape"),
            )
        except (UnicodeError, TypeError):
            ok = False
        if not ok:
            return _json_error(401, "Geçersiz veya eksik API anahtarı.", path, query)
    # CSRF/drive-by: mutasyon isteklerinde yabancı Origin'i reddet (tam origin eşleşmesi).
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin")
        if origin:
            if origin == "null":
                return _json_error(403, "Geçersiz istek kaynağı (Origin).", path, query)
            # Yalnızca WPS_TRUST_PROXY etkinse reverse-proxy başlıklarına güven.
            trust_proxy = os.environ.get("WPS_TRUST_PROXY", "").lower() in ("1", "true", "yes")
            scheme = (request.headers.get("x-forwarded-proto") if trust_proxy else None) or request.url.scheme
            host = (request.headers.get("x-forwarded-host") if trust_proxy else None) or request.headers.get("host") or ""
            expected = f"{scheme}://{host}"
            if origin != expected and origin not in _cors_origins():
                return _json_error(403, "Geçersiz istek kaynağı (Origin).", path, query)
    # Global gövde boyutu DoS koruması (Content-Length varsa)
    if request.method in ("POST", "PUT", "PATCH"):
        cl = request.headers.get("content-length")
        if cl:
            try:
                if int(cl) > MAX_BODY_BYTES:
                    return _json_error(413, "İstek gövdesi çok büyük.", path, query)
            except ValueError:
                pass
    response = await call_next(request)
    _apply_security_headers(response, path, query)
    return response

# Include API Routers
app.include_router(materials_router)
app.include_router(pwps_router)
app.include_router(pqr_router)
app.include_router(audit_router)
app.include_router(ndt_router)
app.include_router(wpq_router)
app.include_router(projects_router)
app.include_router(system_router)

# Static files path
BASE_DIR = get_resource_root()
STATIC_DIR = BASE_DIR / "static"

if not STATIC_DIR.exists():
    STATIC_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

def seed_demo_records():
    # Yalnizca bos DB'de calisir; mevcut kayitlar varsa yazma yapilmaz (restart yukunu onler).
    if os.environ.get("WPS_SEED_DEMO", "1") == "0":
        return
    with db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM pqr_records")
        count = cursor.fetchone()[0]
        if count == 0:
            # Create a certified reference PQR for testing & audit demonstrations
            cursor.execute("""
            INSERT INTO pqr_records (
                pqr_number, standard, manufacturing_type, application_method, category,
                pipe_od_mm, wall_thickness_mm, base_metal_1, welding_process, position,
                progression, filler_metal_data, heat_input_min, heat_input_max,
                max_interpass_c, min_preheat_c, pwht_applied, pwht_notes,
                test_results_data, qualified_range_data, certified_by, certified_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "PQR-API-2026-01",
                "API 1104",
                "Girth Weld (Mainline)",
                "manual",
                "Category I",
                219.1,  # 8" pipe
                8.18,   # Sch 40
                "X52",
                "SMAW",
                "5G",
                "vertical_down",
                '{"class": "E6010 / E7010-P1", "group": 2, "root": "E6010", "fill": "E7010-P1"}',
                0.95,
                1.25,
                180.0,
                20.0,
                0,
                "PWHT Uygulanmadı",
                '{"tensile": [{"id": "T1", "result": 540, "location": "Base Metal", "status": "PASS"}, {"id": "T2", "result": 535, "location": "Base Metal", "status": "PASS"}], "nick_break": "All Sound", "bend": "4 Specimens Acceptable"}',
                '{"thickness": "3.9 mm - 16.36 mm", "diameter": "Tüm Çaplar (All Diameters)", "base_metal": "Nominal SMYS <= X52", "filler_metal": "Grup 1 ve Grup 2 (E6010 / E7010-P1)", "position": "Fixed (5G) qualifies Roll (1G); diameter is non-essential in Section 5"}',
                "M. Yılmaz (IWE/EWE #TR-4912)",
                "2026-08-15"
            ))

            # Also an ASME certified PQR
            cursor.execute("""
            INSERT INTO pqr_records (
                pqr_number, standard, manufacturing_type, application_method, category,
                pipe_od_mm, wall_thickness_mm, base_metal_1, welding_process, position,
                progression, filler_metal_data, heat_input_min, heat_input_max,
                max_interpass_c, min_preheat_c, pwht_applied, pwht_notes,
                test_results_data, qualified_range_data, certified_by, certified_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "PQR-ASME-2026-02",
                "ASME Section IX",
                "Pressure Vessel (Sec VIII Div 1)",
                "manual",
                "Standard (No Toughness)",
                168.3,
                10.97,  # Sch 80
                "SA-516 Gr. 70",
                "SMAW",
                "6G",
                "vertical_up",
                '{"class": "E7018", "f_no": 4, "a_no": 1}',
                1.10,
                1.45,
                200.0,
                50.0,
                0,
                "N/A",
                '{"tensile": "2 specimens > 485 MPa", "bend": "4 Side Bends No Cracks"}',
                '{"thickness": "5.0 mm - 21.94 mm", "diameter": "All Diameters", "base_metal": "P-No 1 Gr 1 & Gr 2", "position": "All Positions"}',
                "K. Demir (IWE #TR-3381)",
                "2026-07-20"
            ))
            conn.commit()
        else:
            # Mevcut DB'ye dokunma: demo kayitlar kullanici verisi olabilir; zorunlu UPDATE yapilmaz.
            # Gerekirse WPS_SEED_DEMO=force ile asagidaki kanonik guncelleme manuel uygulanabilir.
            if os.environ.get("WPS_SEED_DEMO") == "force":
                cursor.execute("""
                UPDATE pqr_records
                SET filler_metal_data = '{"class": "E6010 / E7010-P1", "group": 2, "root": "E6010", "fill": "E7010-P1"}',
                    progression = 'vertical_down',
                    position = '5G'
                WHERE pqr_number = 'PQR-API-2026-01'
                """)
                cursor.execute("UPDATE pqr_records SET position = '6G' WHERE pqr_number = 'PQR-ASME-2026-02'")
                conn.commit()

@app.get("/", response_class=FileResponse)
def get_root():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(index_path, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    return HTMLResponse("<h1>Welding Platform API is running. UI is loading...</h1>")

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "version": APP_VERSION,
        "standards": ["API 1104 22nd Ed (incl. Addendum 1)", "ASME Sec IX 2023", "EN ISO 15614-1:2017"],
    }
