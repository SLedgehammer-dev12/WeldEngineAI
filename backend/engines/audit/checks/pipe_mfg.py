"""
Audit Check: Pipe Manufacturing / Spiral (HSAW) Seam
API 1104 5.4.2.2 / Project Specification (HSAW)
"""

from ..base import AuditContext, CheckResult, pass_check, fail_check, warning_check


def check_pipe_mfg(ctx: AuditContext) -> CheckResult:
    """Check pipe manufacturing method compatibility."""
    checks = []
    violations = []
    qualified_ranges = {}
    
    pqr_mfg = str(ctx.pqr_get("pipe_mfg") or ctx.pqr_get("pipe_manufacturing") 
                  or ctx.pqr_get("seam_type") or "").strip().lower()
    wps_mfg = str(ctx.wps_get("pipe_mfg") or ctx.wps_get("pipe_manufacturing") 
                  or ctx.wps_get("seam_type") or "").strip().lower()
    
    spiral_keys = ["spiral", "hsaw", "helical", "sawh", "helezoni"]
    pqr_is_spiral = any(k in pqr_mfg for k in spiral_keys)
    wps_is_spiral = any(k in wps_mfg for k in spiral_keys)
    
    if pqr_mfg or wps_mfg:
        if pqr_is_spiral != wps_is_spiral:
            msg = (
                f"Boru İmalat Yöntemi (Spiral/HSAW) Değişimi: PQR ({pqr_mfg or 'tanımsız'}) -> "
                f"WPS ({wps_mfg or 'tanımsız'}). Spiral (HSAW) borularda helis açısı, "
                f"serit genişliği ve spiral dikiş kalifikasyonu ayrı Essential Variable'dir; "
                f"farklı imalat yöntemi aynı PQR ile kapsanamaz."
            )
            violations.append(msg)
            checks.append(fail_check(
                "Boru İmalat Yöntemi / Spiral (HSAW)",
                "API 1104 5.4.2.2 / Proje Şartnamesi (HSAW)",
                msg
            ))
        else:
            checks.append(pass_check(
                "Boru İmalat Yöntemi / Spiral (HSAW)",
                "API 1104 5.4.2.2",
                f"Boru imalat yöntemi uyumlu ({wps_mfg})."
            ))
        if wps_is_spiral:
            checks.append(warning_check(
                "Spiral Dikiş Ek Şartları (HSAW)",
                "API 1104 + Proje Şartnamesi (HSAW)",
                "Spiral boruda helis açısı/serit genişliği değişimi, tokluk yön bağımlılığı "
                "(T-L) ve spiral dikiş onarım sınırları PQR'da ayrıca belgelenmelidir."
            ))
    else:
        checks.append({
            "parameter": "Boru İmalat Yöntemi / Spiral (HSAW)",
            "status": "SKIPPED",
            "rule": "API 1104 5.4.2.2",
            "details": (
                "Boru imalat yöntemi (seamless/ERW/LSAW/HSAW-spiral) belirtilmediği için "
                "spiral kontrolü atlandı. Spiral boru kullanılacaksa pipe_mfg='HSAW-spiral' giriniz."
            )
        })
    
    qualified_ranges["pipe_mfg"] = pqr_mfg or "tanımsız (düz boru varsayımı)"
    
    return {"checks": checks, "violations": violations, "qualified_ranges": qualified_ranges}