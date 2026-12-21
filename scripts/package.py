"""Build the local release from a small explicit allowlist."""

from pathlib import Path
import hashlib
import re
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
patterns = [
    ".gitignore",
    "LICENSE",
    "docs/index.html",
    "docs/site.css",
    "docs/site.js",
    "docs/.nojekyll",
    "docs/markets.png",
    "docs/posterior.mp4",
    "docs/posterior.pdf",
    "docs/procurement.pdf",
    "paper/brand.tex",
    "paper/procurement.tex",
    "paper/information.py",
    "paper/posterior.tex",
    "paper/coverage.py",
    "paper/replay.py",
    "paper/coverage.dat",
    "paper/checks.tex",
    "README.md",
    "EVIDENCE.md",
    "CONDITIONAL_MARKETS.md",
    "SUBMISSION.md",
    "PITCH.md",
    "run-local.sh",
    "requirements.txt",
    "requirements.lock",
    "package.json",
    "package-lock.json",
    "contracts/*.mjs",
    "contracts/*.sol",
    "subnet/*.py",
    "subnet/README.md",
    "subnet/examples/*.json",
    "subnet/web/index.html",
    "subnet/web/style.css",
    "subnet/web/app.js",
    "scripts/*.mjs",
    "scripts/package.py",
    "scripts/check.sh",
    "demo/markets.png",
    "demo/round.json",
    "demo/experiments.json",
    "demo/testnet.json",
    "demo/testnet.owner.json",
    "demo/testnet.observed.json",
    "demo/testnet.transition.json",
    "demo/market-testnet.json",
    "demo/market-testnet.validator.json",
    "demo/market-testnet.observed.json",
    "demo/market-testnet.transition.json",
    "demo/epoch.json",
    "demo/entry.json",
    "demo/learning.json",
    "demo/posterior.mp4",
]
files = set()
for pattern in patterns:
    paths = list(root.glob(pattern))
    if not paths:
        raise FileNotFoundError(pattern)
    for path in paths:
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(path)
        files.add(path)
for p in files:
    if p.suffix == ".md":
        for href in re.findall(r"\]\(([^)]+)\)", p.read_text()):
            if "://" not in href and not href.startswith("#"):
                if (p.parent / href.split("#")[0]).resolve() not in files:
                    raise ValueError(href)
    if p.suffix not in {".mp4", ".png"}:
        if str(root).encode() in p.read_bytes():
            raise ValueError(f"absolute workspace path in {p}")
dest = root / "dist" / "posterior-local.zip"
dest.parent.mkdir(exist_ok=True)
with ZipFile(dest.with_suffix(".tmp"), "w", ZIP_DEFLATED) as z:
    for path in sorted(files):
        z.write(path, path.relative_to(root))
with ZipFile(dest.with_suffix(".tmp")) as z:
    if z.testzip() is not None:
        raise ValueError("archive failed verification")
dest.with_suffix(".tmp").replace(dest)
digest = hashlib.sha256(dest.read_bytes()).hexdigest()
dest.with_suffix(".sha256").write_text(f"{digest}  {dest.name}\n")
print(len(files), "files", digest)
