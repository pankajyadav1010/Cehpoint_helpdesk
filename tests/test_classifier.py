from app.services.classifier import classify_ticket
from app.services.language import detect_language_and_script


def test_english_billing():
    result = classify_ticket(
        "Payment failed",
        "My payment failed but the amount was deducted from my credit card.",
    )
    assert result.category == "billing"
    assert result.category_confidence >= 0.70


def test_english_technical():
    result = classify_ticket(
        "Server error 500 on dashboard",
        "The software crashes every time I upload a CSV file.",
    )
    assert result.category == "technical"
    assert result.category_confidence >= 0.70


def test_english_account():
    result = classify_ticket(
        "Account locked out",
        "I forgot my password and cannot login to verify my 2FA OTP.",
    )
    assert result.category == "account"
    assert result.category_confidence >= 0.70


def test_english_security_and_ransomware():
    hacked = classify_ticket(
        "Account hacked",
        "Unauthorized login detected and my credentials were stolen.",
    )
    assert hacked.category == "security_incident"
    assert hacked.urgency == "high"
    assert hacked.is_critical_security is True
    assert hacked.category_confidence >= 0.80

    ransomware = classify_ticket(
        "Urgent help",
        "Ransomware has infected my computer and encrypted files.",
    )
    assert ransomware.category == "security_incident"
    assert ransomware.urgency == "high"
    assert ransomware.is_critical_security is True


def test_hindi_devanagari_account():
    text = "मेरा अकाउंट लॉक हो गया है।"
    lang = detect_language_and_script(text)
    cls = classify_ticket(text, text)
    assert lang.language == "hindi"
    assert lang.script == "devanagari"
    assert cls.category == "account"


def test_hinglish_security_takes_precedence_over_account_and_billing():
    text = "Mera account hack ho gaya hai aur kisi ne password aur payment card change kar diya."
    lang = detect_language_and_script(text)
    cls = classify_ticket("Account alert", text)
    assert lang.language == "hindi"
    assert lang.script == "romanised"
    assert cls.category == "security_incident"
    assert cls.urgency == "high"
    assert cls.is_critical_security is True


def test_bangla_bengali_account():
    text = "আমার অ্যাকাউন্টে লগইন করতে পারছি না।"
    lang = detect_language_and_script(text)
    cls = classify_ticket(text, text)
    assert lang.language == "bangla"
    assert lang.script == "bengali"
    assert cls.category == "account"


def test_banglish_account_and_security():
    acc_text = "Amar account e login korte parchi na."
    acc_lang = detect_language_and_script(acc_text)
    acc_cls = classify_ticket(acc_text, acc_text)
    assert acc_lang.language == "bangla"
    assert acc_lang.script == "romanised"
    assert acc_cls.category == "account"

    sec_text = "Amar account hack hoyeche, ojana device theke login hoyeche."
    sec_lang = detect_language_and_script(sec_text)
    sec_cls = classify_ticket("Urgent", sec_text)
    assert sec_lang.language == "bangla"
    assert sec_lang.script == "romanised"
    assert sec_cls.category == "security_incident"
    assert sec_cls.urgency == "high"
    assert sec_cls.is_critical_security is True


def test_unknown_and_ambiguous_messages_produce_low_confidence():
    unknown = classify_ticket("Hello", "Please call me back regarding yesterday.")
    assert unknown.category == "other"
    assert unknown.confidence < 0.60
    assert unknown.category_confidence < 0.60

    ambiguous = classify_ticket(
        "Issue",
        "Invoice bill and server error password reset.",
    )
    assert ambiguous.confidence < 0.60


def test_separate_category_and_urgency_confidence_reflect_evidence():
    clear = classify_ticket(
        "Urgent double charged invoice refund",
        "I was charged twice on my credit card payment, please refund immediately.",
    )
    weak = classify_ticket(
        "Order follow up",
        "There was an issue with my invoice.",
    )
    assert clear.category == "billing"
    assert clear.urgency == "high"
    assert clear.category_confidence > weak.category_confidence
    assert clear.urgency_confidence > weak.urgency_confidence


def test_multilingual_security_and_ransomware_detection():
    samples = (
        ("Help", "My account has been hacked.", "english", "latin"),
        ("Computer locked", "Ransomware has infected my computer.", "english", "latin"),
        ("मदद चाहिए", "मेरा अकाउंट हैक हो गया है।", "hindi", "devanagari"),
        (
            "कंप्यूटर लॉक",
            "रैनसमवेयर ने मेरे कंप्यूटर को इन्फेक्ट कर दिया है।",
            "hindi",
            "devanagari",
        ),
        ("Account alert", "Mera account hack ho gaya hai.", "hindi", "romanised"),
        (
            "Virus alert",
            "Ransomware ne mere computer ko lock kar diya hai.",
            "hindi",
            "romanised",
        ),
        ("সাহায্য", "আমার অ্যাকাউন্ট হ্যাক হয়ে গেছে।", "bangla", "bengali"),
        (
            "কম্পিউটার সমস্যা",
            "র‍্যানসমওয়্যার আমার কম্পিউটারে ঢুকেছে এবং ফাইল লক করেছে।",
            "bangla",
            "bengali",
        ),
        ("Urgent", "Amar account hack hoye geche.", "bangla", "romanised"),
        (
            "Urgent somossa",
            "Ransomware amar computer infect koreche ebong sob file lock hoye geche.",
            "bangla",
            "romanised",
        ),
    )
    for subject, message, expected_lang, expected_script in samples:
        lang = detect_language_and_script(f"{subject} {message}")
        cls = classify_ticket(subject, message)
        assert lang.language == expected_lang
        assert lang.script == expected_script
        assert cls.category == "security_incident"
        assert cls.urgency == "high"
        assert cls.is_critical_security is True
