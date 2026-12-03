import os
import zipfile
from pathlib import Path

src = Path(r"C:\Users\shubh\.gemini\antigravity\scratch\scholarship_system")
dest = Path(r"C:\Users\shubh\.gemini\antigravity\scratch\scholarship_system.zip")

ignore_dirs = {"__pycache__", ".pytest_cache", ".git"}
ignore_exts = {".pyc"}

count = 0
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in ignore_dirs]
        for f in files:
            if any(f.endswith(ext) for ext in ignore_exts):
                continue
            full_path = Path(root) / f
            rel_path = full_path.relative_to(src.parent)
            z.write(full_path, str(rel_path))
            count += 1

print(f"Successfully packaged {dest} with {count} files. Size: {dest.stat().st_size / (1024*1024):.2f} MB")
