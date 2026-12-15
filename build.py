"""Copy Flask static assets into Vercel's public directory."""
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "caregov" / "static"
DESTINATION = ROOT / "public" / "static"

shutil.copytree(SOURCE, DESTINATION, dirs_exist_ok=True)
