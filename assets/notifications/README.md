# Custom completion sounds

Place these exact MP3 files here:

- `chisper-gentle-reminder-chime-638363.mp3` — focus session complete
- `universfield-new-notification-028-383966.mp3` — task reminder due

The installer includes PCM WAV copies made from these exact clips for reliable Windows playback. The app prefers the WAV copy, then the MP3, then the Windows notification sound as a fallback. To refresh the WAVs, run `python -m packaging.convert_alerts` in the project environment. Both alerts respect the **Play reminder and focus chime** setting. The Windows installer build includes this directory automatically.
