# Crop Disease Diagnosis Skill

**Marathwada Kisan Sahayak** साठी तयार केलेले पहिले **Agriculture AI Skill**. हे Skill शेतकऱ्यांना मराठीत पिकावरील रोगांची लक्षणे समजून घेऊन विश्वासार्ह, स्रोत-आधारित (ICAR / VNMKV / CICR / MPKV / KVK) मार्गदर्शन देते.

## वैशिष्ट्ये (Features)
- पीक निवड (`Cotton`, `Soybean`, `Onion`, `Tomato`, `Chilli`)
- लक्षण आधारित निदान (`leaf-spots`, `yellowing`, `root-rot`, `wilting`)
- फोटो गुणवत्ता तपासणी (`scripts/image_check.py`)
- टप्प्याटप्प्याने (एका वेळी एक) माहिती गोळा करण्याची पद्धत
- प्रतिबंध, जैविक नियंत्रण आणि नोंदणीकृत रासायनिक मार्गदर्शन
- विश्वास पातळी (`कमी / मध्यम / जास्त`) आणि अधिकृत स्रोत संदर्भ (Source Citations)

## फोल्डर रचना
```text
skills/crop-disease-diagnosis/
├── SKILL.md          # Agent साठी नियम आणि आउटपुट फॉरमॅट
├── README.md         # वापरण्याची माहिती
├── LICENSE           # MIT License
├── CHANGELOG.md      # Version इतिहास
├── references/       # अधिकृत मराठी/इंग्रजी कृषी Knowledge Base
├── scripts/          # Index builder, diagnosis आणि image check स्क्रिप्ट्स
├── examples/         # संभाषण आणि आउटपुट उदाहरणे
└── tests/            # स्वयंचलित चाचण्या
```

## कसे वापरायचे?
1. **संपूर्ण चाचणी चालवा:**
   ```powershell
   python skills\crop-disease-diagnosis\tests\test_skill.py
   ```
2. **Knowledge Base इंडेक्स तयार करा (ChromaDB / JSON fallback):**
   ```powershell
   python skills\crop-disease-diagnosis\scripts\build_index.py
   ```
3. **लक्षणांवरून निदान तपासा (CLI):**
   ```powershell
   python skills\crop-disease-diagnosis\scripts\diagnose.py --crop cotton --symptoms "पानांवर तपकिरी डाग"
   ```
4. **पानाचा फोटो तपासा:**
   ```powershell
   python skills\crop-disease-diagnosis\scripts\image_check.py path\to\leaf.jpg
   ```

## महत्त्वाची सूचना
हा Skill कृषी निदानासाठी प्राथमिक सहाय्यक आहे. अंतिम निदान आणि रासायनिक औषधांच्या प्रमाणासाठी नेहमी जवळचे **KVK** किंवा **कृषी अधिकारी** यांचा सल्ला घ्यावा.
