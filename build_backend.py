import os
import re
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor

os.makedirs("data/live", exist_ok=True)
os.makedirs("data/arab", exist_ok=True)
os.makedirs("data/archive", exist_ok=True)

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

IPTV_HOST = "https://" + "iptv-org.github.io"
QURAN_HOST = "https://" + "mp3quran.net"
PHOTO_HOST = "https://" + "://suratmp3.com"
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
DEFAULT_LOGO = "https://" + "://githubusercontent.com"

def resolve_logo(tvg_id, name, current_logo):
    if current_logo and current_logo.startswith("http"):
        return current_logo
    if tvg_id and tvg_id.lower() in LOGO_DB:
        return LOGO_DB[tvg_id.lower()]
    clean_name = re.sub(r'\s*\(.*?\)|\s*\[.*?\]|\b(hd|fhd|sd|4k)\b', '', name, flags=re.IGNORECASE).strip().lower()
    if clean_name in LOGO_DB:
        return LOGO_DB[clean_name]
    return DEFAULT_LOGO

def check_stream(channel):
    try:
        req = urllib.request.Request(channel["url"], headers=HEADERS)
        with urllib.request.urlopen(req, timeout=4) as resp:
            if resp.status == 200:
                return channel
    except Exception:
        pass
    return None

def filter_working_channels(channels, limit=60):
    seen_urls = set()
    unique_channels = []
    for ch in channels:
        if ch["url"] not in seen_urls:
            seen_urls.add(ch["url"])
            unique_channels.append(ch)
            
    candidates = unique_channels[:limit + 35]
    with ThreadPoolExecutor(max_workers=25) as executor:
        working = list(filter(None, executor.map(check_stream, candidates)))
    return working[:limit]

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

JUZ_30_DATA = [
    {"juz": 1,  "name": "الجزء 1",  "start": "الفاتحة: 1",     "end": "البقرة: 141",    "surahs": [1, 2]},
    {"juz": 2,  "name": "الجزء 2",  "start": "البقرة: 142",    "end": "البقرة: 252",    "surahs": [2]},
    {"juz": 3,  "name": "الجزء 3",  "start": "البقرة: 253",    "end": "آل عمران: 92",   "surahs": [2, 3]},
    {"juz": 4,  "name": "الجزء 4",  "start": "آل عمران: 93",   "end": "النساء: 23",     "surahs": [3, 4]},
    {"juz": 5,  "name": "الجزء 5",  "start": "النساء: 24",     "end": "النساء: 147",    "surahs": [4]},
    {"juz": 6,  "name": "الجزء 6",  "start": "النساء: 148",    "end": "المائدة: 81",    "surahs": [4, 5]},
    {"juz": 7,  "name": "الجزء 7",  "start": "المائدة: 82",    "end": "الأنعام: 110",   "surahs": [5, 6]},
    {"juz": 8,  "name": "الجزء 8",  "start": "الأنعام: 111",   "end": "الأعراف: 87",    "surahs": [6, 7]},
    {"juz": 9,  "name": "الجزء 9",  "start": "الأعراف: 88",    "end": "الأنفال: 40",    "surahs": [7, 8]},
    {"juz": 10, "name": "الجزء 10", "start": "الأنفال: 41",    "end": "التوبة: 92",     "surahs": [8, 9]},
    {"juz": 11, "name": "الجزء 11", "start": "التوبة: 93",     "end": "هود: 5",         "surahs": [9, 10, 11]},
    {"juz": 12, "name": "الجزء 12", "start": "هود: 6",         "end": "يوسف: 52",       "surahs": [11, 12]},
    {"juz": 13, "name": "الجزء 13", "start": "يوسف: 53",       "end": "إبراهيم: 52",    "surahs": [12, 13, 14]},
    {"juz": 14, "name": "الجزء 14", "start": "الحجر: 1",       "end": "النحل: 128",     "surahs": [15, 16]},
    {"juz": 15, "name": "الجزء 15", "start": "الإسراء: 1",     "end": "الكهف: 74",      "surahs": [17, 18]},
    {"juz": 16, "name": "الجزء 16", "start": "الكهف: 75",      "end": "طه: 135",        "surahs": [18, 19, 20]},
    {"juz": 17, "name": "الجزء 17", "start": "الأنبياء: 1",    "end": "الحج: 78",       "surahs": [21, 22]},
    {"juz": 18, "name": "الجزء 18", "start": "المؤمنون: 1",    "end": "الفرقان: 20",    "surahs": [23, 24, 25]},
    {"juz": 19, "name": "الجزء 19", "start": "الفرقان: 21",    "end": "النمل: 55",      "surahs": [25, 26, 27]},
    {"juz": 20, "name": "الجزء 20", "start": "النمل: 56",      "end": "العنكبوت: 45",   "surahs": [27, 28, 29]},
    {"juz": 21, "name": "الجزء 21", "start": "العنكبوت: 46",   "end": "الأحزاب: 30",    "surahs": [29, 30, 31, 32, 33]},
    {"juz": 22, "name": "الجزء 22", "start": "الأحزاب: 31",    "end": "يس: 27",         "surahs": [33, 34, 35, 36]},
    {"juz": 23, "name": "الجزء 23", "start": "يس: 28",         "end": "الزمر: 31",      "surahs": [36, 37, 38, 39]},
    {"juz": 24, "name": "الجزء 24", "start": "الزمر: 32",      "end": "فصلت: 46",       "surahs": [39, 40, 41]},
    {"juz": 25, "name": "الجزء 25", "start": "فصلت: 47",       "end": "الجاثية: 37",    "surahs": [41, 42, 43, 44, 45]},
    {"juz": 26, "name": "الجزء 26", "start": "الأحقاف: 1",     "end": "الذاريات: 30",   "surahs": [46, 47, 48, 49, 50, 51]},
    {"juz": 27, "name": "الجزء 27", "start": "الذاريات: 31",   "end": "الحديد: 29",     "surahs": [51, 52, 53, 54, 55, 56, 57]},
    {"juz": 28, "name": "الجزء 28", "start": "المجادلة: 1",    "end": "التحريم: 12",    "surahs": [58, 59, 60, 61, 62, 63, 64, 65, 66]},
    {"juz": 29, "name": "الجزء 29", "start": "الملك: 1",       "end": "المرسلات: 50",   "surahs": list(range(67, 78))},
    {"juz": 30, "name": "الجزء 30", "start": "النبأ: 1",       "end": "الناس: 6",       "surahs": list(range(78, 115))}
]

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
            for juz_info in JUZ_30_DATA:
                juz_tracks = []
                for s_num in juz_info["surahs"]:
                    juz_tracks.append({
                        "surah_number": s_num,
                        "surah_name": suwar_map.get(s_num, f"???? {s_num}"),
                        "url": f"{server}{str(s_num).zfill(3)}.mp3"
                    })
                ajza_list.append({
                    "juz_number": juz_info["juz"],
                    "juz_name": juz_info["name"],
                    "start_ayah": juz_info["start"],
                    "end_ayah": juz_info["end"],
                    "tracks": juz_tracks
                })

            all_surahs = []
            for s_num in range(1, 115):
                all_surahs.append({
                    "number": s_num,
                    "name": suwar_map.get(s_num, f"???? {s_num}"),
                    "url": f"{server}{str(s_num).zfill(3)}.mp3"
                })
            final_reciters.append({
                "id": target["id"],
                "name": target["name"],
                "photo": target["photo"],
                "moshaf_name": moshaf["name"],
                "ajza": ajza_list,
                "surahs": all_surahs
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
    "sports": {
    "name": "الرياضة",
    "pool": all_pool,
    "keywords": ["sport", "رياضة", "الرياضية", "الكأس", "alkass", "bein", "أبوظبي", "دبي", "ssc", "football", "soccer", "الشارقة الرياضية", "عمان الرياضية"],
    "priority": ["bein", "الكأس", "alkass", "أبوظبي", "ad sport", "دبي", "dubai sport", "ssc"],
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
    print("All JSON files generated successfully!")
