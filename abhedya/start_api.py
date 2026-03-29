"""Quick launcher for the ABHEDYA FastAPI server."""

import sys
import os

from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "abhedya.api:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
