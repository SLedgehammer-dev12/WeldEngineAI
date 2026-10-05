"""
PDF Generation Wrappers
High-level wrapper functions for backward compatibility.
"""

from typing import Dict, Any, Optional
from .audit_report import generate_audit_report_pdf
from .pwps_pdf import generate_api1104_pwps_pdf
from .asme_qw482 import generate_asme_qw482_pdf
from .asme_qw483 import generate_asme_qw483_pqr_pdf
from .api1104_pqr import generate_api1104_pqr_pdf


def generate_pqr_pdf(pqr_data: Dict[str, Any]) -> bytes:
    """
    Generate PQR PDF based on standard.
    
    Args:
        pqr_data: Dictionary containing PQR data with 'standard' key
        
    Returns:
        bytes: Generated PDF
    """
    standard = pqr_data.get('standard', 'API 1104')
    
    if standard.startswith('API'):
        return generate_api1104_pqr_pdf(pqr_data)
    else:
        return generate_asme_qw483_pqr_pdf(pqr_data)


def generate_pwps_pdf(pwps_data: Dict[str, Any]) -> bytes:
    """
    Generate pWPS PDF based on standard.
    
    Args:
        pwps_data: Dictionary containing pWPS data with 'standard' key
        
    Returns:
        bytes: Generated PDF
    """
    standard = pwps_data.get('standard', 'API 1104')
    
    if standard.startswith('API'):
        return generate_api1104_pwps_pdf(pwps_data)
    else:
        return generate_asme_qw482_pdf(pwps_data)


def generate_pqr_pdf_by_standard(pqr_data: Dict[str, Any], standard: Optional[str] = None) -> bytes:
    """
    Generate PQR PDF with explicit standard.
    
    Args:
        pqr_data: PQR data
        standard: 'API 1104' or 'ASME Section IX'
        
    Returns:
        bytes: Generated PDF
    """
    if standard is None:
        standard = pqr_data.get('standard', 'API 1104')
    
    if standard.startswith('API'):
        return generate_api1104_pqr_pdf(pqr_data)
    else:
        return generate_asme_qw483_pqr_pdf(pqr_data)


def generate_pwps_pdf_by_standard(pwps_data: Dict[str, Any], standard: Optional[str] = None) -> bytes:
    """
    Generate pWPS PDF with explicit standard.
    
    Args:
        pwps_data: pWPS data
        standard: 'API 1104' or 'ASME Section IX'
        
    Returns:
        bytes: Generated PDF
    """
    if standard is None:
        standard = pwps_data.get('standard', 'API 1104')
    
    if standard.startswith('API'):
        return generate_api1104_pwps_pdf(pwps_data)
    else:
        return generate_asme_qw482_pdf(pwps_data)


__all__ = [
    'generate_pqr_pdf',
    'generate_pwps_pdf',
    'generate_pqr_pdf_by_standard',
    'generate_pwps_pdf_by_standard',
    'generate_audit_report_pdf',
    'generate_api1104_pwps_pdf',
    'generate_asme_qw482_pdf',
    'generate_asme_qw483_pqr_pdf',
    'generate_api1104_pqr_pdf',
]