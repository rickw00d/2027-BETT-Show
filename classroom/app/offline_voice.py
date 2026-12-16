"""Small offline fallback for Ubuntu systems with libespeak-ng1 installed."""
import ctypes as ct
from functools import lru_cache
from threading import Lock

_lock = Lock()
_callback = ct.CFUNCTYPE(ct.c_int, ct.c_void_p, ct.c_int, ct.c_void_p)


@lru_cache(maxsize=1)
def _engine():
    lib = ct.CDLL("libespeak-ng.so.1")
    # Synchronous retrieval, no sound device. Ignore embedded eSpeak commands.
    rate = lib.espeak_Initialize(2, 0, None, 0x8000)
    if rate <= 0:
        raise RuntimeError("Could not initialise the local speech engine")
    lib.espeak_Synth.argtypes = [ct.c_char_p, ct.c_size_t, ct.c_uint, ct.c_int,
                                 ct.c_uint, ct.c_uint, ct.c_void_p, ct.c_void_p]
    lib.espeak_SetSynthCallback.argtypes = [_callback]
    lib.espeak_SetSynthCallback.restype = None
    return lib, rate


def write_wave(wav, text, code):
    # The library has one callback and current voice per process.
    with _lock:
        lib, rate = _engine()
        if lib.espeak_SetVoiceByName(code.encode("ascii")):
            raise RuntimeError("Voice unavailable")
        lib.espeak_SetParameter(1, 150, 0)
        samples = bytearray()

        @_callback
        def receive(data, count, events):
            if data and count > 0:
                samples.extend(ct.string_at(data, count * 2))
            return 0

        lib.espeak_SetSynthCallback(receive)
        raw = text.replace("\x01", "").replace("\x00", "").encode("utf-8")
        try:
            # UTF-8 plain text, no SSML or inline phoneme mode.
            result = lib.espeak_Synth(raw, len(raw)+1, 0, 1, 0, 1 | 0x1000, None, None)
        finally:
            lib.espeak_SetSynthCallback(_callback())
        if result or not samples:
            raise RuntimeError("No speech produced")
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes(samples)
