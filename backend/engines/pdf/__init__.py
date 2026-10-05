"""
PDF Engine - Base utilities and shared components
"""

from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import Color, black, white
from reportlab.lib.units import mm, cm, inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether, HRFlowable, Frame, PageTemplate
)
from reportlab.graphics.shapes import Drawing, Rect, Line, String, Circle, Group
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from xml.sax.saxutils import escape as _xml_escape
import math


# ==============================================================================
# Shared Style Factory
# ==============================================================================

class PDFStyles:
    """Centralized PDF style factory for consistent document styling."""
    
    _instance = None
    _styles = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_styles()
        return cls._instance
    
    def _init_styles(self):
        base = getSampleStyleSheet()
        self._styles = {
            'title': ParagraphStyle(
                'PDFTitle', parent=base['Title'],
                fontSize=16, leading=20, textColor=white,
                spaceAfter=6, alignment=TA_CENTER, fontName='Helvetica-Bold'
            ),
            'subtitle': ParagraphStyle(
                'PDFSubtitle', parent=base['Normal'],
                fontSize=10, leading=13, textColor=Color(0.7, 0.8, 1),
                spaceAfter=12, alignment=TA_CENTER, fontName='Helvetica'
            ),
            'h1': ParagraphStyle(
                'PDFH1', parent=base['Heading1'],
                fontSize=13, leading=16, textColor=Color(0.2, 0.6, 1),
                spaceBefore=12, spaceAfter=6, fontName='Helvetica-Bold'
            ),
            'h2': ParagraphStyle(
                'PDFH2', parent=base['Heading2'],
                fontSize=11, leading=14, textColor=Color(0.3, 0.7, 0.9),
                spaceBefore=10, spaceAfter=4, fontName='Helvetica-Bold'
            ),
            'body': ParagraphStyle(
                'PDFBody', parent=base['Normal'],
                fontSize=9, leading=12, textColor=black,
                spaceAfter=4, fontName='Helvetica'
            ),
            'cell': ParagraphStyle(
                'PDFCell', parent=base['Normal'],
                fontSize=8, leading=10, textColor=black,
                spaceAfter=2, fontName='Helvetica'
            ),
            'cell_bold': ParagraphStyle(
                'PDFCellBold', parent=base['Normal'],
                fontSize=8, leading=10, textColor=black,
                spaceAfter=2, fontName='Helvetica-Bold'
            ),
            'cell_header': ParagraphStyle(
                'PDFCellHeader', parent=base['Normal'],
                fontSize=8, leading=10, textColor=white,
                spaceAfter=2, fontName='Helvetica-Bold', alignment=TA_CENTER
            ),
            'small': ParagraphStyle(
                'PDFSmall', parent=base['Normal'],
                fontSize=7, leading=9, textColor=Color(0.4, 0.4, 0.5),
                spaceAfter=2, fontName='Helvetica'
            ),
            'footer': ParagraphStyle(
                'PDFFooter', parent=base['Normal'],
                fontSize=7, leading=9, textColor=Color(0.5, 0.5, 0.6),
                alignment=TA_CENTER, fontName='Helvetica-Oblique'
            ),
        }
        
        # Table styles
        self.table_base = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), Color(0.12, 0.25, 0.45)),
            ('TEXTCOLOR', (0, 0), (-1, 0), white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('GRID', (0, 0), (-1, -1), 0.5, Color(0.3, 0.3, 0.4)),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, Color(0.97, 0.98, 1)]),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ])
        
        self.table_compact = TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), Color(0.12, 0.25, 0.45)),
            ('TEXTCOLOR', (0, 0), (-1, 0), white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('GRID', (0, 0), (-1, -1), 0.4, Color(0.3, 0.3, 0.4)),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [white, Color(0.97, 0.98, 1)]),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ])
    
    def get(self, name):
        return self._styles.get(name, self._styles['body'])
    
    def table(self, compact=False):
        return self.table_compact if compact else self.table_base


# ==============================================================================
# Safe Content Helpers
# ==============================================================================

def _p(text, style):
    """Wrap dynamic values so ReportLab cannot interpret them as markup."""
    return Paragraph(_xml_escape(str(text if text is not None else "")), style)


def _safe_color(color):
    """Validate and return a safe Color object."""
    if isinstance(color, Color):
        return color
    if isinstance(color, (tuple, list)) and len(color) >= 3:
        return Color(*[min(max(c, 0), 1) for c in color[:3]])
    return Color(0, 0, 0)


def _sanitize_tree(obj):
    """Recursively escape all string values in dict/list tree for PDF safety."""
    if isinstance(obj, str):
        return _xml_escape(obj)
    if isinstance(obj, dict):
        return {k: _sanitize_tree(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_tree(v) for v in obj]
    return obj


# ==============================================================================
# Shared Drawing Helpers
# ==============================================================================

def draw_dial(drawing, cx, cy, radius, labels, values, colors=None, highlight_idx=None):
    """Draw a circular dial/clock indicator."""
    if colors is None:
        colors = ['#3b82f6'] * len(labels)  # Default blue
    
    for i, (label, value) in enumerate(zip(labels, values)):
        angle = -2 * math.pi * i / len(labels) - math.pi / 2
        x = cx + radius * 0.7 * math.cos(angle)
        y = cy + radius * 0.7 * math.sin(angle)
        
        color = colors[i] if i < len(colors) else '#3b82f6'
        if highlight_idx is not None and i == highlight_idx:
            color = '#ef4444'  # Red for highlight
        
        drawing.add(Circle(cx + radius * 0.7 * math.cos(angle), cy + radius * 0.7 * math.sin(angle), 8, fillColor=_safe_color(color), strokeColor=None))
        drawing.add(String(x, y - 4, str(label), fontSize=6, fillColor=black, textAnchor='middle'))
        drawing.add(String(x, y - 12, str(value), fontSize=7, fillColor=black, textAnchor='middle', fontName='Helvetica-Bold'))


def draw_dimension_line(drawing, x1, y1, x2, y2, label, offset=5, font_size=7):
    """Draw a dimension line with arrows and label."""
    # Main line
    drawing.add(Line(x1, y1, x2, y2, strokeColor=black, strokeWidth=1))
    # Arrow heads
    drawing.add(Line(x1, y1-2, x1, y1+2, strokeColor=black, strokeWidth=1))
    drawing.add(Line(x2, y2-2, x2, y2+2, strokeColor=black, strokeWidth=1))
    # Label
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2 + offset
    drawing.add(String(mx, my, str(label), fontSize=font_size, fillColor=black, textAnchor='middle', fontName='Helvetica-Bold'))


# ==============================================================================
# Page Templates
# ==============================================================================

def build_audit_doc_template(buffer, margins=(15*mm, 15*mm, 15*mm, 15*mm)):
    """Build a standard audit report document template."""
    left, right, top, bottom = margins
    doc = SimpleDocTemplate(
        buffer,
        pagesize=(210*mm, 297*mm),  # A4
        leftMargin=left, rightMargin=right,
        topMargin=top, bottomMargin=bottom,
        title="WPS Audit Report"
    )
    return doc


def build_pwps_doc_template(buffer, margins=(15*mm, 15*mm, 15*mm, 15*mm)):
    """Build a pWPS document template."""
    left, right, top, bottom = margins
    doc = SimpleDocTemplate(
        buffer,
        pagesize=(210*mm, 297*mm),
        leftMargin=left, rightMargin=right,
        topMargin=top, bottomMargin=bottom,
        title="pWPS Document"
    )
    return doc


# ==============================================================================
# Module Exports
# ==============================================================================

__all__ = [
    'PDFStyles',
    '_p', '_safe_color', '_sanitize_tree',
    'draw_dial', 'draw_dimension_line',
    'build_audit_doc_template', 'build_pwps_doc_template',
]