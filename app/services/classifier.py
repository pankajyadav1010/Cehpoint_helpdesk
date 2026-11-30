from dataclasses import dataclass
import re
from typing import Protocol


@dataclass(frozen=True)
class ClassificationResult:
    """Predicted ticket category, urgency level, and confidence score."""

    category: str
    urgency: str
    confidence: float


class TicketClassifier(Protocol):
    """Interface allowing the baseline classifier to be swapped for an ML/LLM model."""

    def classify(self, subject: str, message: str) -> ClassificationResult: ...


# (pattern, weight). ASCII patterns match on word boundaries; Indic patterns match substrings
# to handle inflectional suffixes and combining vowel marks cleanly.
_CATEGORY_RULES: dict[str, tuple[tuple[str, float], ...]] = {
    "security_incident": (
        ("hacked", 2.2),
        ("hack", 2.0),
        ("ransomware", 2.5),
        ("breach", 2.2),
        ("unauthorized", 2.0),
        ("phishing", 2.0),
        ("malware", 2.0),
        ("compromised", 2.0),
        ("stolen", 1.8),
        ("scam", 1.6),
        ("fraud", 1.8),
        ("suspicious", 1.5),
        ("unknown device", 1.8),
        ("unknown login", 1.8),
        ("chori", 1.8),
        ("ojana", 1.4),
        ("protarona", 1.8),
        ("sondehojonok", 1.6),
        ("security", 1.2),
        ("alert", 1.0),
        ("हैक", 2.2),
        ("रैंसमवेयर", 2.5),
        ("फ्रॉड", 1.8),
        ("चोरी", 1.8),
        ("संदिग्ध", 1.6),
        ("अनधिकृत", 2.0),
        ("सुरक्षा", 1.2),
        ("হ্যাক", 2.2),
        ("র‍্যানসমওয়্যার", 2.5),
        ("প্রতারণা", 1.8),
        ("চুরি", 1.8),
        ("সন্দেহজনক", 1.6),
        ("অননুমোদিত", 2.0),
        ("অজানা", 1.4),
        ("নিরাপত্তা", 1.2),
    ),
    "billing": (
        ("invoice", 2.0),
        ("refund", 2.0),
        ("payment", 1.8),
        ("billing", 2.0),
        ("bill", 1.5),
        ("subscription", 1.8),
        ("double charged", 2.2),
        ("charged twice", 2.2),
        ("overcharged", 2.0),
        ("deducted", 1.8),
        ("transaction", 1.6),
        ("receipt", 1.8),
        ("credit card", 1.8),
        ("debit card", 1.8),
        ("upi", 1.6),
        ("bkash", 1.8),
        ("nagad", 1.8),
        ("paise", 1.5),
        ("paisa", 1.5),
        ("taka", 1.5),
        ("katche", 1.5),
        ("kete", 1.5),
        ("charge", 1.2),
        ("renewal", 1.5),
        ("renew", 1.4),
        ("plan", 1.0),
        ("भुगतान", 2.0),
        ("रिफंड", 2.0),
        ("इनवॉइस", 2.0),
        ("बिल", 1.6),
        ("पेमेंट", 1.8),
        ("पैसे", 1.5),
        ("पैसा", 1.5),
        ("सब्सक्रिप्शन", 1.8),
        ("रसीद", 1.8),
        ("चार्ज", 1.4),
        ("পেমেন্ট", 1.8),
        ("রিফান্ড", 2.0),
        ("ইনভয়েস", 2.0),
        ("বিল", 1.6),
        ("টাকা", 1.5),
        ("সাবস্ক্রিপশন", 1.8),
        ("লেনদেন", 1.8),
        ("রসিদ", 1.8),
        ("চার্জ", 1.4),
    ),
    "technical": (
        ("error", 1.8),
        ("crash", 2.0),
        ("crashes", 2.0),
        ("crashed", 2.0),
        ("not working", 2.0),
        ("bug", 1.8),
        ("timeout", 1.8),
        ("freeze", 1.8),
        ("hang", 1.6),
        ("slow", 1.4),
        ("upload", 1.5),
        ("server", 1.6),
        ("api", 1.6),
        ("500", 1.6),
        ("502", 1.6),
        ("504", 1.6),
        ("broken", 1.6),
        ("sync", 1.4),
        ("software", 1.4),
        ("dashboard", 1.3),
        ("chal nahi", 1.8),
        ("kaam nahi", 1.8),
        ("khul nahi", 1.6),
        ("kaj korche na", 2.0),
        ("kaj kore na", 2.0),
        ("khulche na", 1.6),
        ("load hocche na", 1.8),
        ("एरर", 1.8),
        ("क्रैश", 2.0),
        ("बग", 1.8),
        ("काम नहीं", 1.8),
        ("चल नहीं", 1.8),
        ("सर्वर", 1.6),
        ("अपलोड", 1.5),
        ("धीमा", 1.4),
        ("खुल नहीं", 1.6),
        ("এরর", 1.8),
        ("ক্র্যাশ", 2.0),
        ("বাগ", 1.8),
        ("কাজ করছে না", 2.0),
        ("সার্ভার", 1.6),
        ("আপলোড", 1.5),
        ("ধীর", 1.4),
        ("খুলছে না", 1.6),
    ),
    "account": (
        ("password", 2.0),
        ("login", 1.8),
        ("sign in", 1.8),
        ("account locked", 2.2),
        ("locked out", 2.2),
        ("unlock", 1.8),
        ("otp", 1.6),
        ("2fa", 1.8),
        ("verification", 1.6),
        ("verify", 1.5),
        ("profile", 1.5),
        ("username", 1.6),
        ("deactivate", 1.6),
        ("reset", 1.4),
        ("account", 1.2),
        ("khata", 1.3),
        ("bhul gaya", 1.5),
        ("bhule gechi", 1.5),
        ("पासवर्ड", 2.0),
        ("लॉगिन", 1.8),
        ("लॉक", 1.8),
        ("अनलॉक", 1.8),
        ("ओटीपी", 1.6),
        ("वेरिफिकेशन", 1.6),
        ("प्रोफाइल", 1.5),
        ("खाता", 1.3),
        ("अकाउंट", 1.2),
        ("পাসওয়ার্ড", 2.0),
        ("লগইন", 1.8),
        ("লক", 1.8),
        ("আনলক", 1.8),
        ("ওটিপি", 1.6),
        ("ভেরিফিকেশন", 1.6),
        ("প্রোফাইল", 1.5),
        ("অ্যাকাউন্ট", 1.2),
    ),
}

_OTHER_MARKERS: tuple[str, ...] = (
    "question",
    "inquiry",
    "enquiry",
    "feedback",
    "suggestion",
    "feature request",
    "pricing",
    "demo",
    "hours",
    "partnership",
    "documentation",
    "general",
    "jankari",
    "sawal",
    "puchna",
    "sujhav",
    "tothyo",
    "proshno",
    "jante",
    "motamot",
    "poramorsho",
    "जानकारी",
    "सवाल",
    "पूछना",
    "सुझाव",
    "फीडबैक",
    "डेमो",
    "তথ্য",
    "প্রশ্ন",
    "জানতে",
    "মতামত",
    "পরামর্শ",
    "ডেমো",
)

_HIGH_URGENCY_MARKERS: tuple[str, ...] = (
    "urgent",
    "immediately",
    "asap",
    "emergency",
    "critical",
    "hacked",
    "hack",
    "ransomware",
    "breach",
    "unauthorized",
    "compromised",
    "stolen",
    "fraud",
    "outage",
    "down",
    "locked out",
    "account locked",
    "double charged",
    "charged twice",
    "turant",
    "ekhoni",
    "taratari",
    "jaldi",
    "chori",
    "तुरंत",
    "जल्दी",
    "जरूरी",
    "हैक",
    "रैंसमवेयर",
    "फ्रॉड",
    "চুরি",
    "জরুরি",
    "তাড়াতাড়ি",
    "এখনি",
    "হ্যাক",
    "র‍্যানসমওয়্যার",
    "প্রতারণা",
)

_MEDIUM_URGENCY_MARKERS: tuple[str, ...] = (
    "failed",
    "error",
    "not working",
    "issue",
    "problem",
    "unable",
    "refund",
    "invoice",
    "delay",
    "pending",
    "crash",
    "reset",
    "dikkat",
    "samasya",
    "somossa",
    "parchina",
    "kaj korche na",
    "दिक्कत",
    "समस्या",
    "नहीं",
    "সমস্যা",
    "কাজ করছে না",
)

_LOW_URGENCY_MARKERS: tuple[str, ...] = (
    "question",
    "how to",
    "information",
    "feedback",
    "suggestion",
    "feature request",
    "demo",
    "pricing",
    "hours",
    "jankari",
    "sawal",
    "puchna",
    "sujhav",
    "tothyo",
    "proshno",
    "jante",
    "जानकारी",
    "सवाल",
    "पूछना",
    "सुझाव",
    "তথ্য",
    "প্রশ্ন",
    "জানতে",
    "মতামত",
)

_TIE_PRIORITY = ("security_incident", "account", "billing", "technical")


def _matches(pattern: str, text_lower: str) -> bool:
    """Match ASCII patterns on word boundaries and Indic patterns by substring."""
    if pattern.isascii():
        return re.search(rf"\b{re.escape(pattern)}\b", text_lower) is not None
    return pattern in text_lower


def _score_patterns(patterns: tuple[tuple[str, float], ...], text_lower: str) -> float:
    return sum(weight for pattern, weight in patterns if _matches(pattern, text_lower))


class BaselineClassifier:
    """Deterministic keyword-and-rule classifier for Day 1 baseline routing."""

    def classify(self, subject: str, message: str) -> ClassificationResult:
        subject_lower = subject.lower()
        body_lower = message.lower()
        combined = f"{subject_lower}\n{body_lower}"

        scores: dict[str, float] = {}
        for category, rules in _CATEGORY_RULES.items():
            body_score = _score_patterns(rules, combined)
            # Matches in the subject line carry modest extra signal.
            subject_bonus = 0.25 * _score_patterns(rules, subject_lower)
            scores[category] = body_score + subject_bonus

        max_score = max(scores.values())
        total_score = sum(scores.values())

        if max_score <= 0.0:
            other_hits = sum(1 for marker in _OTHER_MARKERS if _matches(marker, combined))
            category = "other"
            confidence = round(min(0.75, 0.52 + 0.08 * other_hits), 2) if other_hits > 0 else 0.40
        else:
            # Deterministic tie-break using security-first priority order.
            category = max(
                _TIE_PRIORITY,
                key=lambda cat: (scores[cat], -_TIE_PRIORITY.index(cat)),
            )
            strength = max_score / (max_score + 1.2)
            purity = max_score / total_score if total_score > 0 else 1.0
            raw_confidence = 0.55 * strength + 0.45 * purity
            confidence = round(min(0.96, max(0.35, raw_confidence)), 2)

        urgency = self._classify_urgency(category, combined)
        return ClassificationResult(
            category=category,
            urgency=urgency,
            confidence=confidence,
        )

    def _classify_urgency(self, category: str, text_lower: str) -> str:
        high_hits = sum(1 for m in _HIGH_URGENCY_MARKERS if _matches(m, text_lower))
        medium_hits = sum(1 for m in _MEDIUM_URGENCY_MARKERS if _matches(m, text_lower))
        low_hits = sum(1 for m in _LOW_URGENCY_MARKERS if _matches(m, text_lower))

        if high_hits > 0:
            return "high"
        if category == "security_incident":
            return "high"
        if low_hits > medium_hits and category == "other":
            return "low"
        if medium_hits > 0 or category in {"billing", "technical", "account"}:
            if low_hits >= 2 and medium_hits == 0:
                return "low"
            return "medium"
        return "low"


_DEFAULT_CLASSIFIER = BaselineClassifier()


def classify_ticket(subject: str, message: str) -> ClassificationResult:
    """Classify a ticket using the default Day 1 baseline classifier."""
    return _DEFAULT_CLASSIFIER.classify(subject, message)
