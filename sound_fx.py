"""Optional gentle synthesized chime sounds using Windows built-in winsound."""

from __future__ import annotations

import array
import io
import math
import wave

try:
    import winsound
except Exception:  # pragma: no cover - non-Windows fallback
    winsound = None  # type: ignore[assignment]


class CozySoundFX:
    """Synthesizes soft, non-intrusive chime tones in memory with zero external deps."""

    def __init__(self) -> None:
        self._ready = winsound is not None
        self._sounds: dict[str, bytes] = {}
        if not self._ready:
            return
        self._sounds["pet"] = self._make_wav_chime([(659.25, 0.07), (880.0, 0.09)], volume=0.14)

    def _make_wav_chime(self, notes: list[tuple[float, float]], volume: float = 0.14) -> bytes:
        sample_rate = 22050
        samples = array.array("h")
        for freq, dur in notes:
            n_frames = int(sample_rate * dur)
            for i in range(n_frames):
                t = i / sample_rate
                env = math.exp(-t * 18.0) * min(1.0, i / 120.0)
                val = math.sin(2.0 * math.pi * freq * t) * env * volume
                samples.append(max(-32767, min(32767, int(val * 32767))))

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(samples.tobytes())
        return buf.getvalue()

    def play(self, name: str, enabled: bool) -> None:
        if not enabled or not self._ready or winsound is None:
            return
        wav_bytes = self._sounds.get(name)
        if wav_bytes is not None:
            try:
                winsound.PlaySound(
                    wav_bytes,
                    winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                )
            except Exception:
                pass
