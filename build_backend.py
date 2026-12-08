import os, re, json, socket, urllib.request, urllib.parse
from datetime import datetime, timezone
socket.setdefaulttimeout(3)
from concurrent.futures import ThreadPoolExecutor
os.makedirs("data/live", exist_ok=True)
os.makedirs("data/arab", exist_ok=True)
os.makedirs("data/archive", exist_ok=True)

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

IPTV_HOST = "https://" + "iptv-org.github.io"
QURAN_HOST = "https://" + "mp3quran.net"
PHOTO_HOST = "https://" + "static." + "suratmp3.com"
FLAG_HOST = "https://" + "flagcdn.com"
ARCHIVE_HOST = "https://" + "archive.org"

def fetch_text(url):
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode('utf-8', errors='ignore')
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return ""

def load_official_logos():
    print("Loading official channel logos database...")
    logo_map = {}
    raw = fetch_text(IPTV_HOST + "/api/channels.json")
    if raw:
        try:
            channels_db = json.loads(raw)
            for item in channels_db:
                ch_id = item.get("id", "").lower()
                ch_name = item.get("name", "").lower()
                logo = item.get("logo", "")
                if logo:
                    if ch_id:
                        logo_map[ch_id] = logo
                    if ch_name:
                        logo_map[ch_name] = logo
        except Exception as e:
            print(f"Logo DB parse error: {e}")
    return logo_map

LOGO_DB = load_official_logos()
DEFAULT_LOGO = FLAG_HOST + "/w160/un.png"

def resolve_logo(tvg_id, name, current_logo):
    if current_logo and current_logo.startswith("http"):
        return current_logo
    if tvg_id and tvg_id.lower() in LOGO_DB:
        return LOGO_DB[tvg_id.lower()]
    clean_name = re.sub(r'\s*\(.*?\)|\s*\[.*?\]|\b(hd|fhd|sd|4k)\b', '', name, flags=re.IGNORECASE).strip().lower()
    if clean_name in LOGO_DB:
        return LOGO_DB[clean_name]
    return DEFAULT_LOGO
def check_stream(ch):
    try:
        req = urllib.request.Request(ch["url"], headers=HEADERS, method="HEAD")
        with urllib.request.urlopen(req, timeout=2) as resp:
            if resp.status in (200, 206, 301, 302): return ch
    except Exception:
        pass
    return None

def filter_working_channels(channels, limit=60):
    seen = set()
    res = []
    for ch in channels:
        if ch["url"] not in seen:
            seen.add(ch["url"])
            res.append(ch)
    return res[:limit]

def parse_m3u_content(content):
    channels = []
    lines = content.splitlines()
    for i in range(len(lines)):
        if lines[i].startswith("#EXTINF"):
            info = lines[i]
            url = lines[i + 1].strip() if i + 1 < len(lines) else ""
            if not url.startswith("http"):
                continue
            name = info.split(",")[-1].strip()
            tvg_id_match = re.search(r'tvg-id="([^"]*)"', info)
            logo_match = re.search(r'tvg-logo="([^"]*)"', info)
            group_match = re.search(r'group-title="([^"]*)"', info)
            
            tvg_id = tvg_id_match.group(1) if tvg_id_match else ""
            raw_logo = logo_match.group(1) if logo_match else ""
            final_logo = resolve_logo(tvg_id, name, raw_logo)
            
            channels.append({
                "name": name,
                "logo": final_logo,
                "group": group_match.group(1).lower() if group_match else "",
                "url": url
            })
    return channels

def prioritize_channels(channels, priority_keywords):
    high_priority = []
    normal = []
    for ch in channels:
        name_low = ch["name"].lower()
        if any(kw in name_low for kw in priority_keywords):
            high_priority.append(ch)
        else:
            normal.append(ch)
    return high_priority + normal



def build_quran():
    print("Building Quran data...")
    suwar_raw = fetch_text(QURAN_HOST + "/api/v3/suwar?language=ar")
    suwar_map = {}
    if suwar_raw:
        for s in json.loads(suwar_raw).get("suwar", []):
            suwar_map[s["id"]] = s["name"]

    target_reciters = [
        {"id": 123, "name": "مشاري راشد العفاسي",  "photo": PHOTO_HOST + "/pics/reciters/thumbs/15_600_600.jpg"},
        {"id": 51,  "name": "عبدالباسط عبدالصمد",  "photo": PHOTO_HOST + "/pics/reciters/thumbs/1_600_600.jpg"},
        {"id": 112, "name": "محمد صديق المنشاوي",  "photo": PHOTO_HOST + "/pics/reciters/thumbs/4_600_600.jpg"},
        {"id": 118, "name": "محمود خليل الحصري",   "photo": PHOTO_HOST + "/pics/reciters/thumbs/5_600_600.jpg"},
        {"id": 54,  "name": "عبدالرحمن السديس",    "photo": PHOTO_HOST + "/pics/reciters/thumbs/14_600_600.jpg"},
        {"id": 31,  "name": "سعود الشريم",         "photo": PHOTO_HOST + "/pics/reciters/thumbs/13_600_600.jpg"},
        {"id": 102, "name": "ماهر المعيقلي",       "photo": PHOTO_HOST + "/pics/reciters/thumbs/16_600_600.jpg"},
        {"id": 30,  "name": "سعد الغامدي",         "photo": PHOTO_HOST + "/pics/reciters/thumbs/12_600_600.jpg"},
        {"id": 92,  "name": "ياسر الدوسري",        "photo": PHOTO_HOST + "/pics/reciters/thumbs/23_600_600.jpg"},
        {"id": 107, "name": "ناصر القطامي",        "photo": PHOTO_HOST + "/pics/reciters/thumbs/24_600_600.jpg"}
    ]

    reciters_raw = fetch_text(QURAN_HOST + "/api/v3/reciters?language=ar")
    api_reciters = json.loads(reciters_raw).get("reciters", []) if reciters_raw else []
    
    final_reciters = []
    for target in target_reciters:
        match = next((r for r in api_reciters if r["id"] == target["id"]), None)
        if match and match.get("moshaf"):
            moshaf = next((m for m in match["moshaf"] if m.get("surah_total") == 114), match["moshaf"][0])
            server = moshaf["server"]
            
            ajza_list = []
          # قائمة السور الـ 114 بالتشكيل وعدد الآيات والعنوان الترتيبي بالكلمات
SURAH_114_FULL = [
    (1, "الجزء الأول", "سُورَةُ ٱلْفَاتِحَةِ", "7 آية"),
    (2, "الجزء الثاني", "سُورَةُ البَقَرَةِ", "286 آية"),
    (3, "الجزء الثالث", "سُورَةُ آلِ عِمْرَانَ", "200 آية"),
    (4, "الجزء الرابع", "سُورَةُ النِّسَاءِ", "176 آية"),
    (5, "الجزء الخامس", "سُورَةُ المَائـِدَةِ", "120 آية"),
    (6, "الجزء السادس", "سُورَةُ الأَنْعَامِ", "165 آية"),
    (7, "الجزء السابع", "سُورَةُ الأَعْرَافِ", "206 آية"),
    (8, "الجزء الثامن", "سُورَةُ الأَنفَالِ", "75 آية"),
    (9, "الجزء التاسع", "سُورَةُ التَّوْبَةِ", "129 آية"),
    (10, "الجزء العاشر", "سُورَةُ يُونُسَ", "109 آية"),
    (11, "الجزء الحادي عشر", "سُورَةُ هُودٍ", "123 آية"),
    (12, "الجزء الثاني عشر", "سُورَةُ يُوسُفَ", "111 آية"),
    (13, "الجزء الثالث عشر", "سُورَةُ الرَّعْدِ", "43 آية"),
    (14, "الجزء الرابع عشر", "سُورَةُ إِبْرَاهِيمَ", "52 آية"),
    (15, "الجزء الخامس عشر", "سُورَةُ الحِجْرِ", "99 آية"),
    (16, "الجزء السادس عشر", "سُورَةُ النَّحْلِ", "128 آية"),
    (17, "الجزء السابع عشر", "سُورَةُ الإِسْرَاءِ", "111 آية"),
    (18, "الجزء الثامن عشر", "سُورَةُ الكَهْفِ", "110 آية"),
    (19, "الجزء التاسع عشر", "سُورَةُ مَرْيَمَ", "98 آية"),
    (20, "الجزء العشرون", "سُورَةُ طه", "135 آية"),
    (21, "الجزء الحادي والعشرون", "سُورَةُ الأَنبِيَاءِ", "112 آية"),
    (22, "الجزء الثاني والعشرون", "سُورَةُ الحَجِّ", "78 آية"),
    (23, "الجزء الثالث والعشرون", "سُورَةُ المُؤْمِنُونَ", "118 آية"),
    (24, "الجزء الرابع والعشرون", "سُورَةُ النُّورِ", "64 آية"),
    (25, "الجزء الخامس والعشرون", "سُورَةُ الفُرْقَانِ", "77 آية"),
    (26, "الجزء السادس والعشرون", "سُورَةُ الشُّعَرَاءِ", "227 آية"),
    (27, "الجزء السابع والعشرون", "سُورَةُ النَّمْلِ", "93 آية"),
    (28, "الجزء الثامن والعشرون", "سُورَةُ القَصَصِ", "88 آية"),
    (29, "الجزء التاسع والعشرون", "سُورَةُ العَنكَبُوتِ", "69 آية"),
    (30, "الجزء الثلاثون", "سُورَةُ الرُّومِ", "60 آية"),
    (31, "الجزء الحادي والثلاثون", "سُورَةُ لُقْمَانَ", "34 آية"),
    (32, "الجزء الثاني والثلاثون", "سُورَةُ السَّجْدَةِ", "30 آية"),
    (33, "الجزء الثالث والثلاثون", "سُورَةُ الأَحْزَابِ", "73 آية"),
    (34, "الجزء الرابع والثلاثون", "سُورَةُ سَبَإٍ", "54 آية"),
    (35, "الجزء الخامس والثلاثون", "سُورَةُ فَاطِرٍ", "45 آية"),
    (36, "الجزء السادس والثلاثون", "سُورَةُ يسٓ", "83 آية"),
    (37, "الجزء السابع والثلاثون", "سُورَةُ الصَّافَّاتِ", "182 آية"),
    (38, "الجزء الثامن والثلاثون", "سُورَةُ صٓ", "88 آية"),
    (39, "الجزء التاسع والثلاثون", "سُورَةُ الزُّمَرِ", "75 آية"),
    (40, "الجزء الأربعون", "سُورَةُ غَافِرٍ", "85 آية"),
    (41, "الجزء الحادي والأربعون", "سُورَةُ فُصِّلَتْ", "54 آية"),
    (42, "الجزء الثاني والأربعون", "سُورَةُ الشُّورَىٰ", "53 آية"),
    (43, "الجزء الثالث والأربعون", "سُورَةُ الزُّخْرُفِ", "89 آية"),
    (44, "الجزء الرابع والأربعون", "سُورَةُ الدُّخَانِ", "59 آية"),
    (45, "الجزء الخامس والأربعون", "سُورَةُ الجَاثِيَةِ", "37 آية"),
    (46, "الجزء السادس والأربعون", "سُورَةُ الأَحْقَافِ", "35 آية"),
    (47, "الجزء السابع والأربعون", "سُورَةُ مُحَمَّدٍ", "38 آية"),
    (48, "الجزء الثامن والأربعون", "سُورَةُ الفَتْحِ", "29 آية"),
    (49, "الجزء التاسع والأربعون", "سُورَةُ الحُجُرَاتِ", "18 آية"),
    (50, "الجزء الخمسون", "سُورَةُ قٓ", "45 آية"),
    (51, "الجزء الحادي والخمسون", "سُورَةُ الذَّارِيَاتِ", "60 آية"),
    (52, "الجزء الثاني والخمسون", "سُورَةُ الطُّورِ", "49 آية"),
    (53, "الجزء الثالث والخمسون", "سُورَةُ النَّجْمِ", "62 آية"),
    (54, "الجزء الرابع والخمسون", "سُورَةُ القَمَرِ", "55 آية"),
    (55, "الجزء الخامس والخمسون", "سُورَةُ الرَّحْمَٰن", "78 آية"),
    (56, "الجزء السادس والخمسون", "سُورَةُ الوَاقِعَةِ", "96 آية"),
    (57, "الجزء السابع والخمسون", "سُورَةُ الحَدِيدِ", "29 آية"),
    (58, "الجزء الثامن والخمسون", "سُورَةُ المُجَادلَةِ", "22 آية"),
    (59, "الجزء التاسع والخمسون", "سُورَةُ الحَشْرِ", "24 آية"),
    (60, "الجزء الستون", "سُورَةُ المُمْتَحنَةِ", "13 آية"),
    (61, "الجزء الحادي والستون", "سُورَةُ الصَّفِّ", "14 آية"),
    (62, "الجزء الثاني والستون", "سُورَةُ الجُمُعَةِ", "11 آية"),
    (63, "الجزء الثالث والستون", "سُورَةُ المُنَافِقُونَ", "11 آية"),
    (64, "الجزء الرابع والستون", "سُورَةُ التَّغَابُنِ", "18 آية"),
    (65, "الجزء الخامس والستون", "سُورَةُ الطَّلَاقِ", "12 آية"),
    (66, "الجزء السادس والستون", "سُورَةُ التَّحْرِيمِ", "12 آية"),
    (67, "الجزء السابع والستون", "سُورَةُ المُلْكِ", "30 آية"),
    (68, "الجزء الثامن والستون", "سُورَةُ القَلَمِ", "52 آية"),
    (69, "الجزء التاسع والستون", "سُورَةُ الحَاقَّةِ", "52 آية"),
    (70, "الجزء السبعون", "سُورَةُ المَعَارِجِ", "44 آية"),
    (71, "الجزء الحادي والسبعون", "سُورَةُ نُوحٍ", "28 آية"),
    (72, "الجزء الثاني والسبعون", "سُورَةُ الجِنِّ", "28 آية"),
    (73, "الجزء الثالث والسبعون", "سُورَةُ المُزَّمِّلِ", "20 آية"),
    (74, "الجزء الرابع والسبعون", "سُورَةُ المُدَّثِّرِ", "56 آية"),
    (75, "الجزء الخامس والسبعون", "سُورَةُ القِيَامَةِ", "40 آية"),
    (76, "الجزء السادس والسبعون", "سُورَةُ الإِنسَانِ", "31 آية"),
    (77, "الجزء السابع والسبعون", "سُورَةُ المُرْسَلَاتِ", "50 آية"),
    (78, "الجزء الثامن والسبعون", "سُورَةُ النَّبَإِ", "40 آية"),
    (79, "الجزء التاسع والسبعون", "سُورَةُ النَّازِعَاتِ", "46 آية"),
    (80, "الجزء الثمانون", "سُورَةُ عَبَسَ", "42 آية"),
    (81, "الجزء الحادي والثمانون", "سُورَةُ التَّكْوِيرِ", "29 آية"),
    (82, "الجزء الثاني والثمانون", "سُورَةُ الانفِطَارِ", "19 آية"),
    (83, "الجزء الثالث والثمانون", "سُورَةُ المُطَفِّفِينَ", "36 آية"),
    (84, "الجزء الرابع والثمانون", "سُورَةُ الانشِقَاقِ", "25 آية"),
    (85, "الجزء الخامس والثمانون", "سُورَةُ البُرُوجِ", "22 آية"),
    (86, "الجزء السادس والثمانون", "سُورَةُ الطَّارِقِ", "17 آية"),
    (87, "الجزء السابع والثمانون", "سُورَةُ الأَعْلَىٰ", "19 آية"),
    (88, "الجزء الثامن والثمانون", "سُورَةُ الغَاشِيَةِ", "26 آية"),
    (89, "الجزء التاسع والثمانون", "سُورَةُ الفَجْرِ", "30 آية"),
    (90, "الجزء التسعون", "سُورَةُ البَلَدِ", "20 آية"),
    (91, "الجزء الحادي والتسعون", "سُورَةُ الشَّمْسِ", "15 آية"),
    (92, "الجزء الثاني والتسعون", "سُورَةُ اللَّيْلِ", "21 آية"),
    (93, "الجزء الثالث والتسعون", "سُورَةُ الضُّحَىٰ", "11 آية"),
    (94, "الجزء الرابع والتسعون", "سُورَةُ الشَّرْحِ", "8 آية"),
    (95, "الجزء الخامس والتسعون", "سُورَةُ التِّينِ", "8 آية"),
    (96, "الجزء السادس والتسعون", "سُورَةُ العَلَقِ", "19 آية"),
    (97, "الجزء السابع والتسعون", "سُورَةُ القَدْرِ", "5 آية"),
    (98, "الجزء الثامن والتسعون", "سُورَةُ البَيِّنَةِ", "8 آية"),
    (99, "الجزء التاسع والتسعون", "سُورَةُ الزَّلْزَلَةِ", "8 آية"),
    (100, "الجزء المئة", "سُورَةُ العَادِيَاتِ", "11 آية"),
    (101, "الجزء الحادي بعد المئة", "سُورَةُ القَارِعَةِ", "11 آية"),
    (102, "الجزء الثاني بعد المئة", "سُورَةُ التَّكَاثُرِ", "8 آية"),
    (103, "الجزء الثالث بعد المئة", "سُورَةُ العَصْرِ", "3 آية"),
    (104, "الجزء الرابع بعد المئة", "سُورَةُ الهُمَزَةِ", "9 آية"),
    (105, "الجزء الخامس بعد المئة", "سُورَةُ الفِيلِ", "5 آية"),
    (106, "الجزء السادس بعد المئة", "سُورَةُ قُرَيْشٍ", "4 آية"),
    (107, "الجزء السابع بعد المئة", "سُورَةُ المَاعُونِ", "7 آية"),
    (108, "الجزء الثامن بعد المئة", "سُورَةُ الكَوْثَرِ", "3 آية"),
    (109, "الجزء التاسع بعد المئة", "سُورَةُ الكَافِرُونَ", "6 آية"),
    (110, "الجزء العاشر بعد المئة", "سُورَةُ النَّصْرِ", "3 آية"),
    (111, "الجزء الحادي عشر بعد المئة", "سُورَةُ المَسَدِ", "5 آية"),
    (112, "الجزء الثاني عشر بعد المئة", "سُورَةُ الإِخْلَاصِ", "4 آية"),
    (113, "الجزء الثالث عشر بعد المئة", "سُورَةُ الفَلَقِ", "5 آية"),
    (114, "الجزء الرابع عشر بعد المئة", "سُورَةُ النَّاسِ", "6 آية")
]

def build_quran():
    reciters_list = [
        {"id": 123, "name": "مشاري راشد العفاسي"},
        {"id": 51,  "name": "عبدالباسط عبدالصمد"},
        {"id": 112, "name": "محمد صديق المنشاوي"},
        {"id": 118, "name": "محمود خليل الحصري"},
        {"id": 54,  "name": "عبدالرحمن السديس"},
        {"id": 31,  "name": "سعود الشريم"},
        {"id": 102, "name": "ماهر المعيقلي"},
        {"id": 30,  "name": "سعد الغامدي"},
        {"id": 92,  "name": "ياسر الدوسري"},
        {"id": 107, "name": "ناصر القطامي"}
    ]
    reciters_raw = fetch_text(QURAN_HOST + "/api/v3/reciters?language=ar")
    api_reciters = json.loads(reciters_raw).get("reciters", []) if reciters_raw else []
    final_reciters = []
    
    for t in reciters_list:
        match = next((r for r in api_reciters if r["id"] == t["id"]), None)
        if match and match.get("moshaf"):
            moshaf = next((m for m in match["moshaf"] if m.get("surah_total") == 114), match["moshaf"][0])
            srv = moshaf["server"]
            
            surahs_items = []
            for num, part_label, surah_title, ayah_count in SURAH_114_FULL:
                surahs_items.append({
                    "number": num,
                    "part_label": part_label,
                    "name": surah_title,
                    "ayah_count": ayah_count,
                    "url": f"{srv}{str(num).zfill(3)}.mp3"
                })
                
            final_reciters.append({
                "id": t["id"],
                "name": t["name"],
                "moshaf_name": moshaf["name"],
                "items": surahs_items
            })
            
    with open("data/quran.json", "w", encoding="utf-8") as f:
        json.dump({"reciters": final_reciters}, f, ensure_ascii=False, indent=2)

ARAB_COUNTRIES = [
{"code": "sy", "name": "سوريا",     "flag": FLAG_HOST + "/w160/sy.png"},
{"code": "sa", "name": "السعودية",  "flag": FLAG_HOST + "/w160/sa.png"},
{"code": "eg", "name": "مصر",       "flag": FLAG_HOST + "/w160/eg.png"},
{"code": "lb", "name": "لبنان",     "flag": FLAG_HOST + "/w160/lb.png"},
{"code": "ps", "name": "فلسطين",    "flag": FLAG_HOST + "/w160/ps.png"},
{"code": "iq", "name": "العراق",    "flag": FLAG_HOST + "/w160/iq.png"},
{"code": "jo", "name": "الأردن",    "flag": FLAG_HOST + "/w160/jo.png"},
{"code": "bh", "name": "البحرين",   "flag": FLAG_HOST + "/w160/bh.png"},
{"code": "ae", "name": "الإمارات",  "flag": FLAG_HOST + "/w160/ae.png"},
{"code": "qa", "name": "قطر",       "flag": FLAG_HOST + "/w160/qa.png"},
{"code": "sd", "name": "السودان",   "flag": FLAG_HOST + "/w160/sd.png"},
{"code": "ye", "name": "اليمن",     "flag": FLAG_HOST + "/w160/ye.png"}
]
def build_arab_countries():
    print("Building Arab Countries channels...")
    for country in ARAB_COUNTRIES:
        code = country["code"]
        url = f"{IPTV_HOST}/iptv/countries/{code}.m3u"
        raw = fetch_text(url)
        parsed = parse_m3u_content(raw)
        working = filter_working_channels(parsed, limit=60)
        clean_list = [{"name": c["name"], "logo": c["logo"], "url": c["url"]} for c in working]
        with open(f"data/arab/{code}.json", "w", encoding="utf-8") as f:
            json.dump({
            "country": country["name"],
            "flag": country["flag"],
            "channels": clean_list
            }, f, ensure_ascii=False, indent=2)
def build_categories():
    print("Building Specialized Categories...")
    ara_channels = parse_m3u_content(fetch_text(IPTV_HOST + "/iptv/languages/ara.m3u"))
    eng_channels = parse_m3u_content(fetch_text(IPTV_HOST + "/iptv/languages/eng.m3u"))
    tur_channels = parse_m3u_content(fetch_text(IPTV_HOST + "/iptv/languages/tur.m3u"))
    eur_channels = parse_m3u_content(fetch_text(IPTV_HOST + "/iptv/regions/eur.m3u"))
    all_pool = ara_channels + eng_channels
    categories_rules = {
    "islamic": {
    "name": "إسلامية",
    "pool": all_pool,
    "keywords": ["religious", "islam", "quran", "sunnah", "قرآن", "سنة", "إقرأ", "الرسالة", "المجد", "الناس", "الرحمة", "مكة", "المدينة", "هدى", "huda"],
    "priority": ["مكة", "المدينة", "قرآن", "إقرأ", "الرسالة", "المجد"],
    "limit": 60
    },
    "news": {
    "name": "الأخبار",
    "pool": all_pool,
    "keywords": ["news", "أخبار", "الإخبارية", "الجزيرة", "العربية", "الحدث", "سكاي", "bbc", "cnn", "france 24", "rt", "الشرق", "الميادين", "الغد"],
    "priority": ["الجزيرة", "jazeera", "العربية", "alarabiya", "الحدث", "hadath"],
    "limit": 55
    },
    "kids": {
    "name": "أطفال",
    "pool": all_pool,
    "keywords": ["kids", "animation", "cartoon", "spacetoon", "mbc3", "أطفال", "طيور الجنة", "كراميش", "ماجد", "سمسم", "براعم", "جيم", "روضة", "المجد للأطفال"],
    "priority": ["سبيستون", "spacetoon", "mbc 3", "mbc3", "ماجد", "majid", "طيور", "سمسم"],
    "limit": 25
    },
    "series": {
    "name": "مسلسلات",
    "pool": ara_channels + tur_channels + eng_channels,
    "keywords": ["series", "drama", "دراما", "مسلسلات", "حكايات", "روتانا دراما", "mbc دراما", "dizi", "النهار دراما", "صدى البلد دراما"],
    "priority": ["دراما", "drama", "مسلسلات", "series"],
    "limit": 55
    },
    "movies": {
    "name": "أفلام",
    "pool": all_pool,
    "keywords": ["movies", "cinema", "aflam", "أفلام", "سينما", "روتانا سينما", "mbc 2", "mbc max", "action", "mix", "سيما"],
    "priority": ["روتانا سينما", "rotana cinema", "mbc 2", "mbc2", "أفلام", "aflam"],
    "limit": 55
    },
    "documentary": {
    "name": "وثائقيات",
    "pool": all_pool,
    "keywords": ["documentary", "وثائقية", "الجزيرة الوثائقية", "ناشونال", "national geographic", "discovery", "history", "الشرق الوثائقية", "العربية الوثائقية", "quest"],
    "priority": ["الجزيرة الوثائقية", "الوثائقية", "national", "discovery"],
    "limit": 50
    },
    "lifestyle": {
    "name": "سيدتي",
    "pool": all_pool,
    "keywords": ["cooking", "food", "lifestyle", "طبخ", "فتافيت", "سفرة", "cbc sofra", "الأسرة", "المنزل", "home", "kitchen", "سميرة", "samira"],
    "priority": ["فتافيت", "fatafeat", "سفرة", "sofra", "سميرة", "samira", "طبخ", "food"],
    "limit": 40
    },
    "europe": {
    "name": "قنوات أجنبية (الاتحاد الأوروبي)",
    "pool": eur_channels,
    "keywords": ["news", "entertainment", "music", "general", "tv", "hd", "arte", "france", "zdf", "rai", "tv5", "euronews"],
    "priority": ["euronews", "arte", "france 24", "zdf", "rai", "tv5"],
    "limit": 60
    }
    }
    for cat_id, rule in categories_rules.items():
        matched = []
        for ch in rule["pool"]:
            text_to_search = f"{ch['name'].lower()} {ch['group']}"
            if any(kw in text_to_search for kw in rule["keywords"]):
                matched.append(ch)
            ordered = prioritize_channels(matched, rule["priority"])
            working = filter_working_channels(ordered, limit=rule["limit"])
            clean_list = [{"name": c["name"], "logo": c["logo"], "url": c["url"]} for c in working]
            with open(f"data/live/{cat_id}.json", "w", encoding="utf-8") as f:
                json.dump({"id": cat_id, "name": rule["name"], "channels": clean_list}, f, ensure_ascii=False, indent=2)
def build_sports():                
    print("Building Custom Sports Category...")
    img_host = "https://i." + "https://imgur.com"
    bein_logos = {
        "BEIN-1": img_host + "Vtk2cGI.png",
        "BEIN-2": img_host + "vUJZSvs.png",
        "BEIN-3": img_host + "UYSMao3.png",
        "BEIN-4": img_host + "vwAgJNi.png",
        "BEIN-5": img_host + "2Rha5aY.png",
        "BEIN-6": img_host + "0wBdLYb.png",
        "BEIN-7": img_host + "iODFwZi.png",
        "BEIN-8": img_host + "CaFEyVn.png"
    }
    default_bein_logo = img_host + "RLrMBlm.png"
    stream_host = "https://" + "arena-score.fun/api/stream/live/sports/play.m3u8?r=1&cat=bein&"

    raw_items = [
        ("BEIN-1",   "ci=23&si=2"),
        ("BEIN-1-",  "ci=23&si=1"),
        ("BEIN-1--", "ci=23&si=0"),
        ("BEIN-2",   "ci=0&si=2"),
        ("BEIN-2-",  "ci=0&si=1"),
        ("BEIN-2--", "ci=0&si=0"),
        ("BEIN-2---","ci=0"),
        ("BEIN-3",   "ci=1&si=2"),
        ("BEIN-3-",  "ci=1&si=1"),
        ("BEIN-3--", "ci=1&si=0"),
        ("BEIN-4",   "ci=2&si=1"),
        ("BEIN-4-",  "ci=2&si=0"),
        ("BEIN-5",   "ci=3&si=1"),
        ("BEIN-5-",  "ci=3&si=0"),
        ("BEIN-6",   "ci=4&si=1"),
        ("BEIN-6-",  "ci=4&si=0"),
        ("BEIN-7",   "ci=5&si=0"),
        ("BEIN-8",   "ci=6&si=0")
    ]

    sports_channels = []
    for name, query in raw_items:
        base_name = name.rstrip("-")
        sports_channels.append({
            "name": name,
            "logo": bein_logos.get(base_name, default_bein_logo),
            "url": stream_host + query
        })

    with open("data/live/sports.json", "w", encoding="utf-8") as f:
        json.dump({"id": "sports", "name": "الرياضة", "channels": sports_channels}, f, ensure_ascii=False, indent=2)
        
def fetch_archive_collection(query, rows=30):
    encoded_q = urllib.parse.quote(query)
    url = (
    f"{ARCHIVE_HOST}/advancedsearch.php?q={encoded_q}"
    f"&fl[]=identifier&fl[]=title&fl[]=description&fl[]=year"
    f"&sort[]=downloads+desc&rows={rows}&page=1&output=json"
    )
    raw = fetch_text(url)
    items = []
    if not raw:
        return items
    try:
        docs = json.loads(raw).get("response", {}).get("docs", [])
        for doc in docs:
            ident = doc.get("identifier")
            if not ident:
                continue
            title = doc.get("title", ident)
            if isinstance(title, list):
                title = title[0]
            desc = doc.get("description", "")
            if isinstance(desc, list):
                desc = " ".join(desc)
            poster = f"{ARCHIVE_HOST}/services/img/{ident}"
            stream_url = f"{ARCHIVE_HOST}/download/{ident}/{ident}.mp4"
            items.append({
            "id": ident,
            "title": title,
            "year": doc.get("year", ""),
            "description": desc[:250] + "..." if len(desc) > 250 else desc,
            "poster": poster,
            "url": stream_url
            })
    except Exception as e:
        print(f"Archive parse error for {query}: {e}")
        return items
def build_archive():
    print("Building Archive.org VOD sections...")
    archive_sections = {
    "documentaries": {
    "name": "وثائقيات محفوظة",
    "query": 'mediatype:(movies) AND (subject:"documentary" OR title:"وثائقي" OR subject:"الجزيرة الوثائقية")'
    },
    "arabic_movies": {
    "name": "أفلام عربية كلاسيكية",
    "query": 'mediatype:(movies) AND (language:"Arabic" OR title:"فيلم عربي")'
    },
    "foreign_movies": {
    "name": "أفلام أجنبية",
    "query": 'mediatype:(movies) AND collection:(feature_films)'
    },
    "kids_archive": {
    "name": "برامج وكرتون أطفال",
    "query": 'mediatype:(movies) AND (subject:"cartoon" OR subject:"animation" OR title:"كرتون")'
    },
    "sports_archive": {
    "name": "مباريات وملخصات رياضية",
    "query": 'mediatype:(movies) AND (subject:"football" OR subject:"world cup" OR title:"مباراة")'
    }
    }
    for sec_id, info in archive_sections.items():
        vod_items = fetch_archive_collection(info["query"], rows=30)
        with open(f"data/archive/{sec_id}.json", "w", encoding="utf-8") as f:
            json.dump({"id": sec_id, "name": info["name"], "items": vod_items}, f, ensure_ascii=False, indent=2)
def build_index():
    index_data = {
    "last_updated": datetime.now(timezone.utc).isoformat(),
    "sections": [
    {"id": "quran",       "name": "القرآن الكريم", "type": "quran",          "endpoint": "data/quran.json"},
    {"id": "islamic",     "name": "إسلامية",       "type": "live",           "endpoint": "data/live/islamic.json"},
    {"id": "news",        "name": "الأخبار",       "type": "live",           "endpoint": "data/live/news.json"},
    {
    "id": "arab",
    "name": "قنوات عربية",
    "type": "sub_categories",
    "sub_items": [
    {"id": c["code"], "name": c["name"], "flag": c["flag"], "endpoint": f"data/arab/{c['code']}.json"}
    for c in ARAB_COUNTRIES
    ]
    },
    {"id": "europe",      "name": "قنوات أجنبية",  "type": "live",           "endpoint": "data/live/europe.json"},
    {"id": "series",      "name": "مسلسلات",       "type": "live",           "endpoint": "data/live/series.json"},
    {"id": "sports",      "name": "الرياضة",       "type": "live",           "endpoint": "data/live/sports.json"},
    {"id": "kids",        "name": "أطفال",         "type": "live",           "endpoint": "data/live/kids.json"},
    {"id": "movies",      "name": "أفلام",         "type": "live",           "endpoint": "data/live/movies.json"},
    {"id": "documentary", "name": "وثائقيات",      "type": "live",           "endpoint": "data/live/documentary.json"},
    {"id": "lifestyle",   "name": "سيدتي",         "type": "live",           "endpoint": "data/live/lifestyle.json"},
    {
    "id": "archive",
    "name": "أرشيف",
    "type": "vod_categories",
    "sub_items": [
    {"id": "documentaries",  "name": "وثائقيات محفوظة",        "endpoint": "data/archive/documentaries.json"},
    {"id": "arabic_movies",  "name": "أفلام عربية كلاسيكية",   "endpoint": "data/archive/arabic_movies.json"},
    {"id": "foreign_movies", "name": "أفلام أجنبية",           "endpoint": "data/archive/foreign_movies.json"},
    {"id": "kids_archive",   "name": "برامج وكرتون أطفال",     "endpoint": "data/archive/kids_archive.json"},
    {"id": "sports_archive", "name": "مباريات وملخصات رياضية", "endpoint": "data/archive/sports_archive.json"}
    ]
    }
    ]
    }
    with open("data/index.json", "w", encoding="utf-8") as f:
        json.dump(index_data, f, ensure_ascii=False, indent=2)
if __name__ == "__main__":
    build_quran()
    build_arab_countries()
    build_categories()
    build_archive()
    build_index()
    build_sports()
    print("All JSON files generated successfully!")
