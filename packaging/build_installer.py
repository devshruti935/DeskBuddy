"""Build a single-file Windows installer containing a portable DeskBuddy bundle."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]

def write_manifest(executable, manifest, version):
    digest = hashlib.sha256()
    with executable.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    record = {"schema": 1, "version": version, "installer": "DeskBuddySetup.exe",
              "size": executable.stat().st_size, "sha256": digest.hexdigest()}
    manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary = manifest.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "website" / "DeskBuddySetup.exe")
    parser.add_argument("--manifest", type=Path, help="Write the release update manifest alongside a candidate installer")
    args = parser.parse_args()
    bundle = args.bundle.resolve()
    output = args.output.resolve()
    if not (bundle / "launch_desktop_buddy.py").exists():
        parser.error("Build the portable Windows package first.")
    framework = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319"
    compiler = framework / "csc.exe"
    if not compiler.exists():
        parser.error("The Windows .NET Framework C# compiler is required.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="deskbuddy-setup-") as directory:
        payload = Path(directory) / "payload.zip"
        with ZipFile(payload, "w", ZIP_DEFLATED, compresslevel=5) as archive:
            for file in sorted(bundle.rglob("*")):
                if file.is_file() and "__pycache__" not in file.parts:
                    archive.write(file, file.relative_to(bundle).as_posix())
        version = re.search(r'__version__ = "([0-9.]+)"', (bundle / "desktop_buddy" / "__init__.py").read_text(encoding="utf-8")).group(1)
        setup_source = Path(directory) / "DeskBuddySetup.cs"
        setup_source.write_text((ROOT / "packaging" / "DeskBuddySetup.cs").read_text(encoding="utf-8").replace("__DESKBUDDY_VERSION__", version), encoding="utf-8")
        executable = Path(directory) / output.name
        subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64",
            "/optimize+", "/win32icon:" + str(ROOT / "packaging" / "DeskBuddy.ico"),
            "/resource:" + str(ROOT / "packaging" / "DeskBuddy.ico") + ",DeskBuddy.icon",
            "/reference:Microsoft.CSharp.dll", "/out:" + str(executable), "/resource:" + str(payload) + ",DeskBuddy.payload.zip",
            "/reference:System.Windows.Forms.dll", "/reference:System.IO.Compression.dll",
            "/reference:System.IO.Compression.FileSystem.dll", str(setup_source)], check=True)
        import shutil
        shutil.copy2(executable, output)
    manifest = args.manifest or (ROOT / "website" / "update.json" if output == ROOT / "website" / "DeskBuddySetup.exe" else None)
    if manifest is not None:
        write_manifest(output, manifest.resolve(), version)
        print(manifest.resolve())
    print(output)

if __name__ == "__main__":
    main()
