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

    def test_language_validation(self):
        from app.voice import SAMPLES, WORDS
        from app.prompts import LANG_NAMES, REPLY_RULES
        self.assertEqual(set(SAMPLES), set(LANG_NAMES))
        self.assertEqual(set(SAMPLES), set(REPLY_RULES))
        with patch("app.voice.synthesise", return_value=b"audio") as generate:
            for lang,text in SAMPLES.items():
                with self.subTest(lang=lang):
                    response=self.client.post("/api/speech", json=dict(lang=lang,text=text))
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.headers["content-language"],lang)
                    generate.assert_called_with(text,lang)
                    self.assertIn(WORDS[lang.split("-")[0]][0],spoken("3x + 7 = 22",lang))
            self.assertEqual(self.client.post("/api/speech",json=dict(lang="unsupported",text="abc")).status_code,422)

    @unittest.skipUnless(find_spec("lingua"), "Run setup-voice.sh first")
    def test_teacher_automatic(self):
        from app.voice import SAMPLES,detect
        for lang,text in SAMPLES.items():
            self.assertEqual(detect(text).split("-")[0],lang.split("-")[0])

    @unittest.skipUnless(MODEL.with_name("zh_CN-chaowen-medium.onnx").is_file(), "Run setup-voice.sh first")
    def test_offline_languages(self):
        from app.voice import SAMPLES
        with patch("socket.socket.connect",side_effect=AssertionError("Unexpected network connection")):
            for lang,text in SAMPLES.items():
                with self.subTest(lang=lang):
                    result=self.client.post("/api/speech",json=dict(lang=lang,text=text))
                    self.assertEqual(result.status_code,200)
                    with wave.open(io.BytesIO(result.content)) as audio:
                        self.assertGreater(audio.getnframes(),audio.getframerate()//2)
                        self.assertGreater(len(set(audio.readframes(audio.getnframes()))),10)
