import { Advisory } from "@/types/cyclone";

export const MOCK_ADVISORIES: Advisory[] = [
  {
    id: "ADV-2026-001",
    cycloneId: "BOB-01-2026",
    version: 1,
    status: "Issued",
    template: {
      bulletinNumber: 1,
      cycloneName: "BOB-01-2026",
      category: "Very Severe Cyclonic Storm",
      issueTime: new Date(Date.now() - 3600000 * 2).toISOString(), // 2 hours ago
      validTime: new Date(Date.now() + 3600000 * 24).toISOString(), // next 24 hours
      affectedLocations: ["North Odisha Coast", "West Bengal Coast"],
      expectedHazards: [
        "Maximum sustained wind speed of 145 km/h",
        "Storm surge of 2.0 to 2.5 meters above astronomical tide",
        "Heavy to extremely heavy rainfall (200+ mm)"
      ],
      preparednessActions: [
        "Total suspension of fishing operations",
        "Evacuation of vulnerable coastal communities",
        "Secure loose objects and stay indoors"
      ],
      sourceReferences: ["INSAT-3D", "OceanSat-3", "SHAKTI AI Ensemble v1.0"],
      confidence: "High",
    },
    translations: {
      en: {
        language: "en",
        title: "BULLETIN NO. 1: Very Severe Cyclonic Storm BOB-01-2026",
        content: `A Very Severe Cyclonic Storm 'BOB-01-2026' is currently active in the Bay of Bengal. The system is moving at a speed of 15 km/h with maximum sustained winds of 145 km/h. Fishermen are advised not to venture into the sea. Heavy to very heavy rainfall is expected over the coastal districts in the next 24 hours. Evacuation of low-lying areas should be initiated immediately.`
      },
      hi: {
        language: "hi",
        title: "बुलेटिन संख्या 1: अत्यंत भीषण चक्रवाती तूफान BOB-01-2026",
        content: `बंगाल की खाड़ी में एक अत्यंत भीषण चक्रवाती तूफान 'BOB-01-2026' सक्रिय है। यह प्रणाली 15 किमी/घंटा की गति से आगे बढ़ रही है, और अधिकतम निरंतर हवा की गति 145 किमी/घंटा है। मछुआरों को समुद्र में न जाने की सलाह दी जाती है। अगले 24 घंटों में तटीय जिलों में भारी से बहुत भारी बारिश होने की संभावना है। निचले इलाकों को खाली करने का काम तुरंत शुरू किया जाना चाहिए।`
      },
      bn: {
        language: "bn",
        title: "বুলেটিন নং ১: অতি প্রবল ঘূর্ণিঝড় BOB-01-2026",
        content: `বঙ্গোপসাগরে একটি অতি প্রবল ঘূর্ণিঝড় 'BOB-01-2026' সক্রিয় রয়েছে। সিস্টেমটি 15 কিমি/ঘন্টা বেগে অগ্রসর হচ্ছে এবং সর্বোচ্চ টেকসই বাতাসের গতি 145 কিমি/ঘন্টা। জেলেদের সমুদ্রে না যাওয়ার পরামর্শ দেওয়া হচ্ছে। আগামী 24 ঘণ্টায় উপকূলীয় জেলাগুলোতে ভারী থেকে অতি ভারী বৃষ্টির সম্ভাবনা রয়েছে। নিচু এলাকাগুলো দ্রুত খালি করার কাজ শুরু করা উচিত।`
      }
    },
    auditTrail: [
      { action: "Created", user: "Duty Officer A. Sharma", role: "Member", timestamp: new Date(Date.now() - 3600000 * 3).toISOString() },
      { action: "Submitted for Review", user: "Duty Officer A. Sharma", role: "Member", timestamp: new Date(Date.now() - 3600000 * 2.8).toISOString() },
      { action: "Approved", user: "Director General M. Singh", role: "Administrator", timestamp: new Date(Date.now() - 3600000 * 2.2).toISOString() },
      { action: "Issued", user: "Director General M. Singh", role: "Administrator", timestamp: new Date(Date.now() - 3600000 * 2.1).toISOString() }
    ]
  },
  {
    id: "ADV-2026-002",
    cycloneId: "BOB-01-2026",
    version: 2,
    status: "Pending Review",
    template: {
      bulletinNumber: 2,
      cycloneName: "BOB-01-2026",
      category: "Extremely Severe Cyclonic Storm",
      issueTime: new Date().toISOString(),
      validTime: new Date(Date.now() + 3600000 * 12).toISOString(),
      affectedLocations: ["North Odisha Coast", "West Bengal Coast", "Bangladesh Coast"],
      expectedHazards: [
        "Maximum sustained wind speed of 180 km/h (Upgraded)",
        "Storm surge of 3.0 to 4.0 meters",
        "Widespread damage to kutcha houses and power lines"
      ],
      preparednessActions: [
        "Halt all train and road traffic in vulnerable districts",
        "Complete evacuations immediately",
        "Mobilize NDRF teams to zero-ground"
      ],
      sourceReferences: ["INSAT-3D", "SHAKTI AI RI Prediction Module"],
      confidence: "Moderate",
    },
    translations: {
      en: {
        language: "en",
        title: "BULLETIN NO. 2 (UPGRADE): Extremely Severe Cyclonic Storm",
        content: `The system has rapidly intensified into an Extremely Severe Cyclonic Storm. Maximum sustained winds are now estimated at 180 km/h. Coastal communities in North Odisha and West Bengal are at immediate risk of storm surge up to 4.0 meters. Complete all evacuations immediately.`
      },
      hi: {
        language: "hi",
        title: "बुलेटिन संख्या 2 (अपग्रेड): अत्यंत भीषण चक्रवाती तूफान",
        content: `प्रणाली तेजी से एक अत्यंत भीषण चक्रवाती तूफान में बदल गई है। अधिकतम निरंतर हवाओं का अनुमान अब 180 किमी/घंटा है। उत्तरी ओडिशा और पश्चिम बंगाल में तटीय समुदायों को 4.0 मीटर तक के तूफान से तत्काल खतरा है। सभी निकासी तुरंत पूरी करें।`
      },
      bn: {
        language: "bn",
        title: "বুলেটিন নং ২ (আপগ্রেড): অত্যন্ত প্রবল ঘূর্ণিঝড়",
        content: `সিস্টেমটি দ্রুত একটি অত্যন্ত প্রবল ঘূর্ণিঝড়ে পরিণত হয়েছে। সর্বোচ্চ টেকসই বাতাস এখন 180 কিমি/ঘন্টা বলে অনুমান করা হচ্ছে। উত্তর ওড়িশা এবং পশ্চিমবঙ্গের উপকূলীয় সম্প্রদায়গুলি 4.0 মিটার পর্যন্ত জলোচ্ছ্বাসের তাৎক্ষণিক ঝুঁকিতে রয়েছে। সমস্ত স্থানান্তর অবিলম্বে সম্পন্ন করুন।`
      }
    },
    auditTrail: [
      { action: "Created", user: "Duty Officer P. Kumar", role: "Member", timestamp: new Date(Date.now() - 3600000 * 0.5).toISOString() },
      { action: "Submitted for Review", user: "Duty Officer P. Kumar", role: "Member", timestamp: new Date(Date.now() - 3600000 * 0.1).toISOString() }
    ]
  },
  {
    id: "ADV-2026-003",
    cycloneId: "BOB-02-2026",
    version: 1,
    status: "Draft",
    template: {
      bulletinNumber: 1,
      cycloneName: "TBD",
      category: "Depression",
      issueTime: new Date().toISOString(),
      validTime: new Date(Date.now() + 3600000 * 48).toISOString(),
      affectedLocations: ["Andaman and Nicobar Islands"],
      expectedHazards: [
        "Squally weather with wind speed 40-50 km/h",
        "Rough to very rough sea conditions"
      ],
      preparednessActions: [
        "Fishermen are advised not to venture into Andaman Sea"
      ],
      sourceReferences: ["SCATSat-1", "SHAKTI AI Early Warning"],
      confidence: "Low",
    },
    translations: {
      en: {
        language: "en",
        title: "BULLETIN NO. 1: Depression over Andaman Sea",
        content: `A low-pressure area has concentrated into a Depression over the Andaman Sea. It is likely to move west-northwestwards and intensify into a Cyclonic Storm.`
      },
      hi: {
        language: "hi",
        title: "बुलेटिन संख्या 1: अंडमान सागर पर दबाव",
        content: `अंडमान सागर पर एक कम दबाव का क्षेत्र दबाव में बदल गया है। इसके पश्चिम-उत्तर-पश्चिम की ओर बढ़ने और चक्रवाती तूफान में बदलने की संभावना है।`
      },
      bn: {
        language: "bn",
        title: "বুলেটিন নং ১: আন্দামান সাগরে নিম্নচাপ",
        content: `আন্দামান সাগরে একটি লঘুচাপ ঘনীভূত হয়ে নিম্নচাপে পরিণত হয়েছে। এটি পশ্চিম-উত্তর-পশ্চিম দিকে অগ্রসর হয়ে ঘূর্ণিঝড়ে পরিণত হওয়ার সম্ভাবনা রয়েছে।`
      }
    },
    auditTrail: [
      { action: "Created", user: "Analyst R. Singh", role: "Member", timestamp: new Date().toISOString() }
    ]
  }
];
