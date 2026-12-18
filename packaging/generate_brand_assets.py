"""Create resized website and Windows icon assets from the supplied logo."""
from pathlib import Path
from struct import pack
from PySide6.QtCore import Qt, QBuffer, QIODevice
from PySide6.QtGui import QImage

ROOT = Path(__file__).resolve().parents[1]
def main():
    source = QImage(str(ROOT / "assets" / "branding" / "logo.png"))
    if source.isNull():
        raise RuntimeError("Supply assets/branding/logo.png")
    # Preserve the artwork itself; trim the generous outer space for legibility.
    square = source.copy(180, 150, 1640, 1640)
    wordmark = source.copy(215, 525, 1570, 850)
    output = ROOT / "website" / "assets"
    output.mkdir(parents=True, exist_ok=True)
    wordmark.scaledToWidth(320, Qt.TransformationMode.SmoothTransformation).save(str(output / "logo.png"))
    square.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(str(output / "logo-icon.png"))
    sizes = [16, 24, 32, 48, 64, 128, 256]
    frames = []
    for size in sizes:
        frame = square.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        frame.save(buf, "PNG")
        frames.append(bytes(buf.data()))
    offset = 6 + len(frames) * 16
    entries = []
    for size, data in zip(sizes, frames):
        entries.append(pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    (ROOT / "packaging" / "DeskBuddy.ico").write_bytes(pack("<HHH", 0, 1, len(frames)) + b"".join(entries) + b"".join(frames))
    (ROOT / "assets" / "branding" / "DeskBuddy.ico").write_bytes((ROOT / "packaging" / "DeskBuddy.ico").read_bytes())

if __name__ == "__main__":
    main()
