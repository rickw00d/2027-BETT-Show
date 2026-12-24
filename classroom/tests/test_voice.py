import io
import unittest
import wave
from unittest.mock import patch
from importlib.util import find_spec

from fastapi.testclient import TestClient
from app.main import app
from app.voice import MODEL, spoken


class Playback(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def play(self, text):
        return self.client.post("/api/speech", json={"text":text})

    def test_maths(self):
        self.assertEqual(" ".join(spoken("3x + 7 = 22").split()), "3 x plus 7 equals 22")
        self.assertIn("divided by", spoken("8/2"))

    def test_invalid(self):
        with patch("app.voice.synthesise") as generate:
            for value in (" ", "x"*321, "..."):
                self.assertEqual(self.play(value).status_code,422)
            generate.assert_not_called()

    def test_no_local_model(self):
        with patch("app.voice.synthesise",side_effect=FileNotFoundError("private path")):
            result = self.play("Try another step.")
            self.assertEqual(result.status_code,503)
            self.assertNotIn("private path",result.text)

    @unittest.skipUnless(MODEL.is_file() and find_spec("piper_tts"), "Run setup-voice.sh first")
    def test_real_audio(self):
        result = self.play("Try subtracting seven from both sides.")
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.headers["cache-control"],"no-store")
        self.assertEqual(result.headers["content-type"],"audio/wav")
        with wave.open(io.BytesIO(result.content)) as audio:
            self.assertGreater(audio.getnframes(),audio.getframerate())
            self.assertGreater(len(set(audio.readframes(audio.getnframes()))),10)

    def test_legacy_language_cannot_change_english_voice(self):
        with patch("app.voice.synthesise", return_value=b"audio") as generate:
            response = self.client.post("/api/speech", json={"lang": "fr", "text": "Try another step."})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["content-language"], "en-GB")
            generate.assert_called_once_with("Try another step.")
