"""Windows desktop helper. Records only between explicit local keystrokes."""

import ctypes
import msvcrt
import time
from pathlib import Path


def command(text):
    api = ctypes.windll.winmm
    error = api.mciSendStringW(text, None, 0, None)
    if error:
        message = ctypes.create_unicode_buffer(256)
        api.mciGetErrorStringW(error, message, 256)
        raise OSError(message.value)


def record():
    target = Path(".local") / ("voice-" + str(time.time_ns()) + ".wav")
    target.parent.mkdir(exist_ok=True)
    input("Press Enter to start recording with your Windows microphone. ")
    command("open new type waveaudio alias twiggyvoice")
    try:
        command(
            "set twiggyvoice time format milliseconds bitspersample 16 channels 1 samplespersec 16000 bytespersec 32000 alignment 2"
        )
        command("record twiggyvoice")
        print("Recording. Press any key to stop. Maximum 60 seconds.")
        end = time.monotonic() + 60
        while time.monotonic() < end and not msvcrt.kbhit():
            time.sleep(0.05)
        if msvcrt.kbhit():
            msvcrt.getwch()
        command("stop twiggyvoice")
        command(f'save twiggyvoice "{target.resolve()}"')
        print("Select this file in the chat microphone dialog:", target.resolve())
    finally:
        command("close twiggyvoice")


if __name__ == "__main__":
    try:
        record()
    except OSError as exc:
        print("Check Windows microphone permission and recording device.", exc)
