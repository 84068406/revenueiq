export type Lang = "en" | "hi" | "mr";
export type UiMode = "simple" | "advanced";

export const NAV_SIMPLE_LABELS: Record<string, Record<Lang, string>> = {
  "/overview": { en: "Business Summary", hi: "व्यापार सारांश", mr: "व्यवसाय सारांश" },
  "/performance": { en: "How We're Doing", hi: "प्रदर्शन रिपोर्ट", mr: "कामगिरी अहवाल" },
  "/revenue": { en: "Sales & Income", hi: "बिक्री और आय", mr: "विक्री आणि उत्पन्न" },
  "/profitability": { en: "Profit & Costs", hi: "लाभ और लागत", mr: "नफा आणि खर्च" },
  "/expenses": { en: "Business Expenses", hi: "व्यापार खर्च", mr: "व्यवसाय खर्च" },
  "/sales": { en: "Order Trends", hi: "ऑर्डर रुझान", mr: "ऑर्डर कल" },
  "/customers": { en: "Understand Customers", hi: "ग्राहक समझें", mr: "ग्राहक समजून घ्या" },
  "/products": { en: "Top & Weak Products", hi: "उत्पाद प्रदर्शन", mr: "उत्पादन कामगिरी" },
  "/regions": { en: "Sales by Location", hi: "क्षेत्रवार बिक्री", mr: "स्थाननिहाय विक्री" },
  "/leakage": { en: "Where Money Leaks", hi: "पैसे कहाँ कट रहे हैं", mr: "पैसे कुठे गळत आहेत" },
  "/anomalies": { en: "Unusual Transactions", hi: "असामान्य लेन-देन", mr: "असामान्य व्यवहार" },
  "/forecasting": { en: "Future Sales Predictions", hi: "भविष्य बिक्री अनुमान", mr: "भविष्यातील विक्री अंदाज" },
  "/sales-forecasting": { en: "Future Order Estimates", hi: "भविष्य ऑर्डर अनुमान", mr: "भविष्यातील ऑर्डर अंदाज" },
  "/simulator": { en: "Explore Scenarios", hi: "परिदृश्य देखें", mr: "शक्यता तपासा" },
  "/scenarios": { en: "Compare Plans", hi: "योजनाओं की तुलना", mr: "योजनांची तुलना" },
  "/recommendations": { en: "Action Suggestions", hi: "सुझाव और कदम", mr: "कृती सूचना" },
  "/imports": { en: "Import Your Data", hi: "डेटा अपलोड करें", mr: "डेटा अपलोड करा" },
  "/datasets": { en: "Your Files", hi: "आपकी फ़ाइलें", mr: "तुमच्या फाईल्स" },
  "/data-quality": { en: "Clean Your Data", hi: "डेटा साफ़ करें", mr: "डेटा स्वच्छ करा" },
  "/transactions": { en: "All Transactions", hi: "सभी लेन-देन", mr: "सर्व व्यवहार" },
  "/data-sources": { en: "Connections", hi: "कनेक्शन", mr: "जोडण्या" },
  "/reports": { en: "Download Reports", hi: "रिपोर्ट डाउनलोड", mr: "अहवाल डाउनलोड" },
  "/notifications": { en: "Alerts", hi: "सूचनाएँ", mr: "सूचना" },
  "/activity-logs": { en: "Activity History", hi: "गतिविधि इतिहास", mr: "क्रियाकलाप इतिहास" },
  "/users": { en: "Team Access", hi: "टीम सदस्य", mr: "टीम सदस्य" },
  "/settings": { en: "Settings", hi: "सेटिंग्स", mr: "सेटिंग्ज" },
  "/help": { en: "Help Centre", hi: "सहायता केंद्र", mr: "मदत केंद्र" },
};

export const UI_STRINGS: Record<string, Record<Lang, string>> = {
  simple_mode: { en: "Simple Mode", hi: "सरल मोड", mr: "सोपा मोड" },
  advanced_mode: { en: "Advanced Mode", hi: "उन्नत मोड", mr: "प्रगत मोड" },
  offline_banner: {
    en: "You are offline. Live financial data cannot be refreshed until your connection returns.",
    hi: "आप ऑफ़लाइन हैं। इंटरनेट कनेक्शन लौटने तक लाइव डेटा अपडेट नहीं होगा।",
    mr: "तुम्ही ऑफलाइन आहात. इंटरनेट सुरू होईपर्यंत थेट डेटा अद्ययावत होणार नाही.",
  },
  auto_clean_import: {
    en: "Auto Clean & Import",
    hi: "ऑटो क्लीन और इम्पोर्ट",
    mr: "ऑटो क्लीन आणि इम्पोर्ट",
  },
  smart_clean: {
    en: "Smart Clean Dataset",
    hi: "स्मार्ट डेटा क्लीनिंग",
    mr: "स्मार्ट डेटा क्लीन",
  },
  onboarding_heading: {
    en: "Your business intelligence starts here.",
    hi: "आपकी बिज़नेस समझ यहीं से शुरू होती है।",
    mr: "तुमची व्यवसाय समज येथून सुरू होते.",
  },
  search_placeholder: {
    en: "Search pages…",
    hi: "पेज खोजें…",
    mr: "पृष्ठ शोधा…",
  },
};

export function t(key: string, lang: Lang = "en"): string {
  return UI_STRINGS[key]?.[lang] || UI_STRINGS[key]?.en || key;
}

export function getNavLabel(href: string, defaultLabel: string, uiMode: UiMode, lang: Lang): string {
  if (uiMode === "simple" && NAV_SIMPLE_LABELS[href]) {
    return NAV_SIMPLE_LABELS[href][lang] || NAV_SIMPLE_LABELS[href].en;
  }
  return defaultLabel;
}
