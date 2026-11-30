"""Generate a deterministic, realistic 600-ticket multilingual dataset.

Run from the project root:
    python -m scripts.generate_sample_data
"""

import json
from pathlib import Path
import random

OUTPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_tickets.json"

_NAMES = (
    ("Aarav Sharma", "aarav.sharma@example.com"),
    ("Priya Verma", "priya.verma@example.com"),
    ("Rohan Das", "rohan.das@example.com"),
    ("Ananya Chatterjee", "ananya.chatterjee@example.com"),
    ("Vikram Patel", "vikram.patel@example.com"),
    ("Neha Gupta", "neha.gupta@example.com"),
    ("Sajib Rahman", "sajib.rahman@example.com"),
    ("Tasnim Akter", "tasnim.akter@example.com"),
    ("Kabir Nair", "kabir.nair@example.com"),
    ("Meera Iyer", "meera.iyer@example.com"),
    ("Arjun Roy", "arjun.roy@example.com"),
    ("Farhana Islam", "farhana.islam@example.com"),
    ("Devendra Singh", "devendra.singh@example.com"),
    ("Moumita Sen", "moumita.sen@example.com"),
    ("Siddharth Joshi", "siddharth.joshi@example.com"),
    ("Nusrat Jahan", "nusrat.jahan@example.com"),
    ("Karan Malhotra", "karan.malhotra@example.com"),
    ("Pooja Kulkarni", "pooja.kulkarni@example.com"),
    ("Tanvir Ahmed", "tanvir.ahmed@example.com"),
    ("Ritika Bose", "ritika.bose@example.com"),
)

_PLANS = ("Starter", "Pro", "Business", "Team")
_PAYMENTS = ("UPI", "credit card", "debit card", "net banking")
_PAYMENTS_BN = ("bKash", "Nagad", "card", "bank transfer")
_DEVICES = ("Windows 11 Chrome", "Android app v3.4", "macOS Safari", "iOS app v3.2")

# Templates keyed by (language, script) -> category -> list of (urgency, subject_tpl, message_tpl)
_TEMPLATES: dict[tuple[str, str], dict[str, list[tuple[str, str, str]]]] = {
    ("english", "latin"): {
        "billing": [
            ("medium", "Payment failed during {plan} renewal", "Hi, my {payment} payment for the {plan} plan failed on invoice {ref}, but I still need to keep my workspace active."),
            ("high", "Double charged for subscription {ref}", "I was charged twice via {payment} for my {plan} subscription today. Please issue an urgent refund for the duplicate charge."),
            ("medium", "Incorrect GST details on invoice {ref}", "Could you update our billing company address and resend the PDF invoice for order {ref}?"),
            ("low", "Question about annual billing receipt {ref}", "Where can I download the tax receipt and billing history for our {plan} plan ({ref})?"),
        ],
        "technical": [
            ("high", "Dashboard crashes on {device}", "Every time I open the analytics report on {device}, the software crashes with server error 500. This is blocking our team."),
            ("medium", "CSV upload failing with timeout ({ref})", "When uploading customer records on {device}, the request hangs and shows a timeout error after 30 seconds."),
            ("medium", "Desktop sync not working after update", "Since yesterday's update on {device}, files are not syncing and the app stays stuck on loading."),
            ("low", "Slow response when exporting reports", "Exporting monthly logs on {device} feels noticeably slow today. Is there a known performance bug?"),
        ],
        "security_incident": [
            ("high", "Account hacked and password changed ({ref})", "Someone unauthorized logged into my account from an unknown device and changed my recovery email. Please freeze my account immediately!"),
            ("high", "Suspected ransomware alert on shared workspace", "Several encrypted files with strange extensions appeared right after a suspicious login. We need urgent security help."),
            ("high", "Phishing email and unauthorized API key created", "I noticed an unknown login alert and a new API token I never created under {ref}. Possible account compromise."),
            ("medium", "Suspicious login notification from unknown location", "I received a security alert for an unrecognized sign-in attempt on {device}. Please check if our account is safe."),
        ],
        "account": [
            ("high", "Account locked out before client demo", "My account was locked after too many OTP attempts and I cannot login. Please unlock my access urgently."),
            ("medium", "Password reset link not arriving", "I tried to reset my password for {ref} three times, but no reset email arrived in my inbox or spam folder."),
            ("medium", "Login issue with 2FA verification code", "My 2FA verification code keeps showing invalid when signing in on {device}. How do I recover access?"),
            ("low", "Update profile email address", "I want to change the primary email address and username associated with my profile {ref}."),
        ],
        "other": [
            ("low", "General question about team onboarding", "Hello, could you share documentation and pricing details for adding 15 new team seats?"),
            ("low", "Feature suggestion for dark mode", "We really like the product. Would you consider adding a dark mode option and scheduled exports in the future?"),
            ("low", "Support hours and demo inquiry", "What are your weekend support hours, and can we schedule a short product demo for our operations team?"),
            ("medium", "Clarification needed on partnership inquiry", "We submitted a partnership inquiry last week under reference {ref} and would like to know who to contact."),
        ],
    },
    ("hindi", "devanagari"): {
        "billing": [
            ("medium", "{plan} प्लान का पेमेंट फेल हो गया ({ref})", "नमस्ते, मेरा {payment} से {plan} सब्सक्रिप्शन का भुगतान फेल हो गया है, कृपया मदद करें।"),
            ("high", "दो बार पैसे कट गए - तुरंत रिफंड चाहिए", "मेरे खाते से इनवॉइस {ref} के लिए दो बार पैसे कट गए हैं। कृपया अतिरिक्त चार्ज का जल्दी रिफंड करें।"),
            ("medium", "इनवॉइस {ref} की रसीद डाउनलोड नहीं हो रही", "मुझे अपने {plan} बिल और टैक्स इनवॉइस {ref} की कॉपी चाहिए, पोर्टल पर रसीद नहीं दिख रही।"),
            ("low", "सब्सक्रिप्शन बिलिंग की जानकारी चाहिए", "क्या मैं अपना {plan} प्लान मासिक से वार्षिक बिलिंग में बदल सकता हूँ? कृपया जानकारी दें।"),
        ],
        "technical": [
            ("high", "{device} पर ऐप बार-बार क्रैश हो रहा है", "सुबह से {device} पर सॉफ्टवेयर खुल नहीं रहा और सर्वर एरर 500 दिखा रहा है। काम पूरी तरह रुक गया है।"),
            ("medium", "फाइल अपलोड करने में एरर आ रहा है ({ref})", "जब मैं {device} से रिपोर्ट अपलोड करता हूँ तो सिस्टम हैंग हो जाता है और काम नहीं कर रहा।"),
            ("medium", "डैशबोर्ड बहुत धीमा चल रहा है", "पिछले अपडेट के बाद {device} पर पेज लोड होने में बहुत समय लग रहा है और डेटा सिंक नहीं हो रहा।"),
            ("low", "सॉफ्टवेयर में छोटे बग की सूचना", "{device} पर सेटिंग्स सेव करते समय एक छोटा बग दिख रहा है, कृपया इसे अगली बार ठीक करें।"),
        ],
        "security_incident": [
            ("high", "मेरा अकाउंट हैक हो गया है ({ref})", "किसी अनजान व्यक्ति ने अनधिकृत लॉगिन करके मेरा पासवर्ड बदल दिया है। कृपया तुरंत सुरक्षा मदद करें!"),
            ("high", "रैंसमवेयर और संदिग्ध फाइलें दिख रही हैं", "हमारे शेयर किए गए फोल्डर में अजीब एन्क्रिप्टेड फाइलें मिली हैं। यह सुरक्षा घटना लग रही है, जल्दी जांच करें।"),
            ("high", "बिना अनुमति पैसे और डेटा चोरी का शक", "मेरे खाते में संदिग्ध गतिविधि और फ्रॉड अलर्ट आया है। किसी ने अनधिकृत डिवाइस से लॉगिन किया है।"),
            ("medium", "अज्ञात लॉगिन अलर्ट की जांच करें", "मुझे ईमेल पर संदिग्ध लॉगिन की चेतावनी मिली है ({ref})। कृपया बताएं कि क्या मेरा खाता सुरक्षित है।"),
        ],
        "account": [
            ("high", "मेरा खाता लॉक हो गया है, लॉगिन नहीं हो रहा", "गलत पासवर्ड के बाद मेरा अकाउंट लॉक हो गया है और मुझे तुरंत एक्सेस चाहिए। कृपया अनलॉक करें।"),
            ("medium", "पासवर्ड रीसेट और ओटीपी नहीं आ रहा", "मैं लॉगिन करने की कोशिश कर रहा हूँ लेकिन फोन पर ओटीपी और पासवर्ड रीसेट लिंक नहीं मिल रहा ({ref})।"),
            ("medium", "ईमेल वेरिफिकेशन पूरा नहीं हो रहा", "नया खाता बनाने के बाद वेरिफिकेशन लिंक काम नहीं कर रहा और प्रोफाइल लॉगिन अटका हुआ है।"),
            ("low", "प्रोफाइल में फोन नंबर बदलना है", "मुझे अपने खाते ({ref}) की प्रोफाइल में पंजीकृत मोबाइल नंबर अपडेट करना है, कृपया प्रक्रिया बताएं।"),
        ],
        "other": [
            ("low", "प्रोडक्ट डेमो और कीमत की जानकारी", "नमस्ते, हमें अपनी 10 लोगों की टीम के लिए डेमो और प्लान की कीमत के बारे में जानकारी चाहिए।"),
            ("low", "नए फीचर के लिए सुझाव", "आपकी सेवा अच्छी है, मेरा सुझाव है कि रिपोर्ट में हिंदी भाषा का विकल्प भी जोड़ा जाए।"),
            ("low", "सपोर्ट के समय के बारे में सवाल", "मुझे पूछना था कि शनिवार को आपकी कस्टमर सपोर्ट टीम किस समय उपलब्ध रहती है?"),
            ("medium", "सामान्य पूछताछ संदर्भ {ref}", "मैंने पिछले हफ्ते एक सवाल पूछा था ({ref}), कृपया उस पर अपडेट दे दें।"),
        ],
    },
    ("hindi", "romanised"): {
        "billing": [
            ("medium", "{plan} payment fail ho gaya hai ({ref})", "Mera {payment} se payment fail ho gaya hai lekin paise kat gaye hain. Please invoice {ref} check karein."),
            ("high", "Double charge ho gaya, jaldi refund chahiye", "Mere card se {plan} subscription ke liye do baar paise kat gaye hain. Turant refund kar dijiye."),
            ("medium", "Invoice {ref} aur bill receipt nahi mili", "Mujhe {plan} plan ka bill aur GST invoice {ref} abhi tak email par nahi mila hai."),
            ("low", "Subscription renewal ke baare mein jankari", "Kya mera {plan} plan auto renew hoga ya mujhe manual payment karna padega?"),
        ],
        "technical": [
            ("high", "App {device} par turant crash ho raha hai", "Subah se {device} par software khul nahi raha hai aur server error 500 aa raha hai. Bahut dikkat ho rahi hai."),
            ("medium", "File upload nahi ho raha ({ref})", "Main {device} se document upload karne ki koshish kar raha hoon par baar baar timeout error aa raha hai."),
            ("medium", "Dashboard kaam nahi kar raha hai", "Kal ke update ke baad {device} par reports load nahi ho rahi hain aur screen hang ho rahi hai."),
            ("low", "Software thoda slow chal raha hai", "Aaj {device} par search feature kaafi slow chal raha hai, kya koi server bug hai?"),
        ],
        "security_incident": [
            ("high", "Mera account hack ho gaya hai ({ref})", "Kisi aur ne unauthorized login karke mera password change kar diya hai. Please turant madad karein!"),
            ("high", "Suspicious ransomware file aur fraud alert", "Hamare workspace mein ajeeb encrypted files dikh rahi hain aur unknown device se login hua hai. Security check karein."),
            ("high", "Unauthorized transaction aur data chori ka shaq", "Mere account mein kisi ne scam kiya hai aur bina meri permission ke settings change ki hain ({ref})."),
            ("medium", "Unknown login alert aaya hai", "Mujhe abhi ek suspicious login email mila hai {device} se. Please confirm karein account safe hai ya nahi."),
        ],
        "account": [
            ("high", "Account lock ho gaya hai, login nahi ho raha", "Mera khata lock ho gaya hai aur mujhe abhi urgent client kaam ke liye login karna hai. Please unlock karein."),
            ("medium", "Password bhul gaya hoon, reset nahi ho raha", "Main apna password bhul gaya hoon aur reset link ya OTP mere email par nahi aa raha hai ({ref})."),
            ("medium", "2FA OTP verification fail ho raha hai", "Har baar login karte waqt OTP invalid dikha raha hai {device} par. Kya aap verify kar sakte hain?"),
            ("low", "Profile email update karna hai", "Mujhe apne account ({ref}) mein naya email address add karna hai, kaise karo?"),
        ],
        "other": [
            ("low", "Pricing aur demo ke liye jankari chahiye", "Hello, humein apni team ke liye {plan} plan aur demo ke baare mein jankari chahiye."),
            ("low", "Ek chota sa feedback aur sujhav", "Aapka portal kaafi accha hai, bas ek sujhav hai ki notification sound ka option bhi add karein."),
            ("low", "Support timing ke baare mein sawal", "Mujhe bas yeh puchna tha ki aapki support team Sunday ko kaam karti hai ya nahi?"),
            ("medium", "General sawal ticket {ref} ke baare mein", "Maine kuch din pehle ek general inquiry bheji thi ({ref}), kripya bataiye kya update hai."),
        ],
    },
    ("bangla", "bengali"): {
        "billing": [
            ("medium", "{plan} প্ল্যানের পেমেন্ট ব্যর্থ হয়েছে ({ref})", "আমার {payment} দিয়ে পেমেন্ট করার সময় সমস্যা হয়েছে এবং ইনভয়েস {ref} পেন্ডিং দেখাচ্ছে।"),
            ("high", "দুইবার টাকা কেটে নিয়েছে, জরুরি রিফান্ড চাই", "আজ আমার অ্যাকাউন্ট থেকে {plan} সাবস্ক্রিপশনের জন্য দুইবার টাকা কেটে নেওয়া হয়েছে। দয়া করে তাড়াতাড়ি রিফান্ড করুন।"),
            ("medium", "ইনভয়েস {ref} এর রসিদ পাচ্ছি না", "আমি আমার {plan} বিলের পিডিএফ ইনভয়েস এবং রসিদ ডাউনলোড করতে পারছি না।"),
            ("low", "সাবস্ক্রিপশন বিলিং সম্পর্কে জানতে চাই", "আমার {plan} প্ল্যানের পরবর্তী বিল কবে হবে এবং কীভাবে পেমেন্ট মেথড পরিবর্তন করব?"),
        ],
        "technical": [
            ("high", "{device} এ সফটওয়্যার ক্র্যাশ করছে", "সকাল থেকে {device} এ অ্যাপ খুলছে না এবং সার্ভার এরর ৫০০ দেখাচ্ছে। আমাদের জরুরি কাজ বন্ধ হয়ে আছে।"),
            ("medium", "ফাইল আপলোড হচ্ছে না ({ref})", "{device} থেকে রিপোর্ট আপলোড করার সময় সিস্টেম হ্যাং হয়ে যাচ্ছে এবং কাজ করছে না।"),
            ("medium", "ড্যাশবোর্ড খুব ধীর গতিতে চলছে", "গতকালের আপডেটের পর {device} এ পেজ লোড হতে অনেক সময় লাগছে এবং ডেটা সিঙ্ক হচ্ছে না।"),
            ("low", "ছোট একটি বাগ রিপোর্ট", "{device} এ প্রোফাইল সেটিংস সেভ করার সময় একটি ছোট এরর মেসেজ দেখাচ্ছে।"),
        ],
        "security_incident": [
            ("high", "আমার অ্যাকাউন্ট হ্যাক হয়েছে ({ref})", "কোনো অজানা ডিভাইস থেকে অননুমোদিত লগইন করে আমার পাসওয়ার্ড পরিবর্তন করা হয়েছে। এখনি সাহায্য করুন!"),
            ("high", "র‍্যানসমওয়্যার এবং সন্দেহজনক ফাইলের সতর্কতা", "আমাদের শেয়ার্ড ড্রাইভে অদ্ভুত এনক্রিপ্টেড ফাইল দেখা যাচ্ছে। এটি নিরাপত্তা ঝুঁকি, তাড়াতাড়ি দেখুন।"),
            ("high", "প্রতারণা ও চুরির সন্দেহ ({ref})", "আমার অনুমতি ছাড়া অ্যাকাউন্ট থেকে নতুন এপিআই কী তৈরি হয়েছে এবং সন্দেহজনক কার্যকলাপ দেখা যাচ্ছে।"),
            ("medium", "অজানা লগইন অ্যালার্ট পেয়েছি", "{device} থেকে একটি সন্দেহজনক লগইন সতর্কতা এসেছে। আমার অ্যাকাউন্ট নিরাপদ আছে কিনা পরীক্ষা করুন।"),
        ],
        "account": [
            ("high", "অ্যাকাউন্ট লক হয়ে গেছে, লগইন করতে পারছি না", "কয়েকবার ভুল পাসওয়ার্ড দেওয়ার পর আমার অ্যাকাউন্ট লক হয়ে গেছে। জরুরি ভিত্তিতে আনলক করে দিন।"),
            ("medium", "পাসওয়ার্ড রিসেট এবং ওটিপি আসছে না", "আমি পাসওয়ার্ড ভুলে গেছি, কিন্তু রিসেট লিংক বা ওটিপি আমার ইমেইলে আসছে না ({ref})।"),
            ("medium", "ইমেইল ভেরিফিকেশন সম্পন্ন হচ্ছে না", "নতুন অ্যাকাউন্ট খোলার পর ভেরিফিকেশন কোড কাজ করছে না এবং সাইন ইন করা যাচ্ছে না।"),
            ("low", "প্রোফাইলের নাম ও ইমেইল পরিবর্তন করতে চাই", "আমি আমার অ্যাকাউন্ট ({ref}) এর প্রোফাইল তথ্য আপডেট করতে চাই, কীভাবে করব?"),
        ],
        "other": [
            ("low", "প্ল্যান ও ডেমো সম্পর্কে তথ্য প্রয়োজন", "নমস্কার, আমাদের ১২ জনের টিমের জন্য প্রাইসিং এবং প্রোডাক্ট ডেমো সম্পর্কে জানতে চাই।"),
            ("low", "নতুন ফিচারের জন্য পরামর্শ", "আপনাদের সফটওয়্যার ব্যবহার করে ভালো লাগছে। রিপোর্টে বাংলা সাপোর্ট যোগ করলে আরও ভালো হবে।"),
            ("low", "সাপোর্ট সময়সূচী নিয়ে প্রশ্ন", "আপনাদের কাস্টমার সাপোর্ট টিম সপ্তাহে কোন কোন দিন এবং কখন খোলা থাকে?"),
            ("medium", "সাধারণ প্রশ্ন রেফারেন্স {ref}", "গত সপ্তাহে পাঠানো আমার সাধারণ প্রশ্নটি ({ref}) সম্পর্কে কোনো আপডেট আছে কি?"),
        ],
    },
    ("bangla", "romanised"): {
        "billing": [
            ("medium", "{plan} payment problem hocche ({ref})", "Amar {payment} diye {plan} plan er payment fail hoyeche kintu taka kete geche. Invoice {ref} check korun."),
            ("high", "Dui bar taka katche, taratari refund lagbe", "Aj amar card theke {plan} subscription er jonno dui bar taka kete niyeche. Ekhoni refund din."),
            ("medium", "Invoice {ref} ebong bill receipt pacchina", "Ami {plan} plan er bill ebong tax invoice {ref} download korte parchina."),
            ("low", "Subscription renewal niye kichu jante chai", "Amar {plan} plan ki auto renew hobe naki notun kore payment korte hobe?"),
        ],
        "technical": [
            ("high", "{device} e software ekdom kaj korche na", "Sokal theke {device} e app khulche na ebong server error 500 dekhacche. Kaj bondho hoye ache."),
            ("medium", "File upload hocche na ({ref})", "Ami {device} theke file upload korchi kintu bar bar timeout error asche."),
            ("medium", "Dashboard khub slow cholche", "Notun update er por {device} e page load hocche na ebong screen hang hoye jacche."),
            ("low", "Choto ekta bug dekhlam", "{device} e settings save korar somoy ekta choto error dekha jacche, ektu dekhben."),
        ],
        "security_incident": [
            ("high", "Amar account hack hoyeche ({ref})", "Keu ekjon ojana device theke unauthorized login kore amar password change kore diyeche. Ekhoni sahajjo korun!"),
            ("high", "Ransomware ebong sondehojonok file alert", "Amader shared folder e odbhut encrypted file dekha jacche. Eta security issue, taratari check korun."),
            ("high", "Protarona ebong data chori hoyeche bole mone hocche", "Amar permission chara account e notun API key toiri hoyeche ({ref}). Khub urgent security check lagbe."),
            ("medium", "Ojana login alert eseche", "{device} theke ekta suspicious login email eseche. Amar account safe ache kina bolun."),
        ],
        "account": [
            ("high", "Account lock hoye geche, login korte parchina", "Bhul OTP dewar por amar account lock hoye geche. Urgent kajer jonno ekhoni unlock kore din."),
            ("medium", "Password bhule gechi, reset hocche na", "Ami amar password bhule gechi kintu reset email ba OTP amar phone e asche na ({ref})."),
            ("medium", "Login ebong 2FA verification somossa", "Sothik code dewar poro {device} e verification fail dekhacche ebong sign in hocche na."),
            ("low", "Profile er email change korte chai", "Amar account ({ref}) er profile e notun email address add korte chai, kivabe korbo?"),
        ],
        "other": [
            ("low", "Pricing ebong demo niye tothyo lagbe", "Hello, amader team er jonno {plan} plan er dam ebong demo somoy somporke jante chai."),
            ("low", "Ekta motamot ebong poramorsho", "Apnader service khub bhalo, tobe dark mode add korle byabohar korte aro subidha hobe."),
            ("low", "Support somoy niye proshno", "Ami jante chacchilam apnader support team Friday ebong Saturday te khola thake kina?"),
            ("medium", "General proshno reference {ref}", "Goto soptah e ami ekta general proshno pathiyechilam ({ref}), ektu update bolun."),
        ],
    },
}


def generate_tickets() -> list[dict[str, str]]:
    """Build exactly 600 deterministic, realistic labelled tickets."""
    rng = random.Random(2026)
    records: list[dict[str, str]] = []
    idx = 1

    for (language, script), categories in _TEMPLATES.items():
        payment_choices = _PAYMENTS_BN if language == "bangla" else _PAYMENTS
        for category, templates in categories.items():
            # 5 language-scripts * 5 categories * 24 tickets = 600 total tickets.
            for repeat in range(24):
                urgency, subj_tpl, msg_tpl = templates[repeat % len(templates)]
                name, email = _NAMES[(idx + repeat) % len(_NAMES)]
                plan = _PLANS[(idx + repeat) % len(_PLANS)]
                payment = payment_choices[(idx + repeat) % len(payment_choices)]
                device = _DEVICES[(idx + repeat) % len(_DEVICES)]
                ref = f"INV-{1000 + idx}"

                subject = subj_tpl.format(
                    plan=plan, payment=payment, device=device, ref=ref
                )
                message = msg_tpl.format(
                    plan=plan, payment=payment, device=device, ref=ref
                )
                records.append(
                    {
                        "customer_name": name,
                        "customer_email": email,
                        "subject": subject,
                        "message": message,
                        "language": language,
                        "script": script,
                        "category": category,
                        "urgency": urgency,
                    }
                )
                idx += 1

    rng.shuffle(records)
    return records


def main() -> None:
    tickets = generate_tickets()
    assert len(tickets) == 600, f"Expected 600 tickets, got {len(tickets)}"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(tickets, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(tickets)} deterministic sample tickets to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
