"""Hand-written phrase bank for the SYNTHETIC evaluation dataset.

Nothing here comes from real students. Each issue type has several English and
Bangla ways a student might describe the same problem; the dataset generator
combines them with campus locations to make labelled reports. See
ml/make_dataset.py and the "Evaluation data" section of the README.

Format: issue_key -> (category, urgency, [(title, description, lang), ...])
"""

PHRASEBANK: dict[str, tuple[str, str, list[tuple[str, str, str]]]] = {
    # ---------------------------------------------------------------- plumbing
    "tap_leak": (
        "plumbing",
        "high",
        [
            ("Tap leaking", "The tap keeps leaking even when fully closed, water is wasting", "en"),
            ("Water leak from sink tap", "Sink tap dripping nonstop, floor is getting wet", "en"),
            ("leaking faucet", "faucet wont close properly, constant drip all night", "en"),
            ("Tap broken", "Handle of the tap is loose and water keeps running", "en"),
            ("কল থেকে পানি পড়ছে", "কল বন্ধ করলেও অনবরত পানি পড়ছে, পানি নষ্ট হচ্ছে", "bn"),
            ("ট্যাপ নষ্ট", "বেসিনের ট্যাপ ঠিকমতো বন্ধ হয় না, ফোঁটা ফোঁটা পানি পড়ে", "bn"),
        ],
    ),
    "toilet_clog": (
        "plumbing",
        "high",
        [
            ("Toilet clogged", "The toilet is blocked and overflowing when flushed", "en"),
            ("Commode blocked", "commode is choked, water not going down at all", "en"),
            ("Flush not working", "Toilet flush does not work and bowl is full", "en"),
            (
                "Blocked toilet, bad smell",
                "Toilet is clogged since morning and smells terrible",
                "en",
            ),
            ("টয়লেট জ্যাম", "টয়লেট আটকে গেছে, ফ্লাশ করলে পানি উপচে পড়ছে", "bn"),
            ("কমোড বন্ধ হয়ে গেছে", "কমোডে পানি নামছে না, খুব গন্ধ হচ্ছে", "bn"),
        ],
    ),
    "no_water": (
        "plumbing",
        "critical",
        [
            ("No water supply", "There is no water in any of the taps since morning", "en"),
            ("Water supply cut", "Taps are completely dry, cannot use washroom", "en"),
            ("no water in washroom", "no running water at all, please fix asap", "en"),
            ("পানি নেই", "সকাল থেকে কোনো কলেই পানি আসছে না", "bn"),
            ("পানির সাপ্লাই বন্ধ", "বাথরুমে একদম পানি নেই, খুব সমস্যা হচ্ছে", "bn"),
        ],
    ),
    "pipe_burst": (
        "plumbing",
        "critical",
        [
            ("Pipe burst", "A water pipe burst and water is flooding the floor", "en"),
            ("Flooding from broken pipe", "Water gushing out of a broken pipe near the wall", "en"),
            ("Major water leak", "Pipe cracked, corridor is flooding quickly", "en"),
            ("পাইপ ফেটে গেছে", "পাইপ ফেটে মেঝেতে পানি জমে যাচ্ছে", "bn"),
            ("পানির পাইপ ভাঙা", "দেয়ালের পাশের পাইপ ভেঙে প্রচুর পানি বের হচ্ছে", "bn"),
        ],
    ),
    # -------------------------------------------------------------- electrical
    "fan_broken": (
        "electrical",
        "medium",
        [
            ("Fan not working", "Ceiling fan stopped working since yesterday", "en"),
            ("Ceiling fan dead", "The fan does not turn on even though power is there", "en"),
            ("fan very slow", "fan is rotating very slowly, regulator seems faulty", "en"),
            ("Fan making noise and stopping", "Fan makes a loud noise and then stops", "en"),
            ("ফ্যান চলছে না", "গতকাল থেকে সিলিং ফ্যান কাজ করছে না", "bn"),
            ("ফ্যান নষ্ট", "ফ্যান ঘোরে না, রেগুলেটর মনে হয় খারাপ", "bn"),
        ],
    ),
    "light_flicker": (
        "electrical",
        "low",
        [
            ("Lights flickering", "Tube lights keep flickering and it hurts the eyes", "en"),
            ("Tube light blinking", "The tube light blinks on and off constantly", "en"),
            ("Light not working", "One of the lights is dead and the room is dark", "en"),
            ("লাইট জ্বলে নিভে", "টিউবলাইট বারবার জ্বলছে আর নিভছে", "bn"),
            ("বাতি নষ্ট", "রুমের একটা লাইট জ্বলে না, অন্ধকার হয়ে থাকে", "bn"),
        ],
    ),
    "exposed_wire": (
        "safety",
        "critical",
        [
            ("Exposed electrical wire", "Live wire is hanging out of the switch board", "en"),
            ("Sparking socket", "The power socket sparks when we plug something in", "en"),
            ("Dangerous open wires", "Open wires near the floor, someone could get a shock", "en"),
            ("খোলা তার ঝুলছে", "সুইচবোর্ড থেকে খোলা বৈদ্যুতিক তার বের হয়ে আছে, বিপজ্জনক", "bn"),
            ("সকেট থেকে স্পার্ক", "প্লাগ লাগালে সকেট থেকে আগুনের ফুলকি বের হয়", "bn"),
        ],
    ),
    "power_outage": (
        "electrical",
        "high",
        [
            ("No electricity", "Whole floor has no power for the last two hours", "en"),
            ("Power cut in building", "Electricity is gone in this part of the building", "en"),
            ("Circuit breaker tripped", "Breaker keeps tripping and power goes off", "en"),
            ("বিদ্যুৎ নেই", "দুই ঘণ্টা ধরে পুরো ফ্লোরে কারেন্ট নেই", "bn"),
            ("কারেন্ট চলে গেছে", "বারবার ব্রেকার পড়ে যাচ্ছে, বিদ্যুৎ থাকছে না", "bn"),
        ],
    ),
    # -------------------------------------------------------------------- hvac
    "ac_not_cooling": (
        "hvac",
        "medium",
        [
            ("AC not cooling", "Air conditioner runs but the room is still very hot", "en"),
            ("Air conditioning weak", "AC blows warm air, impossible to sit in class", "en"),
            ("too hot, AC broken", "the ac isnt cooling at all today", "en"),
            ("এসি ঠান্ডা করছে না", "এসি চলছে কিন্তু রুম একদম ঠান্ডা হচ্ছে না", "bn"),
            ("এসি থেকে গরম বাতাস", "এসি থেকে গরম বাতাস বের হচ্ছে, ক্লাসে বসা যায় না", "bn"),
        ],
    ),
    "ac_leak": (
        "hvac",
        "medium",
        [
            ("AC leaking water", "Water dripping from the AC onto the desks", "en"),
            ("Air conditioner dripping", "The indoor AC unit is leaking water on the floor", "en"),
            ("এসি থেকে পানি পড়ছে", "এসি থেকে ডেস্কের উপর পানি পড়ছে", "bn"),
            ("এসি লিক করছে", "এসির নিচে মেঝেতে পানি জমে যাচ্ছে", "bn"),
        ],
    ),
    # ----------------------------------------------------------------- network
    "wifi_down": (
        "network",
        "medium",
        [
            ("Wi-Fi not working", "No internet on the WiFi, router light is red", "en"),
            ("No internet connection", "WiFi connects but there is no internet access", "en"),
            (
                "wifi keeps disconnecting",
                "wifi drops every few minutes, cant attend online class",
                "en",
            ),
            ("Internet down", "The campus network is down in this area", "en"),
            ("ওয়াইফাই কাজ করছে না", "ওয়াইফাই কানেক্ট হয় কিন্তু ইন্টারনেট নেই", "bn"),
            ("নেট নেই", "বারবার ওয়াইফাই ডিসকানেক্ট হয়ে যাচ্ছে, অনলাইন ক্লাস করতে পারছি না", "bn"),
        ],
    ),
    "wifi_slow": (
        "network",
        "low",
        [
            ("Very slow WiFi", "Internet speed is extremely slow, pages do not load", "en"),
            ("Slow internet", "WiFi is connected but speed is unusable in the evening", "en"),
            ("ইন্টারনেট খুব স্লো", "ওয়াইফাই অনেক স্লো, কোনো পেজ লোড হয় না", "bn"),
            ("নেটের স্পিড কম", "সন্ধ্যায় ইন্টারনেট একদম চলে না", "bn"),
        ],
    ),
    # ---------------------------------------------------------------------- it
    "pc_not_booting": (
        "it",
        "high",
        [
            ("PCs not booting", "Several lab computers do not start up", "en"),
            ("Computer won't turn on", "Lab PC shows black screen and does not boot", "en"),
            ("Lab computers dead", "Half of the machines in the lab are not powering on", "en"),
            ("কম্পিউটার চালু হচ্ছে না", "ল্যাবের কয়েকটা কম্পিউটার চালু হয় না", "bn"),
            ("পিসি অন হয় না", "ল্যাবের পিসিতে কালো স্ক্রিন, বুট হচ্ছে না", "bn"),
        ],
    ),
    "projector_issue": (
        "it",
        "medium",
        [
            ("Projector flickering", "Projector flickers and turns off during lecture", "en"),
            ("Projector not working", "Projector shows no display from the laptop", "en"),
            ("No HDMI signal on projector", "Projector says no signal with every cable", "en"),
            ("প্রজেক্টর কাজ করছে না", "ক্লাস চলাকালীন প্রজেক্টর বন্ধ হয়ে যায়", "bn"),
            ("প্রজেক্টরে ডিসপ্লে আসে না", "ল্যাপটপ লাগালেও প্রজেক্টরে কিছু দেখায় না", "bn"),
        ],
    ),
    "printer_issue": (
        "it",
        "low",
        [
            ("Printer jammed", "The library printer has a paper jam again", "en"),
            ("Printer out of order", "Printer is not printing anything, shows error", "en"),
            ("প্রিন্টার নষ্ট", "লাইব্রেরির প্রিন্টারে কাগজ আটকে আছে", "bn"),
            ("প্রিন্ট হচ্ছে না", "প্রিন্টার এরর দেখাচ্ছে, কিছু প্রিন্ট হয় না", "bn"),
        ],
    ),
    # --------------------------------------------------------------- carpentry
    "door_lock": (
        "carpentry",
        "medium",
        [
            ("Broken door lock", "The door cannot be locked, latch is broken", "en"),
            ("Door lock jammed", "Key does not turn in the lock anymore", "en"),
            ("washroom door wont lock", "bathroom door latch broken, no privacy", "en"),
            ("দরজার লক নষ্ট", "দরজা লক করা যায় না, ছিটকিনি ভাঙা", "bn"),
            ("দরজা বন্ধ হয় না", "বাথরুমের দরজার ছিটকিনি ভেঙে গেছে", "bn"),
        ],
    ),
    "window_broken": (
        "carpentry",
        "medium",
        [
            ("Broken window glass", "Window glass is cracked and could fall", "en"),
            ("Window won't close", "Window frame is broken, rain comes inside", "en"),
            ("জানালার কাঁচ ভাঙা", "জানালার কাঁচ ফেটে গেছে, পড়ে যেতে পারে", "bn"),
            ("জানালা বন্ধ হয় না", "জানালার ফ্রেম ভাঙা, বৃষ্টির পানি ভিতরে আসে", "bn"),
        ],
    ),
    # --------------------------------------------------------------- furniture
    "broken_chair": (
        "furniture",
        "low",
        [
            ("Broken chairs", "Many chairs in the room have broken legs", "en"),
            ("Desk is damaged", "Desk surface is broken and wobbly", "en"),
            ("Bench broken", "The bench collapsed, not safe to sit", "en"),
            ("চেয়ার ভাঙা", "রুমের অনেক চেয়ারের পা ভাঙা", "bn"),
            ("বেঞ্চ নষ্ট", "বেঞ্চ নড়বড়ে, বসা নিরাপদ না", "bn"),
        ],
    ),
    "bed_broken": (
        "furniture",
        "low",
        [
            ("Bed frame broken", "The hostel bed frame cracked and sags", "en"),
            ("Broken bunk bed", "Upper bunk ladder is broken", "en"),
            ("খাট ভাঙা", "হলের খাটের কাঠ ফেটে গেছে", "bn"),
            ("বাঙ্ক বেডের সিঁড়ি ভাঙা", "উপরের খাটে ওঠার সিঁড়ি ভেঙে গেছে", "bn"),
        ],
    ),
    # ---------------------------------------------------------------- cleaning
    "garbage": (
        "cleaning",
        "medium",
        [
            (
                "Garbage not collected",
                "Dustbin is overflowing, nobody collected trash for days",
                "en",
            ),
            ("Trash overflowing", "Bins are full and garbage is everywhere in the corridor", "en"),
            ("bad smell from bins", "trash not cleared, smell is unbearable", "en"),
            ("ময়লা জমে আছে", "কয়েকদিন ধরে ডাস্টবিন পরিষ্কার হয়নি, ময়লা উপচে পড়ছে", "bn"),
            ("ডাস্টবিন ভর্তি", "করিডোরে ময়লা ছড়িয়ে আছে, গন্ধ হচ্ছে", "bn"),
        ],
    ),
    "dirty_washroom": (
        "cleaning",
        "medium",
        [
            ("Washroom very dirty", "The washroom has not been cleaned today", "en"),
            ("Unclean toilets", "Toilets are filthy and floor is slippery", "en"),
            ("বাথরুম নোংরা", "আজকে বাথরুম পরিষ্কার করা হয়নি", "bn"),
            ("টয়লেট অপরিষ্কার", "টয়লেট খুব নোংরা, মেঝে পিচ্ছিল", "bn"),
        ],
    ),
    # -------------------------------------------------------------------- pest
    "pests": (
        "pest",
        "medium",
        [
            ("Cockroaches in kitchen", "Lots of cockroaches near the food area", "en"),
            ("Rats in hostel", "Rats running around the rooms at night", "en"),
            ("Mosquito problem", "Too many mosquitoes, stagnant water nearby", "en"),
            ("তেলাপোকার উপদ্রব", "রান্নাঘরে অনেক তেলাপোকা", "bn"),
            ("ইঁদুরের উৎপাত", "রাতে রুমে ইঁদুর দৌড়াদৌড়ি করে", "bn"),
        ],
    ),
    # ------------------------------------------------------------------ safety
    "fire_extinguisher": (
        "safety",
        "high",
        [
            ("Fire extinguisher expired", "The fire extinguisher in the corridor is expired", "en"),
            ("Missing fire extinguisher", "Fire extinguisher stand is empty", "en"),
            ("অগ্নিনির্বাপক মেয়াদোত্তীর্ণ", "করিডোরের ফায়ার এক্সটিংগুইশারের মেয়াদ শেষ", "bn"),
            ("ফায়ার এক্সটিংগুইশার নেই", "অগ্নিনির্বাপক যন্ত্রটা জায়গায় নেই", "bn"),
        ],
    ),
    "lift_stuck": (
        "safety",
        "critical",
        [
            ("Lift stuck", "The elevator is stuck between floors", "en"),
            ("Elevator not working", "Lift door does not open and it makes noise", "en"),
            ("লিফট আটকে গেছে", "লিফট দুই তলার মাঝে আটকে আছে", "bn"),
            ("লিফট কাজ করছে না", "লিফটের দরজা খোলে না, শব্দ করে", "bn"),
        ],
    ),
}
