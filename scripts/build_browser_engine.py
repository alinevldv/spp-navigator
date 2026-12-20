"""Pack the Python side of SPP Navigator for the GitHub Pages version (docs/HOSTING.md).

Writes web/public/engine/: Pyodide (Python for browsers, from web/node_modules), the Python packages
the API needs, and one zip with the API, the engine, the rules, the fictional company and the fonts.
The site serves all of it itself, so a visitor's browser contacts no other service.

Run after `npm ci` in web/:  python scripts/build_browser_engine.py
"""

import hashlib
import io
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYODIDE = ROOT / "web" / "node_modules" / "pyodide"
FONTS = ROOT / "web" / "node_modules" / "dejavu-fonts-ttf" / "ttf"
OUT = ROOT / "web" / "public" / "engine"
CORE = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]
UNION_LIST = "docs/sources/union-list-critical-medicines-en.xlsx"
# Packages the Pyodide project builds for browsers; its lock file fixes the version and checksum.
FROM_PYODIDE = [
    *("sqlalchemy", "pydantic", "pydantic-core", "fastapi", "starlette", "anyio", "pyyaml", "lxml"),
    *("pillow", "tzdata", "typing-extensions", "annotated-types", "idna", "sniffio"),
    *("typing-inspection", "annotated-doc", "charset-normalizer"),
]
# Plain-Python packages Pyodide does not offer, from the Python Package Index.
FROM_PYPI = ["openpyxl==3.1.5", "et_xmlfile==2.0.0", "reportlab==5.1.0", "python-docx==1.2.0"]


def copy_pyodide() -> dict:
    """Copy Pyodide itself; returns its lock file."""
    (OUT / "pyodide").mkdir(parents=True)
    for name in CORE:
        shutil.copy(PYODIDE / name, OUT / "pyodide" / name)
    return json.loads((PYODIDE / "pyodide-lock.json").read_text())


def fetch_packages(lock: dict) -> list[str]:
    """Download the packages (checking Pyodide's checksums); returns their file names."""
    folder = OUT / "packages"
    folder.mkdir()
    version = json.loads((PYODIDE / "package.json").read_text())["version"]
    for name in FROM_PYODIDE:
        entry = lock["packages"][name]
        url = f"https://cdn.jsdelivr.net/pyodide/v{version}/full/{entry['file_name']}"
        with urllib.request.urlopen(url, timeout=60) as answer:
            content = answer.read()
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise SystemExit(f"{entry['file_name']} does not match its checksum; not used.")
        (folder / entry["file_name"]).write_bytes(content)
    pip = [sys.executable, "-m", "pip", "download", "--quiet", "--no-deps", "--only-binary=:all:"]
    subprocess.run([*pip, "--dest", str(folder), *FROM_PYPI], check=True)
    return sorted(p.name for p in folder.iterdir())


def app_files() -> dict[str, Path]:
    """Every project file the API needs while running, by its path inside the zip."""
    found = [
        *sorted((ROOT / "api").glob("*.py")),
        *sorted((ROOT / "src" / "spp_navigator").rglob("*.py")),
        *sorted((ROOT / "config").glob("*.yaml")),
        *sorted((ROOT / "data" / "alpenrose").glob("*.csv")),
        ROOT / UNION_LIST,
    ]
    files = {p.relative_to(ROOT).as_posix(): p for p in found}
    return files | {f"fonts/{n}": FONTS / n for n in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")}


def data_version(files: dict[str, Path]) -> str:
    """Changes when the demo data or the tables change. A visitor's saved copy from before such a
    change no longer fits, so the site then starts them afresh."""
    digest = hashlib.sha256()
    for name, path in files.items():
        if name.startswith("data/") or name.endswith(("/database.py", "/loaders.py")):
            digest.update(name.encode() + path.read_bytes())
    return digest.hexdigest()[:12]


def main() -> None:
    """Build web/public/engine from scratch."""
    shutil.rmtree(OUT, ignore_errors=True)
    packages = fetch_packages(copy_pyodide())
    files = app_files()
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in files.items():
            z.writestr(zipfile.ZipInfo(name), path.read_bytes(), zipfile.ZIP_DEFLATED)
    app = f"app-{hashlib.sha256(packed.getvalue()).hexdigest()[:12]}.zip"
    (OUT / app).write_bytes(packed.getvalue())
    manifest = {"app": app, "packages": packages, "data_version": data_version(files)}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
    shutil.copy(ROOT / "web" / "browser-engine" / "worker.mjs", OUT / "worker.mjs")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"web/public/engine: {size / 1e6:.1f} MB, {len(packages)} packages")


if __name__ == "__main__":
    main()
