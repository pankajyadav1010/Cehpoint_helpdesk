from dataclasses import dataclass
import re
from typing import Protocol


@dataclass(frozen=True)
class ClassificationResult:
    """Predicted ticket category, urgency level, and evidence-based confidences."""

    category: str
    urgency: str
    confidence: float
    category_confidence: float
    urgency_confidence: float
    is_critical_security: bool = False


class TicketClassifier(Protocol):
    """Interface allowing the baseline classifier to be swapped for an ML/LLM model."""

    def classify(self, subject: str, message: str) -> ClassificationResult: ...


# Strong security indicators across English, Hindi (Devanagari/Hinglish),
# and Bangla (Bengali/Banglish). Any clear match triggers high-priority security routing.
_CRITICAL_SECURITY_RULES: tuple[tuple[str, float], ...] = (
    ("hacked", 2.5),
    ("hack", 2.2),
    ("ransomware", 2.8),
    ("malware", 2.6),
    ("infected", 1.8),
    ("data breach", 2.8),
    ("breach", 2.4),
    ("compromised", 2.5),
    ("account takeover", 2.6),
    ("unauthorized", 2.2),
    ("unauthorized access", 2.6),
    ("unauthorized login", 2.6),
    ("stolen", 2.0),
    ("stolen credentials", 2.6),
    ("phishing", 2.2),
    ("suspicious login", 2.4),
    ("unknown login", 2.4),
    ("unknown device", 2.2),
    ("encrypted files", 2.4),
    ("fraud", 2.0),
    ("scam", 1.8),
    ("chori", 2.0),
    ("ojana login", 2.4),
    ("ojana device", 2.2),
    ("sondehojonok", 2.0),
    ("protarona", 2.0),
    ("हैक", 2.5),
    ("रैंसमवेयर", 2.8),
    ("रैनसमवेयर", 2.8),
    ("मैलवेयर", 2.6),
    ("अनधिकृत", 2.4),
    ("संदिग्ध लॉगिन", 2.4),
    ("अज्ञात लॉगिन", 2.4),
    ("संदिग्ध गतिविधि", 2.2),
    ("फ्रॉड", 2.0),
    ("चोरी", 2.0),
    ("धोखाधड़ी", 2.0),
    ("হ্যাক", 2.5),
    ("র‍্যানসমওয়্যার", 2.8),
    ("র্যানসমওয়্যার", 2.8),
    ("রেনসমওয়্যার", 2.8),
    ("ম্যালওয়্যার", 2.6),
    ("অননুমোদিত", 2.4),
    ("সন্দেহজনক লগইন", 2.4),
    ("অজানা লগইন", 2.4),
    ("অজানা ডিভাইস", 2.2),
    ("সন্দেহজনক কার্যকলাপ", 2.2),
    ("প্রতারণা", 2.0),
    ("চুরি", 2.0),
)

# (pattern, weight). ASCII patterns match on word boundaries; Indic patterns match substrings
# to handle inflectional suffixes and combining vowel marks cleanly.
_CATEGORY_RULES: dict[str, tuple[tuple[str, float], ...]] = {
    "security_incident": _CRITICAL_SECURITY_RULES
    + (
        ("security", 1.2),
        ("alert", 0.8),
        ("सुरक्षा", 1.2),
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
        ("account", 1.1),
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
        ("अकाउंट", 1.1),
        ("পাসওয়ার্ড", 2.0),
        ("লগইন", 1.8),
        ("লক", 1.8),
        ("আনলক", 1.8),
        ("ওটিপি", 1.6),
        ("ভেরিফিকেশন", 1.6),
        ("প্রোফাইল", 1.5),
        ("অ্যাকাউন্ট", 1.1),
    ),
    "other": (
        ("general question", 2.2),
        ("general inquiry", 2.2),
        ("feature suggestion", 2.2),
        ("feature request", 2.2),
        ("support hours", 2.0),
        ("partnership", 2.0),
        ("feedback", 1.8),
        ("suggestion", 1.8),
        ("pricing", 1.8),
        ("demo", 1.8),
        ("documentation", 1.8),
        ("onboarding", 1.6),
        ("hours", 1.3),
        ("inquiry", 1.6),
        ("enquiry", 1.6),
        ("question", 1.4),
        ("jankari", 1.6),
        ("sawal", 1.6),
        ("puchna", 1.6),
        ("sujhav", 1.8),
        ("tothyo", 1.6),
        ("proshno", 1.6),
        ("motamot", 1.8),
        ("poramorsho", 1.8),
        ("जानकारी", 1.6),
        ("सवाल", 1.6),
        ("पूछना", 1.6),
        ("सुझाव", 1.8),
        ("फीडबैक", 1.8),
        ("डेमो", 1.8),
        ("पूछताछ", 1.8),
        ("তথ্য", 1.6),
        ("প্রশ্ন", 1.6),
        ("মতামত", 1.8),
        ("পরামর্শ", 1.8),
        ("ডেমো", 1.8),
    ),
}

_HIGH_URGENCY_RULES: tuple[tuple[str, float], ...] = (
    ("urgent", 2.2),
    ("urgently", 2.2),
    ("immediately", 2.2),
    ("asap", 2.2),
    ("emergency", 2.4),
    ("critical", 2.2),
    ("outage", 2.2),
    ("crashes", 1.8),
    ("crash", 1.6),
    ("blocking", 1.8),
    ("locked out", 2.0),
    ("account locked", 2.0),
    ("double charged", 2.2),
    ("charged twice", 2.2),
    ("do baar", 2.0),
    ("dui bar", 2.0),
    ("turant", 2.2),
    ("ekhoni", 2.2),
    ("taratari", 2.0),
    ("jaldi", 1.8),
    ("ekdom kaj korche na", 2.0),
    ("तुरंत", 2.2),
    ("जल्दी", 1.8),
    ("जरूरी", 2.0),
    ("दो बार", 2.0),
    ("बार-बार क्रैश", 2.0),
    ("जरुरी", 2.0),
    ("জরুরি", 2.2),
    ("তাড়াতাড়ি", 2.0),
    ("এখনি", 2.2),
    ("দুইবার", 2.0),
)

_MEDIUM_URGENCY_RULES: tuple[tuple[str, float], ...] = (
    ("failed", 1.6),
    ("fail", 1.5),
    ("error", 1.5),
    ("not working", 1.6),
    ("issue", 1.3),
    ("problem", 1.3),
    ("unable", 1.4),
    ("refund", 1.4),
    ("invoice", 1.2),
    ("delay", 1.3),
    ("pending", 1.4),
    ("timeout", 1.5),
    ("reset", 1.4),
    ("hang", 1.4),
    ("dikkat", 1.4),
    ("samasya", 1.4),
    ("somossa", 1.4),
    ("parchina", 1.5),
    ("parchi na", 1.5),
    ("kaj korche na", 1.5),
    ("load nahi", 1.4),
    ("दिक्कत", 1.4),
    ("समस्या", 1.4),
    ("नहीं", 1.2),
    ("फेल", 1.5),
    ("সমস্যা", 1.4),
    ("কাজ করছে না", 1.5),
    ("ব্যর্থ", 1.5),
    ("পারছি না", 1.5),
)

_LOW_URGENCY_RULES: tuple[tuple[str, float], ...] = (
    ("question", 1.6),
    ("how to", 1.6),
    ("information", 1.5),
    ("feedback", 1.8),
    ("suggestion", 1.8),
    ("feature request", 1.8),
    ("demo", 1.6),
    ("pricing", 1.5),
    ("hours", 1.4),
    ("slow", 1.5),
    ("minor", 1.6),
    ("thoda", 1.5),
    ("choto", 1.6),
    ("update profile", 1.8),
    ("change email", 1.6),
    ("jankari", 1.6),
    ("sawal", 1.5),
    ("puchna", 1.5),
    ("sujhav", 1.8),
    ("tothyo", 1.6),
    ("proshno", 1.5),
    ("motamot", 1.8),
    ("poramorsho", 1.8),
    ("जानकारी", 1.6),
    ("सवाल", 1.5),
    ("पूछना", 1.5),
    ("सुझाव", 1.8),
    ("छोटे", 1.6),
    ("बदलना", 1.5),
    ("তথ্য", 1.6),
    ("প্রশ্ন", 1.5),
    ("মতামত", 1.8),
    ("পরামর্শ", 1.8),
    ("ছোট", 1.6),
    ("পরিবর্তন", 1.5),
    ("জানতে", 1.5),
)

_PRIORITY_ORDER = ("security_incident", "account", "billing", "technical", "other")


def _matches(pattern: str, text_lower: str) -> bool:
    """Match ASCII patterns on word boundaries and Indic patterns by substring."""
    if pattern.isascii():
        return re.search(rf"\b{re.escape(pattern)}\b", text_lower) is not None
    return pattern in text_lower


def _score_patterns(patterns: tuple[tuple[str, float], ...], text_lower: str) -> float:
    return sum(weight for pattern, weight in patterns if _matches(pattern, text_lower))


class BaselineClassifier:
    """Deterministic, security-first keyword/rule classifier."""

    def classify(self, subject: str, message: str) -> ClassificationResult:
        subject_lower = subject.lower()
        body_lower = message.lower()
        combined = f"{subject_lower}\n{body_lower}"

        critical_sec_score = _score_patterns(_CRITICAL_SECURITY_RULES, combined)
        critical_subject_bonus = 0.25 * _score_patterns(
            _CRITICAL_SECURITY_RULES, subject_lower
        )
        total_critical_sec = critical_sec_score + critical_subject_bonus

        if total_critical_sec >= 1.5:
            cat_conf = round(
                min(0.98, max(0.82, 0.55 + 0.43 * (total_critical_sec / (total_critical_sec + 1.0)))),
                2,
            )
            high_score = _score_patterns(_HIGH_URGENCY_RULES, combined) + total_critical_sec
            urg_conf = round(
                min(0.97, max(0.84, 0.55 + 0.42 * (high_score / (high_score + 1.0)))),
                2,
            )
            return ClassificationResult(
                category="security_incident",
                urgency="high",
                confidence=cat_conf,
                category_confidence=cat_conf,
                urgency_confidence=urg_conf,
                is_critical_security=True,
            )

        scores: dict[str, float] = {}
        for category, rules in _CATEGORY_RULES.items():
            body_score = _score_patterns(rules, combined)
            subject_bonus = 0.25 * _score_patterns(rules, subject_lower)
            scores[category] = body_score + subject_bonus

        max_score = max(scores.values())
        total_score = sum(scores.values())

        if max_score <= 0.0:
            category = "other"
            category_confidence = 0.38
        else:
            category = max(
                _PRIORITY_ORDER,
                key=lambda cat: (scores[cat], -_PRIORITY_ORDER.index(cat)),
            )
            strength = max_score / (max_score + 1.1)
            purity = max_score / total_score if total_score > 0 else 1.0
            raw_confidence = 0.52 * strength + 0.48 * purity
            category_confidence = round(min(0.96, max(0.35, raw_confidence)), 2)

        urgency, urgency_confidence = self._classify_urgency(category, combined)
        return ClassificationResult(
            category=category,
            urgency=urgency,
            confidence=category_confidence,
            category_confidence=category_confidence,
            urgency_confidence=urgency_confidence,
            is_critical_security=False,
        )

    def _classify_urgency(self, category: str, text_lower: str) -> tuple[str, float]:
        high_score = _score_patterns(_HIGH_URGENCY_RULES, text_lower)
        medium_score = _score_patterns(_MEDIUM_URGENCY_RULES, text_lower)
        low_score = _score_patterns(_LOW_URGENCY_RULES, text_lower)

        total = high_score + medium_score + low_score
        if total <= 0.0:
            if category == "security_incident":
                return "high", 0.72
            if category in {"billing", "technical", "account"}:
                return "medium", 0.55
            return "low", 0.55

        if high_score > 0.0 and high_score >= max(medium_score, low_score):
            winning, urgency = high_score, "high"
            # Adjacent medium terms (e.g. "invoice", "refund") often co-occur with
            # urgent escalations rather than contradicting them; weight low_score fully.
            effective_total = high_score + low_score + 0.25 * medium_score
        elif low_score > medium_score:
            winning, urgency = low_score, "low"
            effective_total = total
        elif medium_score > 0.0:
            winning, urgency = medium_score, "medium"
            effective_total = total
        else:
            winning, urgency = low_score, "low"
            effective_total = total

        strength = winning / (winning + 1.0)
        purity = winning / effective_total
        urg_conf = round(min(0.96, max(0.42, 0.52 * strength + 0.48 * purity)), 2)
        return urgency, urg_conf


_DEFAULT_CLASSIFIER = BaselineClassifier()


def classify_ticket(subject: str, message: str) -> ClassificationResult:
    """Classify a ticket using the default Day 2 baseline classifier."""
    return _DEFAULT_CLASSIFIER.classify(subject, message)
