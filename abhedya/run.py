"""Quick launcher for ABHEDYA Streamlit app."""

import subprocess
import sys
from pathlib import Path

APP_PATH = Path(__file__).parent / "app.py"

if __name__ == "__main__":
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        str(APP_PATH),
        "--server.port", "8501",
        "--theme.base", "dark",
        "--theme.primaryColor", "#00ff88",
        "--theme.backgroundColor", "#0a0a1a",
        "--theme.secondaryBackgroundColor", "#1a1a2e",
        "--theme.textColor", "#ccd6f6",
    ])
