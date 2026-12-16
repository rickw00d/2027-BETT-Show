"""Speaker-only offline synthesis. Cache models, never classroom text or audio."""
import asyncio
import io
import re
import wave
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from . import prompts, safety

router = APIRouter()
ROOT = Path(__file__).resolve().parents[1] / ".bett/voice"
MODELS = dict(en="en_GB-jenny_dioco", es="es_ES-davefx", fr="fr_FR-siwis",
              de="de_DE-thorsten", pt="pt_BR-faber", ar="ar_JO-clartts", zh="zh_CN-chaowen")
MODEL = ROOT / (MODELS["en"] + "-medium.onnx")
slot = asyncio.Lock()
WORDS = {
    "en": ("equals", "plus", "minus", "times", "divided by", "squared", "cubed"),
    "zh": ("等于", "加", "减", "乘以", "除以", "的平方", "的立方"),
    "ja": ("イコール", "たす", "ひく", "かける", "わる", "の二乗", "の三乗"),
    "de": ("gleich", "plus", "minus", "mal", "geteilt durch", "hoch zwei", "hoch drei"),
    "fr": ("égale", "plus", "moins", "fois", "divisé par", "au carré", "au cube"),
    "pt": ("igual a", "mais", "menos", "vezes", "dividido por", "ao quadrado", "ao cubo"),
    "es": ("igual a", "más", "menos", "por", "dividido entre", "al cuadrado", "al cubo"),
    "ar": ("يساوي", "زائد", "ناقص", "ضرب", "مقسوم على", "تربيع", "تكعيب"),
    "hi": ("बराबर", "जोड़", "घटा", "गुणा", "भाग", "का वर्ग", "का घन"),
}


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=320)
    lang: str = "en"


@lru_cache(maxsize=1)
def latin_detector():
    from lingua import Language, LanguageDetectorBuilder
    return LanguageDetectorBuilder.from_languages(
        Language.ENGLISH, Language.FRENCH, Language.SPANISH,
        Language.GERMAN, Language.PORTUGUESE).build()


def detect(text):
    for pattern, code in ((r"[\u3040-\u30ff]", "ja"), (r"[\u3400-\u9fff]", "zh-TW"),
                          (r"[\u0600-\u06ff]", "ar"), (r"[\u0900-\u097f]", "hi")):
        if re.search(pattern, text):
            return code
    try:
        language = latin_detector().detect_language_of(text)
    except ImportError:
        return "en"
    return language.iso_code_639_1.name.lower() if language else "en"


def mandarin():
    # Use local phrase dictionaries instead of fetching g2pW on first playback.
    from opencc import OpenCC
    from piper_tts.phonemize_chinese import ChinesePhonemizer
    from pypinyin import Style, lazy_pinyin
    from unicode_rbnf import RbnfEngine

    class Mandarin(ChinesePhonemizer):
        def __init__(self):
            self.number_engine = RbnfEngine.for_language("zh")
            self.convert = OpenCC("t2s").convert

        def g2p(self, sentence):
            tones = lazy_pinyin(sentence, style=Style.TONE3, neutral_tone_with_five=True, tone_sandhi=True,
                                errors=lambda s: [""] * len(s))
            # Neutral 一 in verb reduplications, e.g. 想一想.
            for i in range(1, len(tones)-1):
                if sentence[i] == "一" and sentence[i-1] == sentence[i+1] and tones[i-1]:
                    tones[i] = "yi5"
            return [[tone or None for tone in tones]]

        def phonemize(self, text):
            return super().phonemize(self.convert(text).replace("试著", "试着"))

    return Mandarin()


@lru_cache(maxsize=4)
def speaker(code):
    from piper_tts import PiperVoice
    voice = PiperVoice.load(ROOT / (MODELS[code] + "-medium.onnx"))
    if code == "zh":
        voice._chinese_phonemizer = mandarin()
    return voice


def spoken(text, lang="en"):
    code = lang.split("-")[0]
    text = re.sub(r"(?<=\d)(?=[a-zA-Z]\b)", " ", text)
    text = re.sub(r"(?<=[\w)])\s*/\s*(?=[\w(])", "÷", text)
    text = re.sub(r"(?<=\d)-|-(?=\d)|(?<=\s)-(?=\s)", "−", text)
    text = re.sub(r"(?<=[\w)])\s*\*\s*(?=[\w(])", "×", text)
    text = text.replace("＝", "=").replace("＋", "+")
    table = {ord(k): " "+v+" " for k, v in zip("=+−×÷²³", WORDS[code])}
    if code == "zh":
        names = "诶 比 西 迪 伊 艾弗 吉 艾尺 爱 杰 开 艾勒 艾姆 恩 欧 皮 丘 阿尔 艾丝 提 优 维 达不溜 艾克斯 歪 贼德".split()
        text = re.sub(r"(^|[=+×÷(（，：])\s*−\s*(?=\d)", r"\1负", text)
        # Read single algebra variables by name. Never spell out English prose.
        text = re.sub(r"(?<![a-zA-Z])[a-zA-Z](?![a-zA-Z])",
                      lambda m: names[ord(m[0].lower())-97], text)
        text = re.sub(r"\^([23])(?!\d)", lambda m: "²" if m[1]=="2" else "³", text)
        return re.sub(r"(?<![A-Za-z])\s+|\s+(?![A-Za-z])", "", text.translate(table))
    return " ".join(text.translate(table).split())


def synthesise(text, lang="en"):
    code = lang.split("-")[0]
    line = spoken(text, lang)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        if code == "zh":
            from piper_tts import SynthesisConfig
            config = SynthesisConfig(length_scale=0.97, noise_scale=0.42, noise_w_scale=0.27)
            wav.setparams((1, 2, 22050, 0, "NONE", ""))
            for fragment in re.split(r"([a-zA-Z]{2,}(?: [a-zA-Z]{2,})*)", line):
                if not any(c.isalnum() for c in fragment):
                    continue
                model = "en" if fragment.isascii() and fragment.replace(" ", "").isalpha() else "zh"
                speaker(model).synthesize_wav(fragment, wav, syn_config=config, set_wav_format=False)
        elif code == "ja":
            import pyopenjtalk
            signal, rate = pyopenjtalk.tts(line)
            wav.setparams((1, 2, rate, 0, "NONE", ""))
            wav.writeframes(signal.clip(-32768, 32767).astype("<i2").tobytes())
        elif code == "hi":
            from .offline_voice import write_wave
            write_wave(wav, line, code)
        else:
            speaker(code).synthesize_wav(line, wav)
    return buffer.getvalue()


@router.post("/api/speech")
async def speech(body: Speech):
    text = body.text.strip()
    if ((body.lang != "auto" and body.lang not in prompts.LANG_NAMES) or not any(c.isalnum() for c in text)
            or safety.output_violates(text)):
        raise HTTPException(422, "This passage cannot be read aloud.")
    try:
        await asyncio.wait_for(slot.acquire(), timeout=6)
    except TimeoutError:
        raise HTTPException(429, "The speaker is busy. Please try again.")
    try:
        lang = await asyncio.to_thread(detect, text) if body.lang == "auto" else body.lang
        audio = await asyncio.to_thread(synthesise, text, lang)
    except Exception:
        raise HTTPException(503, "The local voice is unavailable.") from None
    finally:
        slot.release()
    return Response(audio, media_type="audio/wav", headers={"Cache-Control":"no-store", "Content-Language":lang})


SAMPLES = {
    "en": "What is the next step?",
    "zh-TW": "請看看等式的兩邊，同時減去七會怎樣？",
    "zh-CN": "请想一想，下一步应该怎么做？",
    "es": "¿Qué operación debes hacer en ambos lados?",
    "fr": "Comment peux-tu isoler la variable ?",
    "de": "Wie kannst du die Gleichung lösen?",
    "pt": "Como podemos encontrar o valor de xis?",
    "hi": "समीकरण के दोनों पक्षों से सात घटाइए।",
    "ar": "اطرح سبعة من طرفي المعادلة.",
    "ja": "両辺から七を引いてください。",
}


if __name__ == "__main__":
    failed = []
    for language in prompts.LANG_NAMES:
        try:
            if len(synthesise(SAMPLES[language], language)) <= 44:
                raise ValueError("No audio")
        except Exception:
            failed.append(language)
    if failed:
        raise SystemExit("Unavailable voices: " + ", ".join(failed))
    print(f"Generated offline audio for {len(SAMPLES)} language settings.")
