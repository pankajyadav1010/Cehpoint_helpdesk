"""Deterministically expand data/sample_tickets.json from 600 to 1000 tickets.

Preserves the original 600 baseline tickets untouched and appends exactly
400 new Bangla-focused tickets:
  - 200 Bengali-script Bangla tickets (language="bangla", script="bengali")
  - 200 Romanised Banglish tickets (language="bangla", script="romanised")

Run from the project root:
    python -m scripts.generate_bangla_extension
"""

import json
from pathlib import Path
import random
import re

from scripts.generate_sample_data import generate_tickets as generate_base_600

DATASET_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_tickets.json"

_VALID_CATEGORIES = ("billing", "technical", "security_incident", "account", "other")
_VALID_URGENCIES = ("low", "medium", "high")
_TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")
_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

_BANGLA_CUSTOMERS = (
    ("Arif Hossain", "arif.hossain@example.com"),
    ("Nadia Islam", "nadia.islam@example.com"),
    ("Mahmudul Hasan", "mahmudul.hasan@example.com"),
    ("Sharmeen Akter", "sharmeen.akter@example.com"),
    ("Subhajit Chatterjee", "subhajit.chatterjee@example.com"),
    ("Rupsa Banerjee", "rupsa.banerjee@example.com"),
    ("Imran Chowdhury", "imran.chowdhury@example.com"),
    ("Tania Sultana", "tania.sultana@example.com"),
    ("Debashis Roy", "debashis.roy@example.com"),
    ("Sadia Afrin", "sadia.afrin@example.com"),
    ("Anirban Ghosh", "anirban.ghosh@example.com"),
    ("Sumaiya Karim", "sumaiya.karim@example.com"),
    ("Mehedi Hasan", "mehedi.hasan@example.com"),
    ("Poulomi Sen", "poulomi.sen@example.com"),
    ("Rakibul Islam", "rakibul.islam@example.com"),
    ("Fariha Tabassum", "fariha.tabassum@example.com"),
)

_VARIATIONS_BN = (
    {
        "method": "বিকাশ",
        "amount": "১,৪৯৯ টাকা",
        "device": "Windows ল্যাপটপ",
        "time": "সকাল ১০টার দিকে",
        "org": "পদ্মা টেক",
        "plan": "স্টার্টার",
        "tag": "রেফারেন্স #BN-401",
    },
    {
        "method": "নগদ",
        "amount": "২,৯৯০ টাকা",
        "device": "Android ফোন",
        "time": "দুপুর ২টোর সময়",
        "org": "সুরমা ডিজিটাল",
        "plan": "প্রো",
        "tag": "রেফারেন্স #BN-402",
    },
    {
        "method": "ডেবিট কার্ড",
        "amount": "৪,৫০০ টাকা",
        "device": "MacBook ব্রাউজার",
        "time": "গতকাল সন্ধ্যায়",
        "org": "মেঘনা কমার্স",
        "plan": "বিজনেস",
        "tag": "রেফারেন্স #BN-403",
    },
    {
        "method": "রকেট",
        "amount": "৯৯৯ টাকা",
        "device": "অফিস ডেস্কটপ",
        "time": "কিছুক্ষণ আগে",
        "org": "যমুনা সিস্টেমস",
        "plan": "টিম",
        "tag": "রেফারেন্স #BN-404",
    },
)

_VARIATIONS_BL = (
    {
        "method": "bKash",
        "amount": "1499 taka",
        "device": "Windows laptop",
        "time": "sokal 10tar dike",
        "org": "Padma Tech",
        "plan": "Starter",
        "tag": "ref #BL-401",
    },
    {
        "method": "Nagad",
        "amount": "2990 taka",
        "device": "Android phone",
        "time": "dupur 2tor somoy",
        "org": "Surma Digital",
        "plan": "Pro",
        "tag": "ref #BL-402",
    },
    {
        "method": "debit card",
        "amount": "4500 taka",
        "device": "MacBook Chrome",
        "time": "gotokal sondhay",
        "org": "Meghna Commerce",
        "plan": "Business",
        "tag": "ref #BL-403",
    },
    {
        "method": "Rocket",
        "amount": "999 taka",
        "device": "office desktop",
        "time": "kichukhon age",
        "org": "Jamuna Systems",
        "plan": "Team",
        "tag": "ref #BL-404",
    },
)

# 10 distinct scenarios per category * 4 context variations = 40 tickets per category (200 total).
_BENGALI_SCENARIOS: dict[str, list[tuple[str, str, str]]] = {
    "billing": [
        ("high", "দুইবার {amount} কেটে নেওয়া হয়েছে ({org})", "{time} {method} দিয়ে পেমেন্ট করার সময় একবারেই দুইবার {amount} কেটে নিয়েছে। দয়া করে জরুরি ভিত্তিতে বাড়তি টাকা ফেরত দিন।"),
        ("high", "টাকা কাটলেও {org} অ্যাকাউন্ট সাসপেন্ড দেখাচ্ছে", "আমি {method} থেকে {amount} পরিশোধ করেছি, অথচ বিলিং বাকি দেখিয়ে আমাদের সার্ভিস বন্ধ করে দেওয়া হয়েছে। এখনি ঠিক করে দিন।"),
        ("high", "অনুমতি ছাড়া {plan} অটো-রিনিউয়াল চার্জ কাটা হয়েছে", "সাবস্ক্রিপশন বন্ধ করার পরও {time} আমার কার্ড থেকে {amount} কেটে নেওয়া হয়েছে। দ্রুত রিফান্ড চাই।"),
        ("medium", "{method} পেমেন্ট ব্যর্থ হলেও টাকা কেটেছে", "{time} {method} থেকে {amount} পেমেন্ট করতে গিয়ে ব্যর্থ দেখালো, কিন্তু অ্যাকাউন্ট থেকে টাকা ঠিকই কেটে নিয়েছে।"),
        ("medium", "সাত দিন পার হলেও {amount} রিফান্ড পাইনি", "বাতিল করা অর্ডারের {amount} রিফান্ড এখনো আমার {method} অ্যাকাউন্টে জমা হয়নি। লেনদেন আইডি যাচাই করে জানাবেন।"),
        ("medium", "{org}-এর মাসিক ইনভয়েসে ভুল বিলিং অঙ্ক", "আমাদের {plan} প্ল্যানের এই মাসের ইনভয়েসে নির্ধারিত টাকার চেয়ে বেশি বিল ({amount}) দেখানো হয়েছে। দয়া করে সংশোধিত বিল পাঠান।"),
        ("medium", "ড্যাশবোর্ড থেকে পিডিএফ ইনভয়েস ডাউনলোড হচ্ছে না", "{org}-এর হিসাবের জন্য {amount} পেমেন্টের ইনভয়েস দরকার, কিন্তু ডাউনলোড বাটনে ক্লিক করলে কিছু আসছে না।"),
        ("medium", "কার্ড দিয়ে {plan} সাবস্ক্রিপশন রিনিউ করা যাচ্ছে না", "সঠিক তথ্য দেওয়ার পরও {time} থেকে {method} কার্ডে পেমেন্ট হচ্ছে না এবং রিনিউয়াল আটকে আছে।"),
        ("low", "পুরোনো পেমেন্ট রসিদ কোথায় পাব?", "{org}-এর গত তিন মাসের {amount} পেমেন্টের কর রসিদগুলো একসাথে ডাউনলোড করার নিয়মটা একটু জানাবেন?"),
        ("low", "মাসিক থেকে বার্ষিক বিলে কীভাবে যাব?", "আমরা কি {plan} প্ল্যান বদলে বার্ষিক বিলিং নিতে পারি? এতে পেমেন্ট পদ্ধতি {method} রাখা যাবে কি?"),
    ],
    "technical": [
        ("high", "সবার {device}-এ অ্যাপ খুলতেই ক্র্যাশ করছে", "{time} আপডেটের পর থেকে {org} টিমের {device}-এ সফটওয়্যার চালু করলেই সাথে সাথে বন্ধ হয়ে যাচ্ছে। কাজ পুরো আটকে আছে।"),
        ("high", "{org} সার্ভারে সংযোগ হচ্ছে না, ৫০০ এরর দিচ্ছে", "{time} থেকে {device}-এ আমাদের ওয়ার্কস্পেস খুলছে না, বারবার সার্ভার এরর দেখাচ্ছে। জরুরি ক্লায়েন্টের কাজ একদম বন্ধ।"),
        ("high", "গুরুত্বপূর্ণ ডেটা এক্সপোর্ট সম্পূর্ণভাবে বন্ধ", "অফিসের রিপোর্ট বের করার সময় {device}-এ সিস্টেম পুরো জমে যাচ্ছে এবং কোনো ফাইল সেভ হচ্ছে না। দ্রুত সমাধান দরকার।"),
        ("medium", "{device}-এ সিএসভি ফাইল আপলোড কাজ করছে না", "{time} থেকে {org}-এর ফাইল আপলোড দিলেই মাঝপথে টাইমআউট হয়ে যাচ্ছে, কোনোমতেই কাজ শেষ হচ্ছে না।"),
        ("medium", "ইনস্টলেশন করার সময় এরর কোড দেখাচ্ছে", "নতুন {device}-এ সফটওয়্যার ইনস্টল করতে গেলে মাঝপথে আটকে যাচ্ছে এবং পুনরায় চেষ্টা করতে বলছে।"),
        ("medium", "মোবাইল ও ডেস্কটপ ডেটা সিঙ্ক হচ্ছে না", "আমি {device}-এ যে পরিবর্তন করছি তা {org}-এর অন্য ডিভাইসে দেখাচ্ছে না, সিঙ্ক আইকন শুধু ঘুরছে।"),
        ("medium", "রিপোর্ট ফিল্টার ও সার্চ ফিচার কাজ করছে না", "{device}-এ তারিখ অনুযায়ী টিকিট ফিল্টার করলে ভুল ফলাফল আসছে অথবা পেজ রিলোড হয়ে যাচ্ছে ({time})।"),
        ("medium", "নোটিফিকেশন অ্যালার্ট ঠিকমতো আসছে না", "{time} থেকে নতুন মেসেজ এলেও {device}-এ কোনো শব্দ বা পপ-আপ নোটিফিকেশন দেখাচ্ছে না।"),
        ("low", "বড় তালিকা লোড হতে একটু সময় নিচ্ছে", "{org}-এর ইতিহাসের পাতাটা {device}-এ খুলতে আগের চেয়ে কয়েক সেকেন্ড বেশি সময় নিচ্ছে, একটু দেখলে ভালো হয়।"),
        ("low", "ড্যাশবোর্ডের একটি বোতাম ঠিক জায়গায় দেখাচ্ছে না", "{device}-এর ছোট স্ক্রিনে সেটিংস মেনুর একটি লেখা সামান্য কেটে যাচ্ছে, কাজ করতে অসুবিধা না হলেও জানালাম।"),
    ],
    "security_incident": [
        ("high", "আমার অ্যাকাউন্ট হ্যাক হয়ে গেছে ({org})", "{time} আমার অ্যাকাউন্ট হ্যাক হয়ে গেছে এবং পাসওয়ার্ড বদলে ফেলায় আমি আর লগইন করতে পারছি না। দয়া করে এখনি অ্যাকাউন্ট বন্ধ করুন!"),
        ("high", "র‍্যানসমওয়্যার আক্রমণে সব ফাইল এনক্রিপ্ট হয়েছে", "{time} আমাদের {device}-এ র‍্যানসমওয়্যার ঢুকে সব কাজের ফাইল লক করে দিয়েছে এবং মুক্তিপণ চাইছে। জরুরি সাহায্য চাই।"),
        ("high", "অজানা জায়গা থেকে অননুমোদিত লগইন হয়েছে", "{time} আমার অনুমতি ছাড়া অন্য দেশ থেকে {org} অ্যাকাউন্টে লগইন করে রিকভারি ইমেইল বদলে দেওয়া হয়েছে।"),
        ("high", "অ্যাকাউন্ট দখল করে অননুমোদিত লেনদেন চালানো হয়েছে", "কেউ আমার লগইন তথ্য চুরি করে {method} থেকে {amount} খরচের চেষ্টা করেছে। দ্রুত নিরাপত্তা ব্যবস্থা নিন।"),
        ("high", "শেয়ার্ড ফোল্ডারে ম্যালওয়্যার ও সন্দেহজনক ফাইল", "{device} ব্যবহার করার সময় {org}-এর ফোল্ডারে অদ্ভুত অচেনা প্রোগ্রাম ও ম্যালওয়্যার সতর্কতা দেখা দিয়েছে।"),
        ("high", "গ্রাহকের তথ্য ফাঁস হওয়ার আশঙ্কা", "{time} {org} ওয়ার্কস্পেসের গোপন ফাইল বাইরে থেকে অ্যাক্সেস করা হয়েছে বলে সন্দেহ হচ্ছে, ডাটা ব্রিচ হয়েছে কিনা দ্রুত দেখুন।"),
        ("high", "আমার পাসওয়ার্ড ও এপিআই কী চুরি হয়েছে", "{org}-এর একটি পুরোনো লগে আমাদের এপিআই টোকেন ফাঁস হয়ে গেছে এবং {time} থেকে অজানা আইপি থেকে ব্যবহার হচ্ছে।"),
        ("high", "টু-ফ্যাক্টর বন্ধ করে অ্যাকাউন্ট নিয়ে নিয়েছে", "কোনো ওটিপি ছাড়াই {time} কেউ আমার টু-ফ্যাক্টর নিরাপত্তা বন্ধ করে {org} অ্যাকাউন্ট দখল করেছে। দয়া করে এক্ষুনি রক্ষা করুন।"),
        ("medium", "সন্দেহজনক ফিশিং ইমেইল পেয়েছি ({tag})", "আপনাদের সাপোর্টের নাম করে একটি অদ্ভুত লিংকে {org}-এর পাসওয়ার্ড চাওয়া হয়েছে, এটা কি ভুয়া প্রতারণা?"),
        ("medium", "অচেনা ডিভাইস থেকে লগইন চেষ্টার সতর্কতা", "{time} একটি অজানা {device} থেকে লগইন অ্যালার্ট এসেছে, আমি পাসওয়ার্ড পাল্টেছি তবুও চেক করবেন।"),
    ],
    "account": [
        ("high", "জরুরি কাজের আগে {org} অ্যাকাউন্ট লক হয়ে গেছে", "{time} কয়েকবার ভুল কোড দেওয়ায় আমার অ্যাকাউন্ট লক হয়ে গেছে, এখনই ক্লায়েন্ট প্রেজেন্টেশন আছে। দ্রুত খুলে দিন।"),
        ("high", "সিম হারানোর পর একদম লগইন করতে পারছি না", "আমার পুরোনো নম্বর বন্ধ হয়ে যাওয়ায় {device}-এ ওটিপি পাচ্ছি না এবং {org} অ্যাকাউন্টে ঢুকতে পারছি না।"),
        ("medium", "পাসওয়ার্ড রিসেট ইমেইল আসছে না", "{time} থেকে তিনবার পাসওয়ার্ড রিসেট চেষ্টার পরও ইনবক্স বা স্প্যামে কোনো লিংক আসেনি ({tag})।"),
        ("medium", "সঠিক পাসওয়ার্ড দিলেও লগইন হচ্ছে না", "আমি নিশ্চিত সঠিক পাসওয়ার্ড দিচ্ছি, তবুও {device}-এ প্রতিবার ভুল তথ্য দেখাচ্ছে।"),
        ("medium", "অ্যাকাউন্ট ভেরিফিকেশন লিংক মেয়াদোত্তীর্ণ দেখাচ্ছে", "{time} নতুন {org} অ্যাকাউন্ট খোলার সাথে সাথেই লিংকে ক্লিক করলেও ভেরিফাই হচ্ছে না।"),
        ("medium", "টু-ফ্যাক্টর ওটিপি কোড কাজ করছে না", "{device}-এ অথেনটিকেটর অ্যাপের কোড দেওয়ার পরও সিস্টেম তা গ্রহণ করছে না এবং লগইন আটকে আছে।"),
        ("medium", "অ্যাকাউন্ট রিকভারি ফর্ম জমা দিতে পারছি না", "{device} থেকে আইডি যাচাইয়ের ছবি আপলোড করার পর {org} রিকভারি আবেদন সাবমিট হচ্ছে না।"),
        ("low", "প্রোফাইলের নাম ও ঠিকানা হালনাগাদ করতে চাই", "আমার অ্যাকাউন্টে {org}-এর নাম বানান ভুল আছে, ওটা {device} থেকে কীভাবে ঠিক করব জানাবেন?"),
        ("low", "ইউজারনেম পরিবর্তন করা যাবে কি?", "আমি কি আমার বর্তমান ইউজারনেম বদলে {org}-এর নতুন অফিসিয়াল নাম ব্যবহার করতে পারব?"),
        ("low", "দ্বিতীয় একটি ব্যাকআপ ইমেইল যোগ করতে চাই", "{org}-এর মূল ইমেইলের পাশাপাশি আরেকটি ইমেইল অ্যাকাউন্টে যুক্ত করার অপশনটা কোথায় পাব?"),
    ],
    "other": [
        ("medium", "আগের পাঠানো সাপোর্ট অনুরোধের উত্তর পাইনি", "{time} {org} থেকে একটি সাধারণ বিষয়ে মেসেজ পাঠিয়েছিলাম ({tag}), এখনো কোনো আপডেট না পাওয়ায় আবার লিখছি।"),
        ("medium", "{plan} প্ল্যান নেওয়ার আগে কিছু স্পষ্টতা দরকার", "আগামী সপ্তাহে {org}-এ আমরা নতুন সদস্য যোগ করব, এর আগে চুক্তির শর্ত ও {method} পেমেন্ট নিয়ে জানা দরকার।"),
        ("low", "{org}-এর জন্য প্রোডাক্ট ডেমো দেখার সুযোগ আছে কি?", "আমাদের {org} টিমের জন্য সপ্তাহের যেকোনো দিন ২০ মিনিটের একটি অনলাইন ডেমো পেতে পারি ({device} স্ক্রিনশেয়ারে)?"),
        ("low", "এপিআই ডকুমেন্টেশনের লিংক কোথায় পাব?", "আমাদের {org} ডেভেলপার টিম আপনাদের সার্ভিসের সাথে যুক্ত করতে চায়, বাংলা বা ইংরেজি গাইড থাকলে দেবেন।"),
        ("low", "শুক্রবার ও শনিবার কি সাপোর্ট খোলা থাকে?", "{org}-এর ছুটির দিনে জরুরি প্রয়োজনে আপনাদের লাইভ চ্যাট সাপোর্ট কখন পাওয়া যায় ({tag})?"),
        ("low", "পুরো ইন্টারফেস কি বাংলা ভাষায় ব্যবহার করা যায়?", "আমাদের {org} কর্মীরা {device}-এ বাংলায় কাজ করতে স্বাচ্ছন্দ্য বোধ করেন, সেটিংস থেকে ভাষা বদলানো যাবে কি?"),
        ("low", "নতুন টিম মেম্বার প্রশিক্ষণের কোনো গাইড আছে?", "{plan} প্ল্যানে নতুনদের শেখানোর জন্য ছোট ভিডিও টিউটোরিয়াল বা পিডিএফ ম্যানুয়াল থাকলে একটু শেয়ার করবেন।"),
        ("low", "কাস্টম রিপোর্ট এক্সপোর্টের একটি পরামর্শ", "{org}-এর মাসিক রিপোর্টে যদি বিভাগ অনুযায়ী আলাদা গ্রাফ দেখা যেত তবে {device}-এ আমাদের কাজ আরও সহজ হতো।"),
        ("low", "সার্ভিসের আপটাইম ও ব্যাকআপ নীতি সম্পর্কে জানতে চাই", "{plan} ক্লাউড সার্ভারে {org}-এর দৈনিক অটোমেটিক ব্যাকআপ কীভাবে সংরক্ষণ করা হয়?"),
        ("low", "আপনাদের পার্টনার প্রোগ্রাম নিয়ে সাধারণ প্রশ্ন", "আমরা {org} একটি স্থানীয় আইটি প্রতিষ্ঠান, আপনাদের রিসেলার প্রোগ্রামে যুক্ত হওয়ার নিয়ম কী?"),
    ],
}

_BANGLISH_SCENARIOS: dict[str, list[tuple[str, str, str]]] = {
    "billing": [
        ("high", "Dui bar {amount} kete niyeche ({org})", "{time} {method} diye payment korar somoy ekbar ei dui bar {amount} kete niyeche. Ekhoni extra taka refund korun."),
        ("high", "Taka dileo {org} account suspend hoye ache", "Ami {method} theke {amount} pay korechi, tarpor o billing due dekhiye amader service bondho kore diyeche. Taratari chalu korun."),
        ("high", "Permission chara {plan} auto renewal charge hoyeche", "Subscription cancel korar poro {time} amar card theke {amount} kete niyeche. Khub urgent refund lagbe."),
        ("medium", "{method} payment fail holeo taka kete geche", "{time} {method} diye {amount} payment korte giye fail dekhailo kintu taka kete niyeche, ektu check korun."),
        ("medium", "Ek soptah hoye gelo {amount} refund pelam na", "Cancel kora order er {amount} refund ekhono amar {method} e aseni. Transaction ta kothay atke ache bolben?"),
        ("medium", "{org} er masik invoice e bhul amount asche", "Ei maser bill e amader {plan} plan er cheye beshi taka ({amount}) dekhacche. Thik kora invoice ta pathaben please."),
        ("medium", "PDF invoice download kora jacche na", "{org} office er hisab er jonno {amount} payment er invoice lagbe, kintu download button e click korle kichu asche na."),
        ("medium", "Card diye {plan} subscription renew hocche na", "Sothik card info dewar poro {time} theke {method} payment decline dekhacche ebong plan renew kora jacche na."),
        ("low", "Agami maser bill ar receipt kothay pabo?", "{org} er purono {amount} payment gulor tax receipt eksathe download korar option ta kothay ache?"),
        ("low", "Monthly theke yearly billing e jabo kivabe?", "Amra ki {plan} plan change kore yearly billing korte parbo? {method} diye pay kora jabe ki?"),
    ],
    "technical": [
        ("high", "Sobar {device} e app khultei crash hocche", "{time} update er por theke {org} team er sobar {device} e software open korlei bondho hoye jacche. Kaj ekdom bondho."),
        ("high", "{org} server down, 500 error dekhacche", "{time} theke {device} e amader workspace khulche na, bar bar server error dekhacche. Urgent client er kaj atke ache."),
        ("high", "Report export korar somoy system hang hocche", "Aj {device} e kono file export kora jacche na, click korlei screen freeze hoye jacche. Taratari fix korun."),
        ("medium", "{device} e CSV file upload hocche na", "{time} theke {org} er file upload dilei majhpothe timeout error asche, kono vabe upload complete hocche na."),
        ("medium", "Software install korte gele error dekhacche", "Notun {device} e app install korar somoy majhpothe atke jacche ebong retry korte bolche."),
        ("medium", "Mobile ar desktop data sync hocche na", "Ami {device} e je kaj korchi seta {org} er onno device e update hocche na, sync spinner khali ghurche."),
        ("medium", "Search ar date filter kaj korche na", "{time} theke {device} e date diye ticket filter korle vul result asche ba page reload hoye jacche."),
        ("medium", "Notification alert thikmoto asche na", "{time} theke notun ticket asleo {device} e kono sound ba popup alert dekhacche na."),
        ("low", "Boro list load hote ektu beshi somoy nicche", "{org} er ticket history page ta {device} e open hote ager cheye koyek second beshi lagche, ektu dekhben."),
        ("low", "Settings er ekta button kete jacche", "{device} er choto screen e settings page er ekta button ektu bhanga dekhacche, kaj korte somossa nei tobe janalam."),
    ],
    "security_incident": [
        ("high", "Amar account hack hoye geche ({org})", "{time} amar account hack hoye geche ebong ami ar login korte parchi na. Please ekhoni amar account lock kore sahajjo korun!"),
        ("high", "Ransomware attack e sob file encrypt hoye geche", "{time} amader {device} e ransomware dhuke sob kajer file lock kore diyeche ebong ransom chaiche. Urgent security help lagbe!"),
        ("high", "Ojana location theke unauthorized login hoyeche", "{time} amar permission chara onno desh theke keu {org} account e login kore amar recovery email change kore diyeche."),
        ("high", "Account compromise kore unauthorized taka khoroch hoyeche", "Keu amar password churi kore {method} theke {amount} transaction korar chesta koreche. Taratari action nin."),
        ("high", "Shared drive e malware ebong odbhut file pawa geche", "{device} use korar somoy {org} folder e ochena exe file ar malware alert dekha diyeche, ekhoni scan korun."),
        ("high", "Customer data leak hoyeche bole sondeho hocche", "{time} {org} workspace er private data baire theke access hoyeche bole mone hocche, data breach hoyeche kina check korun."),
        ("high", "Stolen credentials diye API token toiri hoyeche", "Keu {org} er login credentials churi kore notun API key create koreche ebong {time} theke ojana IP theke call jacche."),
        ("high", "2FA bondho kore account takeover koreche", "Kono OTP charai {time} keu amar 2FA off kore {org} account takeover kore niyeche. Ekhoni recover korte help korun."),
        ("medium", "Sondehojonok phishing email eseche ({tag})", "Apnader support er nam kore ekta link e {org} er password chaowa hoyeche, eta ki fake scam email?"),
        ("medium", "Ojana device theke login alert pelam", "{time} ekta ochena {device} theke suspicious login alert eseche, ami password change korechi tobuo check korben."),
    ],
    "account": [
        ("high", "Urgent meeting er age {org} account lock hoye geche", "{time} koyekbar vul OTP dewar por amar account lock hoye geche, ekhoni client demo ache. Please taratari unlock korun."),
        ("high", "Phone haranor por ekdom login korte parchi na", "Amar purono SIM haray geche tai {device} e OTP pacchina ebong {org} account e dhukte parchi na."),
        ("medium", "Password reset email asche na", "{time} theke tinbar password reset korar chesta korlam kintu inbox ba spam kothao reset link aseni ({tag})."),
        ("medium", "Thik password dileo login korte parchi na", "Ami sure amar password thik ache tobuo {device} e login korle invalid credential dekhacche."),
        ("medium", "Email verification link expire dekhacche", "{time} notun {org} account kholar sathe sathei link e click korleo verify hocche na ebong login atke ache."),
        ("medium", "2FA verification code kaj korche na", "{device} e authenticator app er code dewar poro system accept korche na ebong sign in kora jacche na."),
        ("medium", "Account recovery request submit hocche na", "{device} theke NID chobi upload korar por {org} recovery form ta submit korte parchina, button kaj korche na."),
        ("low", "Profile er nam ar phone number update korte chai", "Amar profile e {org} er nam ta ektu vul ache, ota {device} theke kivabe edit korbo bolben?"),
        ("low", "Username change kora jabe ki?", "Ami ki amar current username change kore {org} er notun official nam dite parbo?"),
        ("low", "Backup email add korar option kothay?", "{org} er primary email er pasapasi arekta secondary email account e add korte chai, kothay pabo?"),
    ],
    "other": [
        ("medium", "Agam soptah er ticket er kono reply pelam na", "{time} {org} theke ekta general proshno korechilam ({tag}), ekhono kono update pai nai tai abar likhchi."),
        ("medium", "{plan} plan neyar age kichu clarity dorkar", "Agami Monday theke {org} e amra notun member add korbo, tar age agreement details ar {method} payment jana lagbe."),
        ("low", "{org} er jonno product demo dekhar somoy hobe ki?", "Amader {org} team er jonno soptah er je kono din 20 minute er ekta online demo nite pari ({device} e)?"),
        ("low", "API documentation kothay pabo?", "Amader {org} developer team apnader system er sathe integrate korte chay, guide link ta diben please."),
        ("low", "Friday ar Saturday ki support khola thake?", "{org} er weekend e emergency dorkar hole apnader live support kokhon pawa jay ({tag})?"),
        ("low", "Interface ki Bangla bhashay use kora jay?", "Amader {org} staff ra {device} e Bangla te kaj korte subidha pay, settings theke language change kora jabe ki?"),
        ("low", "Notun user der jonno training video ache ki?", "{plan} plan e notun member der sekhanor jonno kono Bangla tutorial ba PDF manual thakle share korben."),
        ("low", "Custom report export niye ekta poramorsho", "{org} er monthly report e jodi department wise chart thakto tahole {device} e review korte aro subidha hoto."),
        ("low", "Server backup policy somporke jante chai", "{plan} cloud server e {org} er protidin auto backup kivabe store kora hoy ektu janaben?"),
        ("low", "Reseller partnership niye sadharon proshno", "Amra {org} ekta local IT company, apnader partner program e join korar process ta ki?"),
    ],
}


def generate_bangla_extension() -> list[dict[str, str]]:
    """Build exactly 400 deterministic, non-duplicate Bangla and Banglish tickets."""
    rng = random.Random(4002026)
    new_records: list[dict[str, str]] = []

    script_sets = (
        ("bengali", _BENGALI_SCENARIOS, _VARIATIONS_BN),
        ("romanised", _BANGLISH_SCENARIOS, _VARIATIONS_BL),
    )

    idx = 0
    for script, scenario_map, variations in script_sets:
        for category in _VALID_CATEGORIES:
            scenarios = scenario_map[category]
            for s_idx, (urgency, subj_tpl, msg_tpl) in enumerate(scenarios):
                for v_idx, var in enumerate(variations):
                    cust_name, cust_email = _BANGLA_CUSTOMERS[
                        (idx + s_idx + v_idx) % len(_BANGLA_CUSTOMERS)
                    ]
                    subject = subj_tpl.format(**var)
                    message = msg_tpl.format(**var)
                    new_records.append(
                        {
                            "customer_name": cust_name,
                            "customer_email": cust_email,
                            "subject": subject,
                            "message": message,
                            "language": "bangla",
                            "script": script,
                            "category": category,
                            "urgency": urgency,
                        }
                    )
                    idx += 1

    rng.shuffle(new_records)
    return new_records


def validate_dataset(base_600: list[dict], new_400: list[dict], combined: list[dict]) -> None:
    """Enforce all dataset expansion invariants."""
    assert len(base_600) == 600, f"Expected 600 base records, got {len(base_600)}"
    assert len(new_400) == 400, f"Expected 400 new records, got {len(new_400)}"
    assert len(combined) == 1000, f"Expected 1000 total records, got {len(combined)}"
    assert combined[:600] == base_600, "Original 600 records must remain unchanged!"

    expected_keys = list(base_600[0].keys())
    base_messages = {item["message"].strip() for item in base_600}
    base_pairs = {(item["subject"].strip(), item["message"].strip()) for item in base_600}

    seen_new_messages: set[str] = set()
    seen_new_pairs: set[tuple[str, str]] = set()
    bengali_count = 0
    romanised_count = 0

    for item in new_400:
        assert list(item.keys()) == expected_keys, f"Schema mismatch: {item.keys()}"
        assert item["language"] == "bangla", f"Invalid language: {item['language']}"
        assert item["script"] in {"bengali", "romanised"}, f"Invalid script: {item['script']}"
        assert item["category"] in _VALID_CATEGORIES, f"Invalid category: {item['category']}"
        assert item["urgency"] in _VALID_URGENCIES, f"Invalid urgency: {item['urgency']}"

        full_text = f"{item['subject']} {item['message']}"
        assert not _TAMIL_RE.search(full_text), f"Unexpected Tamil text: {full_text}"
        assert not _TELUGU_RE.search(full_text), f"Unexpected Telugu text: {full_text}"

        msg_key = item["message"].strip()
        pair_key = (item["subject"].strip(), msg_key)
        assert msg_key not in base_messages, f"New message duplicates existing 600: {msg_key}"
        assert pair_key not in base_pairs, f"New ticket duplicates existing 600: {pair_key}"
        assert msg_key not in seen_new_messages, f"Duplicate message in new 400: {msg_key}"
        assert pair_key not in seen_new_pairs, f"Duplicate ticket in new 400: {pair_key}"
        seen_new_messages.add(msg_key)
        seen_new_pairs.add(pair_key)

        if item["script"] == "bengali":
            bengali_count += 1
        else:
            romanised_count += 1

    assert bengali_count == 200, f"Expected 200 Bengali tickets, got {bengali_count}"
    assert romanised_count == 200, f"Expected 200 Banglish tickets, got {romanised_count}"


def main() -> None:
    expected_base = generate_base_600()
    if DATASET_PATH.exists():
        current = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
        base_600 = current[:600]
        assert base_600 == expected_base, (
            "Existing first 600 records in data/sample_tickets.json do not match "
            "generate_sample_data.py; aborting to protect existing data."
        )
    else:
        base_600 = expected_base

    new_400 = generate_bangla_extension()
    combined = base_600 + new_400
    validate_dataset(base_600, new_400, combined)

    DATASET_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATASET_PATH.write_text(
        json.dumps(combined, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Updated {DATASET_PATH}: {len(base_600)} preserved + {len(new_400)} new = {len(combined)} total tickets."
    )


if __name__ == "__main__":
    main()
