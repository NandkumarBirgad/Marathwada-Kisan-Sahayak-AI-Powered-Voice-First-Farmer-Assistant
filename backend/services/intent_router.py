"""Lightweight rule-based intent router matching the Kisan Sahayak blueprint."""

from typing import Literal

Intent = Literal["pik_salla", "weather", "mandi", "yojana", "diary"]

WEATHER_KEYWORDS = (
    "पाऊस", "पडणार", "हवामान", "ऊन", "जोरदार वारा", "वारा कसा", "वारा किती",
    "तापमान", "दुष्काळ", "आज फवारणी करू का", "फवारणी करू का",
    "weather", "rain", "wind", "forecast",
)

PEST_OVERRIDE_KEYWORDS = (
    "अळी", "मावा", "माशी", "भुंगा", "तुडतुडे", "रोग", "तांबेरा", "कीड", "किडे", "खत", "बियाणे", "पेरणी",
)

MANDI_KEYWORDS = (
    "भाव", "बाजार", "मंडी", "दर", "विकायचे", "विकू", "mandi", "price", "rate", "msp",
)

YOJANA_KEYWORDS = (
    "योजना", "अनुदान", "सबसिडी", "पीएम किसान", "pm-kisan", "pm kisan",
    "पीक विमा", "महाडीबीटी", "mahadbt", "scheme", "yojana", "subsidy",
)

DIARY_KEYWORDS = (
    "खर्च नोट", "खर्च लिहा", "नोंद करा", "मजुरी", "हिशोब", "diary", "expense",
)


def classify_intent(question: str) -> Intent:
    q = question.lower().strip()

    if any(kw in q for kw in DIARY_KEYWORDS):
        return "diary"
    if any(kw in q for kw in MANDI_KEYWORDS):
        return "mandi"
    if any(kw in q for kw in YOJANA_KEYWORDS):
        return "yojana"
    if any(kw in q for kw in WEATHER_KEYWORDS) and not any(kw in q for kw in PEST_OVERRIDE_KEYWORDS):
        return "weather"
    return "pik_salla"
