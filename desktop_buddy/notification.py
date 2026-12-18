"""One-shot custom Windows MP3 alerts for focus completion and task reminders."""
import ctypes
import logging
from pathlib import Path

SOUND_DIRECTORY = Path(__file__).resolve().parents[1] / "assets" / "notifications"
CLIPS = {
    "focus": "chisper-gentle-reminder-chime-638363.mp3",
    "reminder": "universfield-new-notification-028-383966.mp3",
}


def _play_mp3(path: Path, kind: str) -> bool:
    """Play asynchronously through Windows MCI without adding Qt audio dependencies."""
    try:
        send = ctypes.WinDLL("winmm").mciSendStringW
    except (AttributeError, OSError):
        return False
    send.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
    send.restype = ctypes.c_ulong
    alias = f"deskbuddy_{kind}"
    # Close the previous instance of this alert, if any.
    send(f"close {alias}", None, 0, None)
    result = send(f'open "{path.resolve()}" type mpegvideo alias {alias}', None, 0, None)
    if result:
        return False
    result = send(f"play {alias} from 0", None, 0, None)
    if result:
        send(f"close {alias}", None, 0, None)
        return False
    return True


def _play_wav(path: Path) -> bool:
    """Use the Windows PCM audio API without extra runtime dependencies."""
    try:
        import winsound
        winsound.PlaySound(str(path.resolve()), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except (ImportError, RuntimeError, OSError):
        return False


def _play_system_alert():
    try:
        import winsound
    except ImportError:
        return
    try:
        winsound.PlaySound("SystemNotification", winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except RuntimeError:
        try:
            winsound.MessageBeep(winsound.MB_OK)
        except RuntimeError:
            logging.warning("Windows notification sound unavailable")


def play_alert(kind: str):
    """Play the assigned clip, falling back to a system chime if unavailable."""
    if kind not in CLIPS:
        raise ValueError(f"Unknown alert type: {kind}")
    path = SOUND_DIRECTORY / CLIPS[kind]
    wav = path.with_suffix(".wav")
    if wav.is_file() and _play_wav(wav):
        return
    if path.is_file() and _play_mp3(path, kind):
        return
    _play_system_alert()
