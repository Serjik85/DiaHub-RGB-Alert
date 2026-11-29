"""Package a complete Windows bundle and produce a SHA-256 checksum."""

import argparse
import hashlib
import zipfile
from pathlib import Path

from diahub_rgb import __version__


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", type=Path, default=Path("dist/DiaHub-RGB-Alert"))
    parser.add_argument("--output-dir", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    source = args.dist_dir.resolve()
    required = [
        "DiaHub-RGB-Alert.exe",
        "_internal",
        "LICENSE.txt",
        "START_HERE.txt",
        "THIRD_PARTY_NOTICES.md",
    ]
    if any(not (source / name).exists() for name in required):
        parser.error("Build and prepare the complete application directory first")
    files = sorted(p for p in source.rglob("*") if p.is_file())
    for path in files:
        if (
            path.name in {"config.local.json", "rgb_backup.json", "credentials.json", ".env"}
            or path.name.startswith("recovery")
            and path.suffix == ".json"
            or path.suffix == ".log"
            or path.name.startswith(".env.")
        ):
            raise SystemExit(f"Private runtime file must not be packaged: {path.name}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    archive = args.output_dir / f"DiaHub-RGB-Alert-v{__version__}-windows-x64.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zipped:
        for path in files:
            zipped.write(path, Path("DiaHub-RGB-Alert") / path.relative_to(source))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (args.output_dir / "SHA256SUMS.txt").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(f"Created {archive} ({archive.stat().st_size:,} bytes)")
    print(f"SHA-256: {digest}")


if __name__ == "__main__":
    main()
