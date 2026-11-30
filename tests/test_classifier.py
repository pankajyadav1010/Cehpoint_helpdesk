from app.services.classifier import classify_ticket


def test_classify_security_incident_high_urgency():
    result = classify_ticket(
        "Account hacked and ransomware alert",
        "Someone unauthorized logged in and encrypted shared files immediately!",
    )
    assert result.category == "security_incident"
    assert result.urgency == "high"
    assert 0.80 <= result.confidence <= 1.0


def test_classify_billing_multilingual():
    result = classify_ticket(
        "Double charge ho gaya",
        "Mere card se subscription ke liye do baar paise kat gaye hain, refund chahiye.",
    )
    assert result.category == "billing"
    assert result.urgency in {"medium", "high"}
    assert result.confidence >= 0.70


def test_classify_technical_bangla():
    result = classify_ticket(
        "সফটওয়্যার ক্র্যাশ করছে",
        "সকাল থেকে অ্যাপ কাজ করছে না এবং সার্ভার এরর ৫০০ দেখাচ্ছে।",
    )
    assert result.category == "technical"
    assert result.urgency == "medium"
    assert result.confidence >= 0.70


def test_classify_account_banglish():
    result = classify_ticket(
        "Account lock hoye geche",
        "Amar password bhule gechi ebong OTP verification hocche na.",
    )
    assert result.category == "account"
    assert result.confidence >= 0.70


def test_classify_other_low_urgency():
    result = classify_ticket(
        "General pricing question",
        "Could you share your weekend support hours and product demo documentation?",
    )
    assert result.category == "other"
    assert result.urgency == "low"


def test_unknown_ambiguous_text_produces_low_confidence():
    result = classify_ticket("Hello", "Please call me back regarding yesterday.")
    assert result.category == "other"
    assert result.confidence < 0.60


def test_conflicting_keywords_lower_confidence_than_clear_match():
    clear = classify_ticket(
        "Invoice refund required",
        "Payment failed on credit card billing receipt.",
    )
    mixed = classify_ticket(
        "Billing error",
        "Invoice payment issue and dashboard crash error.",
    )
    assert clear.confidence > mixed.confidence
