"""Build a portable Windows folder with the current Python and PySide6 runtimes."""

import argparse
import shutil
import sys
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
QT_MODULES = ("Core", "Gui", "Widgets", "Network", "OpenGL", "Svg")
IGNORED = shutil.ignore_patterns("__pycache__", "*.pyc", "site-packages", "ensurepip", "test", "tests")


def copy_matches(source: Path, target: Path, *patterns: str):
    target.mkdir(parents=True, exist_ok=True)
    for pattern in patterns:
        for file in source.glob(pattern):
            if file.is_file():
                shutil.copy2(file, target / file.name)


def bundle_runtime(target: Path):
    python_root = Path(sys.base_prefix)
    pyside_root = Path(find_spec("PySide6").origin).parent
    shiboken_root = Path(find_spec("shiboken6").origin).parent
    runtime = target / "runtime"
    copy_matches(python_root, runtime, "python*.exe", "python*.dll", "vcruntime*.dll", "LICENSE.txt")
    shutil.copytree(python_root / "DLLs", runtime / "DLLs", ignore=IGNORED)
    shutil.copytree(python_root / "Lib", runtime / "Lib", ignore=IGNORED)
    version = f"{sys.version_info.major}{sys.version_info.minor}"
    (runtime / f"python{version}._pth").write_text("Lib\nDLLs\nLib/site-packages\n..\n", encoding="ascii")

    packages = runtime / "Lib" / "site-packages"
    qt = packages / "PySide6"
    copy_matches(pyside_root, qt, "*.py", "*abi3.dll", "msvcp*.dll", "vcruntime*.dll",
                 "concrt*.dll", "opengl32sw.dll",
                 *(f"Qt6{module}.dll" for module in QT_MODULES),
                 *(f"Qt{module}.pyd" for module in QT_MODULES))
    for plugin_type in ("platforms", "styles"):
        shutil.copytree(pyside_root / "plugins" / plugin_type, qt / "plugins" / plugin_type)
    copy_matches(shiboken_root, packages / "shiboken6", "*.py", "*.pyd", "*.dll")

    for pattern in ("pyside6-*.dist-info", "pyside6_essentials-*.dist-info",
                    "pyside6_addons-*.dist-info", "shiboken6-*.dist-info"):
        for metadata in pyside_root.parent.glob(pattern):
            shutil.copytree(metadata, packages / metadata.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "DesktopBuddy")
    args = parser.parse_args()
    output = args.output.resolve()
    if sys.platform != "win32":
        parser.error("Build the Windows package on Windows.")
    if output.exists():
        parser.error("Choose a new output folder or move the previous package first.")
    if not all(find_spec(module) for module in ("PySide6", "shiboken6")):
        parser.error("Install requirements.txt in the build environment first.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="desktop-buddy-build-", dir=output.parent) as folder:
        bundle = Path(folder) / "bundle"
        bundle.mkdir()
        bundle_runtime(bundle)
        shutil.copytree(ROOT / "desktop_buddy", bundle / "desktop_buddy", ignore=IGNORED)
        shutil.copytree(ROOT / "assets", bundle / "assets", ignore=IGNORED)
        shutil.copy2(ROOT / "launch_desktop_buddy.py", bundle)
        shutil.copy2(ROOT / "packaging" / "Start-DesktopBuddy.cmd", bundle)
        try:
            bundle.rename(output)
        except PermissionError:
            # Windows can temporarily deny a directory rename after copying many files.
            # A fresh destination preserves prior builds without requiring a rename.
            shutil.copytree(bundle, output)
    print(output / "Start-DesktopBuddy.cmd")


if __name__ == "__main__":
    main()
