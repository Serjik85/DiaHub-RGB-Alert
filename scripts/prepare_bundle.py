"""Add first-run instructions and installed dependency license notices to a bundle."""

import argparse
import importlib.metadata
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DISTRIBUTIONS = [
    "PySide6",
    "PySide6_Essentials",
    "PySide6_Addons",
    "shiboken6",
    "hidapi",
    "requests",
    "keyring",
    "certifi",
    "charset-normalizer",
    "idna",
    "urllib3",
    "pywin32-ctypes",
    "jaraco.classes",
    "jaraco.context",
    "jaraco.functools",
    "more-itertools",
    "backports.tarfile",
    "importlib_metadata",
    "zipp",
    "typing_extensions",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app_directory", type=Path)
    args = parser.parse_args()
    target = args.app_directory.resolve()
    if not (target / "DiaHub-RGB-Alert.exe").is_file() or not (target / "_internal").is_dir():
        parser.error("Expected a complete PyInstaller application directory")
    shutil.copy2(ROOT / "LICENSE", target / "LICENSE.txt")
    shutil.copytree(ROOT / "packaging/licenses", target / "third-party-licenses/Qt", dirs_exist_ok=True)
    (target / "START_HERE.txt").write_text(
        "DiaHub RGB Alert\nCreated by Serhii Tkachenko | serhii@tkachenko.guru\n\n"
        "1. Extract the ENTIRE ZIP before launching DiaHub-RGB-Alert.exe.\n"
        "2. Keep the _internal folder next to the EXE. Python is not required.\n"
        "3. Enable Per-key RGB manually in Keychron Launcher, then close Launcher.\n"
        "4. In Keyboard, detect and connect the supported USB keyboard.\n"
        "5. In Simulator, enable 'Send TEST alerts to the connected keyboard'\n"
        "   for physical output; otherwise only the on-screen preview changes.\n"
        "6. Enter your own HTTPS Nightscout URL and read-only token in Nightscout.\n"
        "7. To close fully, choose Exit in the system tray.\n\n"
        "Supported: Keychron K1 V6 ISO RGB, stock V1.1.1, 88 LEDs, USB only.\n"
        "Not a medical device. Keep official CGM alarms enabled.\n\n"
        "README and support: https://github.com/Serjik85/DiaHub-RGB-Alert\n"
        "Never share access tokens, personal URLs or patient readings in issues.\n",
        encoding="utf-8",
    )
    notices = [
        "# Third-party components\n",
        "The application's source is MIT licensed. Dependencies retain their own licenses.\n",
        "This directory bundle uses dynamically loaded Qt/PySide6 libraries.\n",
        "Qt/PySide6 source and licensing: https://code.qt.io/pyside/pyside-setup.git/\n",
        "Qt library source: https://code.qt.io/qt/\n",
        "License texts supplied by installed packages are included in third-party-licenses.\n",
        "| Component | Version | Declared license |\n| --- | --- | --- |\n",
    ]
    for name in RUNTIME_DISTRIBUTIONS:
        try:
            dist = importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            continue
        license_name = (
            dist.metadata.get("License-Expression") or dist.metadata.get("License") or "See bundled license"
        )
        license_name = " ".join(license_name.split())
        notices.append(f"| {name} | {dist.version} | {license_name} |\n")
        for file in dist.files or []:
            if file.name.lower().startswith(("license", "copying", "notice")):
                source = Path(dist.locate_file(file))
                if source.is_file():
                    # Package-controlled names only; never copy local user data into a release.
                    dest = target / "third-party-licenses" / name / file.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, dest)
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        dest = target / "third-party-licenses" / "Python" / "LICENSE.txt"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(python_license, dest)
    (target / "THIRD_PARTY_NOTICES.md").write_text("".join(notices), encoding="utf-8")
    print(f"Prepared bundle instructions and license notices: {target}")


if __name__ == "__main__":
    main()
