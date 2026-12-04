from app.services.language import detect_language_and_script


def test_detect_english_latin():
    result = detect_language_and_script(
        "Payment failed on checkout. Please resend my invoice for order 402."
    )
    assert result.language == "english"
    assert result.script == "latin"


def test_detect_hindi_devanagari_including_codemixed_terms():
    result = detect_language_and_script(
        "मेरा payment fail हो गया है और पैसे कट गए हैं।"
    )
    assert result.language == "hindi"
    assert result.script == "devanagari"


def test_detect_bangla_bengali_including_codemixed_terms():
    result = detect_language_and_script(
        "আমার account লক হয়ে গেছে, দয়া করে login করতে সাহায্য করুন।"
    )
    assert result.language == "bangla"
    assert result.script == "bengali"


def test_detect_hinglish_romanised():
    result = detect_language_and_script(
        "Mera password reset nahi ho raha hai, please jaldi madad karo."
    )
    assert result.language == "hindi"
    assert result.script == "romanised"


def test_detect_banglish_romanised():
    result = detect_language_and_script(
        "Amar card theke taka kete geche kintu invoice pacchina."
    )
    assert result.language == "bangla"
    assert result.script == "romanised"


def test_english_with_single_foreign_word_stays_english():
    result = detect_language_and_script(
        "Hello, my name is Meera and I cannot access the billing dashboard."
    )
    assert result.language == "english"
    assert result.script == "latin"


def test_ambiguous_or_symbol_only_input_falls_back_safely():
    empty_res = detect_language_and_script("   ")
    assert empty_res.language == "english"
    assert empty_res.script == "latin"

    num_res = detect_language_and_script("12345 ??? ---")
    assert num_res.language == "english"
    assert num_res.script == "latin"


def test_realistic_multisentence_hinglish_and_banglish():
    hinglish = detect_language_and_script(
        "Subah se app khul nahi raha hai. Maine do baar password reset bhi kiya par login nahi ho raha."
    )
    assert hinglish.language == "hindi"
    assert hinglish.script == "romanised"

    banglish = detect_language_and_script(
        "Sokal theke amar workspace khulche na ebong server error 500 dekhacche. Taratari ektu dekhben."
    )
    assert banglish.language == "bangla"
    assert banglish.script == "romanised"
