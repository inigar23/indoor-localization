"""
Launcher script for 3D Indoor Localization Research Simulation.
Runs the FastAPI web server on http://127.0.0.1:8000.
"""

import sys
import os

# Add project root to sys.path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import uvicorn

if __name__ == "__main__":
    port = 8000
    host = "127.0.0.1"
    print(f"\n==========================================================================")
    print(f"  3D Indoor Localization & Anchor Placement Simulation Laboratory")
    print(f"  Research Simulation Server running at:")
    print(f"  --> http://{host}:{port}")
    print(f"==========================================================================\n")
    uvicorn.run("api.server:app", host=host, port=port, reload=False)
