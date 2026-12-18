"""Convert the supplied alert MP3s to widely supported PCM WAV at build time."""
from pathlib import Path
import wave
from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, QUrl
from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat

ROOT = Path(__file__).resolve().parents[1] / "assets" / "notifications"
def convert(path: Path):
    decoder = QAudioDecoder()
    audio_format = QAudioFormat()
    audio_format.setSampleRate(44100)
    audio_format.setChannelCount(2)
    audio_format.setSampleFormat(QAudioFormat.SampleFormat.Int16)
    decoder.setAudioFormat(audio_format)
    chunks = []
    errors = []
    loop = QEventLoop()
    timeout = QTimer(singleShot=True, interval=15000)
    timeout.timeout.connect(lambda: (errors.append("Decode timeout"), loop.quit()))
    def receive():
        buffer = decoder.read()
        if buffer.isValid():
            fmt = buffer.format()
            if (fmt.sampleRate(), fmt.channelCount(), fmt.sampleFormat()) != (44100, 2, QAudioFormat.SampleFormat.Int16):
                errors.append("Unexpected decoded format")
                loop.quit()
            else:
                chunks.append(bytes(buffer.data()))
    decoder.bufferReady.connect(receive)
    decoder.finished.connect(loop.quit)
    decoder.error.connect(lambda error: (errors.append(decoder.errorString()), loop.quit()))
    decoder.setSource(QUrl.fromLocalFile(str(path.resolve())))
    timeout.start()
    decoder.start()
    loop.exec()
    decoder.stop()
    timeout.stop()
    if errors or not chunks:
        raise RuntimeError(f"Failed to decode {path.name}: {errors}")
    out = path.with_suffix(".wav")
    with wave.open(str(out), "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        wav.writeframes(b"".join(chunks))
    with wave.open(str(out), "rb") as wav:
        print(f"{out.name}: {wav.getnframes()/wav.getframerate():.2f} seconds, PCM16")

if __name__ == "__main__":
    app = QCoreApplication([])
    for clip in sorted(ROOT.glob("*.mp3")):
        convert(clip)
