"""
Convenient runner script for Welding Platform
Run via: python3 run.py
"""

import uvicorn
import os
import sys

if __name__ == "__main__":
    # Ensure current working directory is in sys.path
    curr_dir = os.path.dirname(os.path.abspath(__file__))
    if curr_dir not in sys.path:
        sys.path.insert(0, curr_dir)

    print("=" * 70)
    print(" Kaynak Mühendisliği Akıllı pWPS, PQR Rehberi ve WPS Denetim Platformu")
    print(" API 1104 (22. Baskı) & ASME Section VIII / IX (2023)")
    print("=" * 70)
    print(" Web Sunucusu Başlatılıyor: http://127.0.0.1:8055")
    print("=" * 70)
    
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8055, reload=False)
