from dataclasses import dataclass
import re

_WORD_RE = re.compile(r"[a-z]+")

# Exclusive and high-signal romanised markers chosen to avoid common English words.
_HINGLISH_MARKERS: dict[str, float] = {
    "mera": 1.5,
    "meri": 1.5,
    "mere": 1.2,
    "mujhe": 1.5,
    "mujhko": 1.5,
    "hum": 1.0,
    "humein": 1.5,
    "hamare": 1.5,
    "aap": 1.2,
    "aapka": 1.5,
    "aapki": 1.5,
    "kya": 1.5,
    "kyu": 1.5,
    "kyon": 1.5,
    "kyunki": 1.5,
    "kaise": 1.5,
    "kab": 1.2,
    "kaha": 1.2,
    "nahi": 1.5,
    "nahin": 1.5,
    "hai": 1.2,
    "hain": 1.2,
    "tha": 1.2,
    "thi": 1.2,
    "ho": 1.0,
    "hoga": 1.2,
    "gaya": 1.5,
    "gayi": 1.5,
    "gaye": 1.5,
    "raha": 1.5,
    "rahi": 1.5,
    "rahe": 1.5,
    "karo": 1.5,
    "karna": 1.5,
    "karne": 1.5,
    "karte": 1.5,
    "karti": 1.5,
    "kiya": 1.5,
    "kijiye": 1.5,
    "krdo": 1.5,
    "hua": 1.2,
    "hui": 1.2,
    "aur": 1.2,
    "mein": 1.2,
    "ko": 1.0,
    "se": 1.0,
    "ka": 1.0,
    "ke": 1.0,
    "ki": 0.8,
    "bhi": 1.2,
    "abhi": 1.5,
    "bahut": 1.5,
    "kaafi": 1.5,
    "thoda": 1.5,
    "jaldi": 1.5,
    "turant": 1.5,
    "madad": 1.5,
    "paisa": 1.5,
    "paise": 1.5,
    "khata": 1.5,
    "dikkat": 1.5,
    "samasya": 1.5,
    "batao": 1.5,
    "bataiye": 1.5,
    "kripya": 1.5,
    "lekin": 1.2,
    "agar": 1.2,
    "toh": 1.2,
    "phir": 1.2,
    "baad": 1.2,
    "pehle": 1.2,
    "wapas": 1.5,
    "kat": 1.0,
    "kate": 1.0,
    "band": 1.0,
    "chal": 1.0,
    "khul": 1.2,
    "bhul": 1.5,
    "jankari": 1.5,
    "sawal": 1.5,
    "puchna": 1.5,
    "sujhav": 1.5,
    "kaam": 1.2,
    "subah": 1.2,
    "kal": 1.0,
    "aaj": 1.2,
    "yeh": 1.2,
    "kisi": 1.2,
    "bina": 1.2,
    "shaq": 1.5,
    "chahiye": 1.5,
    "dijiye": 1.5,
    "karein": 1.5,
    "maine": 1.5,
    "bheji": 1.5,
    "kuch": 1.2,
    "hoon": 1.5,
    "naya": 1.2,
    "baare": 1.5,
}

_BANGLISH_MARKERS: dict[str, float] = {
    "amar": 1.5,
    "ami": 1.5,
    "amader": 1.5,
    "tumi": 1.5,
    "apni": 1.5,
    "apnar": 1.5,
    "apnader": 1.5,
    "keno": 1.5,
    "kemon": 1.5,
    "kothay": 1.5,
    "kokhon": 1.5,
    "kivabe": 1.5,
    "kina": 1.5,
    "noi": 1.2,
    "ache": 1.5,
    "achhe": 1.5,
    "chilo": 1.5,
    "hobe": 1.5,
    "hocche": 1.5,
    "hochhe": 1.5,
    "hoccena": 1.5,
    "hoyeche": 1.5,
    "hoyechhe": 1.5,
    "hoyni": 1.5,
    "hoye": 1.5,
    "korchi": 1.5,
    "korbo": 1.5,
    "korechi": 1.5,
    "korechhe": 1.5,
    "korun": 1.5,
    "koro": 1.5,
    "korte": 1.5,
    "korche": 1.5,
    "korar": 1.5,
    "parchi": 1.5,
    "parchina": 1.5,
    "parbo": 1.5,
    "parben": 1.5,
    "parbena": 1.5,
    "pacchina": 1.5,
    "geche": 1.5,
    "gechhe": 1.5,
    "gechi": 1.5,
    "ebong": 1.5,
    "kintu": 1.5,
    "jonno": 1.5,
    "jonyo": 1.5,
    "theke": 1.5,
    "diye": 1.5,
    "diyeche": 1.5,
    "niye": 1.5,
    "niyeche": 1.5,
    "ekhon": 1.5,
    "ekhoni": 1.5,
    "taka": 1.5,
    "poisa": 1.5,
    "khub": 1.5,
    "taratari": 1.5,
    "sahajjo": 1.5,
    "somossa": 1.5,
    "somossya": 1.5,
    "bondho": 1.5,
    "cholche": 1.5,
    "cholchhe": 1.5,
    "bolun": 1.5,
    "dekho": 1.2,
    "dekhun": 1.5,
    "dekhlam": 1.5,
    "dekhben": 1.5,
    "dekhacche": 1.5,
    "lagbe": 1.5,
    "lage": 1.2,
    "nei": 1.2,
    "kono": 1.2,
    "kichu": 1.5,
    "shob": 1.2,
    "sob": 1.2,
    "katche": 1.5,
    "kete": 1.5,
    "bhule": 1.5,
    "khulche": 1.5,
    "tothyo": 1.5,
    "jante": 1.5,
    "proshno": 1.5,
    "ojana": 1.5,
    "ekta": 1.5,
    "choto": 1.5,
    "ektu": 1.5,
    "jacche": 1.5,
    "asche": 1.5,
    "eseche": 1.5,
    "somoy": 1.5,
    "sokal": 1.5,
    "notun": 1.5,
    "bhalo": 1.5,
    "byabohar": 1.5,
    "subidha": 1.5,
    "thake": 1.5,
    "chacchilam": 1.5,
    "soptah": 1.5,
    "goto": 1.0,
    "pathiyechilam": 1.5,
    "sothik": 1.5,
    "dewar": 1.5,
    "poro": 1.2,
    "chara": 1.2,
    "toiri": 1.5,
    "odbhut": 1.5,
    "mone": 1.2,
    "dam": 1.2,
    "somporke": 1.5,
    "motamot": 1.5,
    "poramorsho": 1.5,
    "ekdom": 1.5,
    "keu": 1.5,
    "ekjon": 1.5,
    "eta": 1.2,
    "korle": 1.5,
    "tobe": 1.5,
    "aro": 1.5,
    "dui": 1.2,
    "bar": 0.8,
}


@dataclass(frozen=True)
class LanguageDetectionResult:
    """Detected language and script/form for a support ticket."""

    language: str
    script: str


def _count_scripts(text: str) -> tuple[int, int]:
    """Return counts of (devanagari_chars, bengali_chars)."""
    devanagari = 0
    bengali = 0
    for ch in text:
        code = ord(ch)
        if 0x0900 <= code <= 0x097F:
            devanagari += 1
        elif 0x0980 <= code <= 0x09FF:
            bengali += 1
    return devanagari, bengali


def detect_language_and_script(text: str) -> LanguageDetectionResult:
    """Detect Hindi, Bangla, or English and its script/form.

    Native scripts (Devanagari, Bengali) take precedence over code-mixed Latin words.
    Latin-only text is checked against romanised Hindi/Bangla marker lexicons before
    falling back to English.
    """
    if not text or not text.strip():
        return LanguageDetectionResult(language="english", script="latin")

    devanagari_count, bengali_count = _count_scripts(text)
    if devanagari_count > 0 or bengali_count > 0:
        if devanagari_count >= bengali_count:
            return LanguageDetectionResult(language="hindi", script="devanagari")
        return LanguageDetectionResult(language="bangla", script="bengali")

    tokens = _WORD_RE.findall(text.lower())
    if not tokens:
        return LanguageDetectionResult(language="english", script="latin")

    hinglish_score = sum(_HINGLISH_MARKERS.get(tok, 0.0) for tok in tokens)
    banglish_score = sum(_BANGLISH_MARKERS.get(tok, 0.0) for tok in tokens)

    # Require enough romanised evidence so isolated names or typos in English stay English.
    min_threshold = 1.5 if len(tokens) <= 5 else 2.2
    best_score = max(hinglish_score, banglish_score)

    if best_score >= min_threshold:
        if hinglish_score > banglish_score:
            return LanguageDetectionResult(language="hindi", script="romanised")
        if banglish_score > hinglish_score:
            return LanguageDetectionResult(language="bangla", script="romanised")

    return LanguageDetectionResult(language="english", script="latin")
