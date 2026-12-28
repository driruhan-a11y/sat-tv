#!/usr/bin/env python3
"""
SAT TV "Bot" betiği.

GitHub'da son 3 ayda güncellenmiş, halka açık IPTV liste depolarını
(GitHub aramasıyla bulunanlar) tek tek tarar; bulunan her yayın adresini
hızlıca sınar ve YALNIZ açılanları Bot listesine alır.

Kaynak kuralı (kesin):
  - YALNIZ GitHub depoları taranır.
  - iptv-org dizini ve Free-TV KAYNAK DEĞİLDİR; arama sonuçlarında
    çıksalar bile atlanırlar.

Kurallar:
  - BİRİKİM İLKESİ: bulunanlar birikir. Bir çalışın sonuçları öncekileri
    SİLMEZ; Bot grubu, bulunan tüm çalışanları birlikte tutar. Sonraki
    çalışta önceki Bot kayıtları (kutudan / yerel bot.m3u'dan) yeniden
    sınanır; yalnız ÖLEN adresler düşer, çalışanlar listede kalır.
  - Kürtçe kanallar ÖZELLİKLE aranır (Kürtçe/Kurmanci içerikli adlar:
    Kurdistan, Zagros, Rudaw vb.); aynı sınamadan geçerler ve raporda
    ayrıca sayılırlar.
  - İçerik filtresi YOKTUR; tek eleme ölü (açılmayan) adreslerdir.
  - TEK içerik kuralı: +18 / yetişkin kanallar Bot grubuna GİRMEZ.
    Yetişkin/XXX diye işaretli kategoriler ve adı açıkça yetişkin
    içeriği olan kanallar elenir (aşağıdaki ADULT denetimi).
  - Ülke/kanal eşlemesi çok dillidir: ülke adları Türkçe / İngilizce /
    yerel dilde ve yerel alfabede (örn. Rusya = Russia = Россия) aynı
    ülkeye bağlanır. Kanal adlarındaki yerel alfabe (Kiril, Arap,
    Çince vb.) AYNEN korunur; ülke kodu öneki çözülen ülkeden gelir.
  - Sınama GitHub Actions koşucusundan yapılır; coğrafi engelli
    yayınlar elenmiş olabilir (cihazda açılsa bile koşucudan
    açılmıyorsa listeye girmez).

Temel liste (küratörlü kayıtlar):
  Önce --base dosyası (verilmiş ve varsa); yoksa KUTUDAKİ mevcut
  listenin "Bot" grubu dışındaki kısmı temel sayılır. Böylece temel
  liste depoda M3U dosyası tutmadan, kutudan aynen korunur; Bot
  kayıtları her zaman listenin sonuna (Radyo grubunun altına) eklenir.

Çıktılar:
  bot-cikti.m3u   : birleşik liste = temel liste (aynen) + sonda
                    Bot kayıtları. YEREL dosyadır; GitHub'a M3U içeriği
                    YAZILMAZ (kullanıcı kararı).
  bot.m3u         : yalnız Bot kayıtları (yerel ara çıktı)
  bot-report.json : sayılar + taranan depoların tek tek listesi
  POST (isteğe bağlı): --post-url ya da BOT_POST_URL ortam değişkeni
    verilirse birleşik liste o adrese {"m3u": "<birleşik M3U metni>"}
    gövdesiyle POST edilir (npoint kutusu). Adres verilmezse POST yok.
    POST başarısız olursa betik SIFIRDAN FARKLI kodla çıkar (iş görünür
    biçimde başarısız olur). Temel liste yüklenemezse ya da sınanacak
    aday hiç yoksa POST YAPILMAZ ve betik hata koduyla çıkar; kutudaki
    mevcut liste korunur.

Yalnız Python 3 standart kitaplığı kullanılır.
GITHUB_TOKEN ortam değişkeni varsa GitHub API sınırı yükselir.
"""

import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
GH_API = "https://api.github.com"
GH_TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""

SEARCH_QUERIES = ["iptv playlist", "iptv m3u", "iptv channels",
                  "iptv list", "iptv streams",
                  "kurdish iptv", "kurdistan iptv m3u"]
MAX_REPOS = 35               # taranacak depo üst sınırı
MAX_FILES_PER_REPO = 60
MAX_FILE_BYTES = 10_000_000
EXCLUDED_OWNERS = {"iptv-org", "free-tv"}   # kaynak DEĞİL (kesin kural)
EXCLUDED_NAME_PARTS = ("iptv-org", "free-tv")

FETCH_TIMEOUT = 6            # saniye (ana/variant listesi)
SEG_TIMEOUT = 4              # saniye (ilk parça sınaması)
WORKERS = 96
MAX_BYTES = 1 << 16          # liste okuma üst sınırı (~64 KB)

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')

# ------------------------------------------------------------ +18 kuralı
# Kategori adı bu kalıplardan birini içerirse kayıt yetişkin sayılır.
ADULT_GROUP_RE = re.compile(r"(xxx|adult|porn|erotic|\+18|18\+)", re.IGNORECASE)
# Kanal adında başlı başına geçen yetişkin sözcükleri ve markaları.
ADULT_NAME_RE = re.compile(
    r"(?i)(?:\bxxx\b|\bporn\w*\b|\badult\b|\berotic\w*\b|\bsex\b|18\s*\+|"
    r"playboy|brazzers|hustler|penthouse|dorcel|red\s?light|vivid\s?tv|"
    r"private\s?tv|babes\.|naughty|hardcore|blue\s?movie|pink\s?tv|"
    r"venus\s?tv|passion\s?tv|centoxcento|mexxx|superone|evilangel|"
    r"bangbros|reality\s?kings|digital\s?playground|wicked\s?pictures)"
)


def is_adult(group, name):
    """+18 kuralı: kategori işareti ya da açık yetişkin adı."""
    if group and ADULT_GROUP_RE.search(group):
        return True
    if name and ADULT_NAME_RE.search(name):
        return True
    return False


# ------------------------------------------------------------ Kürtçe arama
# Adı/grubu Kürtçe/Kurmanci içerik taşıyan kanallar (özellikle aranır,
# raporda ayrıca sayılır; filtre DEĞİL, vurgulama + sayımdır).
KURD_RE = re.compile(
    r"(?i)(kurd|kurmanc|kurmanj|zagros|rudaw|rojava|kurdsat|kurdmax|"
    r"zarok|ronahi|stêrk|sterk tv|waar|med\s?muz|med\s?nûçe|jin\s?tv|"
    r"pelistank|nûçe|nuce tv|aryen|ava\s?tv|kurmanci)")


def is_kurdish(group, name):
    text = f"{group or ''} {name or ''}"
    return bool(KURD_RE.search(text))


# ------------------------------------------------- çok dilli ülke eşlemesi
# Kod -> [İngilizce, Türkçe, yerel dil(ler) / yerel alfabe adları]
COUNTRY_ALIASES = {
    "TR": ["turkey", "türkiye", "turkiye", "turquie", "turkish"],
    "US": ["united states", "usa", "america", "amerika", "сша",
           "estados unidos", "états-unis"],
    "GB": ["united kingdom", "uk", "britain", "great britain", "england",
           "ingiltere", "royaume-uni", "reino unido"],
    "DE": ["germany", "almanya", "deutschland", "alemania", "allemagne"],
    "FR": ["france", "fransa", "francia", "frankreich"],
    "RU": ["russia", "rusya", "россия", "rossiya", "rusia", "russie",
           "rusland", "russland"],
    "UA": ["ukraine", "ukrayna", "украина", "україна", "ucrania", "ucraine"],
    "CN": ["china", "çin", "cin", "中国", "中國", "chine"],
    "JP": ["japan", "japonya", "日本", "japon", "japón", "giappone"],
    "KR": ["south korea", "güney kore", "guney kore", "한국", "korea",
           "kore", "corea", "corée", "coreia"],
    "IN": ["india", "hindistan", "भारत", "indien", "inde"],
    "BR": ["brazil", "brezilya", "brasil", "brésil", "brasilien"],
    "ES": ["spain", "ispanya", "españa", "espana", "espagne", "spanien"],
    "IT": ["italy", "italya", "italia", "italien", "italie"],
    "MX": ["mexico", "meksika", "méxico", "mexique", "méjico"],
    "AR": ["argentina", "arjantin", "argentine", "argentinien"],
    "EG": ["egypt", "mısır", "misir", "مصر", "egypte", "egipto", "ägypten"],
    "SA": ["saudi arabia", "suudi arabistan", "السعودية", "arabie saoudite",
           "arabia saudita", "saudi-arabien"],
    "AE": ["uae", "united arab emirates", "birleşik arap emirlikleri",
           "birlesik arap emirlikleri", "الإمارات", "emirates", "emirats",
           "emiratos"],
    "IR": ["iran", "ایران", "persia", "irán"],
    "IL": ["israel", "israil", "ישראל", "israël"],
    "GR": ["greece", "yunanistan", "ελλάδα", "ellada", "grecia", "grèce",
           "griechenland"],
    "BG": ["bulgaria", "bulgaristan", "българия", "balgariya", "bulgarie",
           "bulgaria", "bulgarien"],
    "RS": ["serbia", "sırbistan", "sirbistan", "србија", "srbija", "serbie",
           "serbien"],
    "HR": ["croatia", "hırvatistan", "hirvatistan", "hrvatska", "croatie",
           "kroatien", "croacia"],
    "RO": ["romania", "romanya", "românia", "romania", "roumanie",
           "rumänien", "rumania"],
    "PL": ["poland", "polonya", "polska", "pologne", "polen", "polonia"],
    "NL": ["netherlands", "hollanda", "nederland", "pays-bas", "holanda",
           "niederlande"],
    "BE": ["belgium", "belçika", "belcika", "belgique", "belgië", "belgie",
           "belgica", "belgien"],
    "SE": ["sweden", "isveç", "isvec", "sverige", "suède", "schweden",
           "suecia"],
    "NO": ["norway", "norveç", "norvec", "norge", "norvège", "norwegen",
           "noruega"],
    "DK": ["denmark", "danimarka", "danmark", "danemark", "dänemark",
           "dinamarca"],
    "FI": ["finland", "finlandiya", "suomi", "finlande", "finnland",
           "finlandia"],
    "PT": ["portugal", "portekiz", "portogallo", "portugal"],
    "AT": ["austria", "avusturya", "österreich", "osterreich", "autriche",
           "austria"],
    "CH": ["switzerland", "isviçre", "isvicre", "schweiz", "suisse",
           "svizzera", "suiza", "schweiz"],
    "CZ": ["czechia", "çekya", "cekya", "česko", "cesko", "czech republic",
           "tchéquie", "tschechien", "chequia"],
    "SK": ["slovakia", "slovakya", "slovensko", "slovaquie", "slowakei",
           "eslovaquia"],
    "HU": ["hungary", "macaristan", "magyarország", "magyarorszag",
           "hongrie", "ungarn", "hungría"],
    "AL": ["albania", "arnavutluk", "shqipëria", "shqipria", "albanie",
           "albanien"],
    "BA": ["bosnia", "bosna", "bosna i hercegovina", "bosnie",
           "bosnia and herzegovina", "bosnien"],
    "MK": ["north macedonia", "kuzey makedonya", "македонија", "makedonija",
           "macédoine", "nordmazedonien", "macedonia"],
    "ME": ["montenegro", "karadağ", "karadag", "crna gora", "monténégro"],
    "SI": ["slovenia", "slovenya", "slovenija", "slovénie", "slowenien",
           "eslovenia"],
    "LT": ["lithuania", "litvanya", "lietuva", "lituanie", "litauen",
           "lituania"],
    "LV": ["latvia", "letonya", "latvija", "lettonie", "lettland", "letonia"],
    "EE": ["estonia", "estonya", "eesti", "estonie", "estland", "estonia"],
    "IE": ["ireland", "irlanda", "éire", "eire", "irlande", "irlanda"],
    "CA": ["canada", "kanada", "canadá"],
    "AU": ["australia", "avustralya", "australie", "australien"],
    "NZ": ["new zealand", "yeni zelanda", "nouvelle-zélande",
           "nueva zelanda", "neuseeland"],
    "ZA": ["south africa", "güney afrika", "guney afrika", "afrique du sud",
           "sudáfrica", "südafrika"],
    "NG": ["nigeria", "nijerya", "nigéria"],
    "KE": ["kenya", "kenia"],
    "MA": ["morocco", "fas", "المغرب", "maroc", "marruecos", "marokko"],
    "DZ": ["algeria", "cezayir", "الجزائر", "algérie", "algerie", "argelia",
           "algerien"],
    "TN": ["tunisia", "tunus", "تونس", "tunisie", "tunesien", "túnez"],
    "IQ": ["iraq", "irak", "العراق", "irak"],
    "SY": ["syria", "suriye", "سوريا", "syrie", "siria", "syrien"],
    "LB": ["lebanon", "lübnan", "lubnan", "لبنان", "liban", "líbano",
           "libanon"],
    "JO": ["jordan", "ürdün", "urdun", "الأردن", "jordanie", "jordania",
           "jordanien"],
    "KW": ["kuwait", "kuveyt", "الكويت", "koweït", "koweit"],
    "QA": ["qatar", "katar", "قطر", "catar"],
    "OM": ["oman", "umman", "عمان", "omán"],
    "YE": ["yemen", "اليمن", "yémen"],
    "PS": ["palestine", "filistin", "فلسطين", "palestina", "palästina"],
    "AZ": ["azerbaijan", "azerbaycan", "azərbaycan", "azerbaycan",
           "azerbaïdjan", "aserbaidschan", "azerbaiyán"],
    "GE": ["georgia", "gürcistan", "gurcistan", "საქართველო", "sakartvelo",
           "géorgie", "georgien", "georgia"],
    "AM": ["armenia", "ermenistan", "հայաստան", "hayastan", "arménie",
           "armenien"],
    "KZ": ["kazakhstan", "kazakistan", "казахстан", "қазақстан",
           "kazajistán", "kasachstan"],
    "UZ": ["uzbekistan", "özbekistan", "ozbekistan", "oʻzbekiston",
           "узбекистан", "usbekistan", "uzbequistão"],
    "PK": ["pakistan", "پاکستان", "paquistán", "paquistan"],
    "BD": ["bangladesh", "bangladeş", "banglades", "বাংলাদেশ"],
    "ID": ["indonesia", "endonezya", "indonésie", "indonesien"],
    "MY": ["malaysia", "malezya", "malaisie", "malasia", "malaisien"],
    "TH": ["thailand", "tayland", "ไทย", "thaïlande", "tailandia"],
    "VN": ["vietnam", "viet nam", "việt nam", "vietnã", "vietna"],
    "PH": ["philippines", "filipinler", "pilipinas", "filipinas",
           "philippinen"],
    "CL": ["chile", "şili", "sili", "chili"],
    "CO": ["colombia", "kolombiya", "colombie", "kolumbien"],
    "PE": ["peru", "pérou", "perú", "perou"],
    "VE": ["venezuela", "vénézuela"],
    "UY": ["uruguay", "uruguai"],
    "PY": ["paraguay", "paraguai"],
    "BO": ["bolivia", "bolivie", "bolívia"],
    "EC": ["ecuador", "équateur", "equateur", "ekuador"],
    "DO": ["dominican republic", "dominik", "república dominicana",
           "republica dominicana", "république dominicaine"],
    "CU": ["cuba", "küba", "kuba"],
    "CR": ["costa rica", "kosta rika"],
    "PA": ["panama", "panamá"],
    "GT": ["guatemala"],
    "SV": ["el salvador", "salvador"],
    "HN": ["honduras"],
    "NI": ["nicaragua", "nikaragua"],
}


def _fold(s):
    """Latin aksanlarını sıyır (é->e, ı->i ...); yerel alfabelere dokunma."""
    s = s.replace("ı", "i").replace("İ", "i")
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def _norm_text(s):
    s = (s or "").casefold()
    s = re.sub(r"[^0-9a-zçğıöşüäëïа-яёα-ω\u4e00-\u9fff\u3040-\u30ff"
               r"\uac00-\uac7f\u0600-\u06ff\u0590-\u05ff\u0e00-\u0e7f]+",
               " ", s)
    return " " + re.sub(r"\s+", " ", s).strip() + " "


# alias (ham + katlanmış biçim) -> ülke kodu
_ALIAS_MAP = {}
for _code, _names in COUNTRY_ALIASES.items():
    for _n in _names:
        _ALIAS_MAP[_norm_text(_n)] = _code
        _ALIAS_MAP[_norm_text(_fold(_n))] = _code
    _ALIAS_MAP[_norm_text(_code)] = _code  # kodun kendisi de ipucu olabilir

VALID_CODES = set(COUNTRY_ALIASES) | {"UK"}


def country_from_hint(text):
    """Dosya yolu / klasör adı gibi bir ipucundan ülke kodu çözer.

    Çok dilli: Türkçe, İngilizce, yerel dil ve yerel alfabe adların
    hepsi aynı koda bağlanır. Bulunamazsa None.
    """
    if not text:
        return None
    # Dosya adı gövdesi bire bir kodsa (örn. 'tr.m3u', 'uk.m3u') onu kullan.
    stem = os.path.basename(text).casefold()
    stem = re.sub(r"\.(m3u8?|txt)$", "", stem)
    stem_main = re.split(r"[_\-\s]", stem)[0]
    if re.fullmatch(r"[a-z]{2}", stem_main) and stem_main.upper() in VALID_CODES:
        return "GB" if stem_main.upper() == "UK" else stem_main.upper()
    for form in (_norm_text(text), _norm_text(_fold(text))):
        for alias, code in _ALIAS_MAP.items():
            if alias in form:
                return "GB" if code == "UK" else code
    return None


def country_of(tvg_id):
    """'Kanal.ru@HD' -> 'RU'; çözülemezse None."""
    if not tvg_id:
        return None
    base = tvg_id.split("@")[0]
    if "." in base:
        cc = base.rsplit(".", 1)[-1].strip().upper()
        if cc in VALID_CODES:
            return "GB" if cc == "UK" else cc
    return None


# ------------------------------------------------------------ yardımcılar

def log(msg):
    print(msg, flush=True)


def _name_after_attrs(line):
    in_q = False
    last = -1
    for i, ch in enumerate(line):
        if ch == '"':
            in_q = not in_q
        elif ch == "," and not in_q:
            last = i
    return line[last + 1:].strip() if last >= 0 else ""


def parse_m3u(text):
    """M3U metnini ayrıştırır: [{name, tvg_id, logo, group, url}]"""
    entries = []
    pending = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXTINF"):
            attrs = dict(ATTR_RE.findall(line))
            pending = {
                "name": _name_after_attrs(line) or attrs.get("tvg-name", ""),
                "tvg_id": (attrs.get("tvg-id") or "").strip(),
                "logo": (attrs.get("tvg-logo") or "").strip(),
                "group": (attrs.get("group-title") or "").strip(),
            }
        elif line and not line.startswith("#") and pending is not None:
            pending["url"] = line
            entries.append(pending)
            pending = None
    return entries


def strip_bot_group(text):
    """M3U metninden "Bot" grubu kayıtlarını metin düzeyinde çıkarır.

    Kalan her şey (başlık, diğer gruplar, satır sırası) AYNEN korunur;
    temel listenin bire bir kalması buna dayanır.
    """
    out = []
    block = []          # o anki #EXTINF bloğunun satırları
    block_is_bot = False

    def flush():
        if block and not block_is_bot:
            out.extend(block)

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXTINF"):
            flush()
            block = [raw]
            attrs = dict(ATTR_RE.findall(line))
            group = (attrs.get("group-title") or "").strip().casefold()
            block_is_bot = group == "bot"
        elif block and line.startswith("#"):
            block.append(raw)          # #EXTVLCOPT vb. kayıt satırları
        elif block:
            block.append(raw)          # adres satırı: blok biter
            flush()
            block = []
            block_is_bot = False
        else:
            out.append(raw)
    flush()
    return "\n".join(out).strip("\n") + "\n"


# ------------------------------------------------------------ GitHub kaynağı

def _gh_get_json(url, timeout=60):
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if GH_TOKEN:
        headers["Authorization"] = f"Bearer {GH_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _http_get_text(url, timeout=60, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(limit) if limit else resp.read()
        return data.decode("utf-8", errors="replace")


def discover_repos(months=3, max_repos=MAX_REPOS):
    """Son `months` ayda güncellenmiş halka açık IPTV depolarını bulur.

    iptv-org ve Free-TV kesin kural gereği KAYNAK DEĞİLDİR; elenir.
    Dönüş: [{full_name, pushed_at, default_branch, stars}]
    """
    since = (datetime.now(timezone.utc) - timedelta(days=30 * months)
             ).strftime("%Y-%m-%d")
    found = {}
    for q in SEARCH_QUERIES:
        for page in (1, 2):
            query = urllib.parse.quote(f"{q} pushed:>{since}")
            url = (f"{GH_API}/search/repositories?q={query}"
                   f"&sort=updated&order=desc&per_page=20&page={page}")
            try:
                data = _gh_get_json(url)
            except Exception as exc:
                log(f"Arama hatası ({q} s.{page}): {exc}")
                break
            items = data.get("items", [])
            for it in items:
                full = it.get("full_name", "")
                owner = full.split("/")[0].casefold() if "/" in full else ""
                low = full.casefold()
                if owner in EXCLUDED_OWNERS or any(p in low for p in EXCLUDED_NAME_PARTS):
                    continue
                if it.get("private") or it.get("archived"):
                    continue
                found[full] = {
                    "full_name": full,
                    "pushed_at": it.get("pushed_at", ""),
                    "default_branch": it.get("default_branch", "main"),
                    "stars": it.get("stargazers_count", 0),
                }
            if len(items) < 20:
                break
            time.sleep(2)
        time.sleep(2)
    repos = sorted(found.values(), key=lambda r: r["pushed_at"], reverse=True)
    log(f"Arama: {len(repos)} uygun depo bulundu, ilk {max_repos} tanesi taranacak.")
    return repos[:max_repos]


def scan_repo(repo):
    """Tek depodaki .m3u/.m3u8 dosyalarını indirip kayıtları çıkarır.

    Dönüş: (kayıtlar, dosya_sayısı, not)
    Her kayda 'cc' (ülke kodu) ve 'source' (depo) eklenir.
    """
    full = repo["full_name"]
    branch = repo["default_branch"]
    try:
        tree = _gh_get_json(
            f"{GH_API}/repos/{full}/git/trees/{branch}?recursive=1", timeout=90)
    except Exception as exc:
        return [], 0, f"ağaç alınamadı: {exc}"
    paths = []
    for node in tree.get("tree", []):
        if node.get("type") != "blob":
            continue
        path = node.get("path", "")
        low = path.casefold()
        if (low.endswith(".m3u") or low.endswith(".m3u8")) \
                and (node.get("size") or 0) <= MAX_FILE_BYTES:
            paths.append(path)
    paths = paths[:MAX_FILES_PER_REPO]
    entries = []
    used_files = 0
    for path in paths:
        raw_url = (f"https://raw.githubusercontent.com/{full}/{branch}/"
                   + urllib.parse.quote(path))
        try:
            text = _http_get_text(raw_url, timeout=60, limit=MAX_FILE_BYTES)
        except Exception:
            continue
        if "#EXTINF" not in text:
            continue
        used_files += 1
        hint_cc = country_from_hint(path)
        for e in parse_m3u(text):
            e["cc"] = country_of(e["tvg_id"]) or hint_cc or "INT"
            e["cc_hint"] = path if (not country_of(e["tvg_id"]) and hint_cc) else ""
            e["source"] = full
            entries.append(e)
    return entries, used_files, ""


# ------------------------------------------------------------ birikim

_PREFIX_RE = re.compile(r"^([A-Z]{2,3}):\s+")


def _previous_from_m3u(text, source_label):
    """Önceki Bot kayıtlarını (group-title="Bot") geri yükler."""
    out = []
    for e in parse_m3u(text):
        if (e["group"] or "").strip().casefold() != "bot":
            continue
        cc = country_of(e["tvg_id"])
        m = _PREFIX_RE.match(e["name"] or "")
        if m:
            if not cc:
                cc = m.group(1)
            e["name"] = e["name"][m.end():]
        e["cc"] = cc or "INT"
        e["cc_hint"] = ""
        e["source"] = source_label
        out.append(e)
    return out


def fetch_bin_m3u(post_url):
    """Kutudaki {"m3u": ...} belgesinin M3U metnini GET ile alır."""
    req = urllib.request.Request(post_url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        doc = json.loads(resp.read().decode("utf-8", errors="replace"))
    return doc.get("m3u", "") or ""


def load_base(base_arg, post_url, bin_text):
    """Temel (küratörlü) listeyi yükler; Bot grubu her durumda ayıklanır.

    Sıra: --base dosyası (varsa) -> kutudaki listenin Bot dışı kısmı.
    Dönüş: (temel_metin, kaynak_notu). Bulunamazsa (None, not).
    """
    if base_arg and os.path.exists(base_arg):
        with open(base_arg, encoding="utf-8") as fh:
            text = fh.read()
        base = strip_bot_group(text)
        if parse_m3u(base):
            return base, f"dosya ({base_arg})"
        return None, f"dosyada kayıt yok ({base_arg})"
    if bin_text:
        base = strip_bot_group(bin_text)
        if parse_m3u(base):
            return base, "kutu (Bot grubu ayıklandı)"
        return None, "kutudaki listede Bot dışı kayıt yok"
    return None, "temel liste bulunamadı (dosya yok, kutu okunamadı)"


def load_previous(post_url, out_dir, bin_text=None):
    """Birikim: önceki Bot kayıtlarını kutudan ve yerel bot.m3u'dan al.

    Kutu metni hazır verilirse (bin_text) yeniden GET yapılmaz.
    Dönüş: (kayıtlar, kaynak_notu)
    """
    entries = []
    notes = []
    if bin_text is not None:
        prev = _previous_from_m3u(bin_text, "kutu(önceki)")
        entries.extend(prev)
        notes.append(f"kutudan {len(prev)}")
    elif post_url:
        try:
            prev = _previous_from_m3u(fetch_bin_m3u(post_url), "kutu(önceki)")
            entries.extend(prev)
            notes.append(f"kutudan {len(prev)}")
        except Exception as exc:
            notes.append(f"kutu okunamadı: {exc}")
    local = os.path.join(out_dir, "bot.m3u")
    if os.path.exists(local):
        try:
            with open(local, encoding="utf-8") as fh:
                prev = _previous_from_m3u(fh.read(), "yerel(önceki)")
            entries.extend(prev)
            notes.append(f"yerelden {len(prev)}")
        except Exception as exc:
            notes.append(f"yerel okunamadı: {exc}")
    return entries, "; ".join(notes)


# ------------------------------------------------------------ sınama

def _fetch(url, timeout, limit=MAX_BYTES, byte_range=None):
    """(durum_kodu, metin) döndürür; hata olursa (None, '')."""
    headers = {"User-Agent": UA}
    if byte_range:
        headers["Range"] = byte_range
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(limit)
            return resp.status, data.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        try:
            data = exc.read(limit)
            return exc.code, data.decode("utf-8", errors="replace")
        except Exception:
            return exc.code, ""
    except Exception:
        return None, ""


def _first_target(playlist_text, base_url):
    """Liste metnindeki ilk anlamlı satırı (variant ya da parça) çözer."""
    for raw in playlist_text.splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            return urllib.parse.urljoin(base_url, line)
    return None


def test_stream(url):
    """Yayın açılıyor mu? Açılıyorsa True.

    HLS: ana liste -> (varsa) variant liste -> ilk parçaya aralık isteği.
    Düz akış (mp3/mp4/ts): aralık isteği 200/206 ise açık sayılır.
    """
    low = url.lower().split("?")[0]
    if ".m3u8" not in low and ".m3u" not in low:
        code, _ = _fetch(url, SEG_TIMEOUT, limit=1024, byte_range="bytes=0-1023")
        return code in (200, 206)
    code, text = _fetch(url, FETCH_TIMEOUT)
    if code != 200 or "#EXTM3U" not in text:
        return False
    if "#EXT-X-STREAM-INF" in text:
        variant = _first_target(text, url)
        if not variant:
            return False
        code, text = _fetch(variant, FETCH_TIMEOUT)
        if code != 200 or "#EXTM3U" not in text:
            return False
        url = variant
    if "#EXTINF" not in text:
        return False
    seg = _first_target(text, url)
    if not seg:
        return False
    code, _ = _fetch(seg, SEG_TIMEOUT, limit=1024, byte_range="bytes=0-1023")
    return code in (200, 206)


# ------------------------------------------------------------ çıktı

def extinf(entry):
    # Kanal adı AYNEN korunur (yerel alfabe dahil); önek ülke kodudur.
    name = entry["name"].replace("\n", " ").strip() or "Kanal"
    attrs = []
    if entry["tvg_id"]:
        attrs.append(f'tvg-id="{entry["tvg_id"]}"')
    if entry["logo"]:
        attrs.append(f'tvg-logo="{entry["logo"]}"')
    attrs.append('group-title="Bot"')
    return f'#EXTINF:-1 {" ".join(attrs)},{entry["cc"]}: {name}'


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(here)
    ap = argparse.ArgumentParser(description="SAT TV Bot (GitHub depo taraması)")
    ap.add_argument("--base", default=os.path.join(repo_root, "canli-tv-base.m3u"),
                    help="temel Canlı TV listesi (aynen korunur)")
    ap.add_argument("--out-dir", default=repo_root)
    ap.add_argument("--workers", type=int, default=WORKERS)
    ap.add_argument("--max-repos", type=int, default=MAX_REPOS)
    ap.add_argument("--months", type=int, default=3,
                    help="depo güncelliği: son kaç ay")
    ap.add_argument("--limit", type=int, default=0,
                    help="yalnız ilk N kaydı sına (boru hattı kanıtı için)")
    ap.add_argument("--post-url", default=os.environ.get("BOT_POST_URL", ""),
                    help="birleşik listenin POST edileceği kutu adresi "
                         "(ya da BOT_POST_URL ortam değişkeni)")
    args = ap.parse_args(argv)

    t0 = time.time()

    # Kutu bir kez okunur; hem temel liste hem birikim bundan beslenir.
    bin_text = None
    if args.post_url:
        try:
            bin_text = fetch_bin_m3u(args.post_url)
            log(f"Kutu okundu ({len(bin_text)} bayt).")
        except Exception as exc:
            log(f"Kutu okunamadı: {exc}")

    # Temel liste yüklenemezse DUR: kutudaki küratörlü liste korunur,
    # POST yapılmaz (uzun taramaya da girilmez).
    base_text, base_note = load_base(args.base, args.post_url, bin_text)
    if base_text is None:
        log(f"HATA: {base_note}. Çıkılıyor; kutuya dokunulmadı.")
        return 2
    if not base_text.endswith("\n"):
        base_text += "\n"
    log(f"Temel liste: {base_note} ({len(parse_m3u(base_text))} kayıt).")

    repos = discover_repos(months=args.months, max_repos=args.max_repos)

    all_entries = []
    source_stats = []
    country_examples = []
    for repo in repos:
        entries, files, note = scan_repo(repo)
        source_stats.append({
            "repo": repo["full_name"], "pushed_at": repo["pushed_at"],
            "stars": repo["stars"], "files": files, "entries": len(entries),
            "note": note,
        })
        log(f"[{repo['full_name']}] dosya={files} kayıt={len(entries)} {note}")
        for e in entries:
            if e.get("cc_hint") and len(country_examples) < 12:
                country_examples.append({
                    "hint": e["cc_hint"], "code": e["cc"],
                    "channel": e["name"][:60],
                })
        all_entries.extend(entries)
    total = len(all_entries)
    log(f"Toplam {total} kayıt toplandı ({len(repos)} depo).")

    # Birikim ilkesi: önceki Bot kayıtları da aday havuzuna girer;
    # yeniden sınanır, çalışanlar kalır, ölenler düşer.
    prev_entries, prev_note = load_previous(args.post_url, args.out_dir,
                                            bin_text=bin_text)
    prev_urls = {e["url"] for e in prev_entries}
    if prev_entries:
        log(f"Önceki Bot kayıtları: {len(prev_entries)} ({prev_note})")
        all_entries.extend(prev_entries)

    # Tekrar adresleri ele (sınama bir kez yapılır)
    seen = set()
    unique = []
    dupes = 0
    for e in all_entries:
        if e["url"] in seen:
            dupes += 1
            continue
        seen.add(e["url"])
        unique.append(e)

    # +18 kuralı (tek içerik kuralı)
    candidates = []
    adult_dropped = 0
    for e in unique:
        if is_adult(e["group"], e["name"]):
            adult_dropped += 1
        else:
            candidates.append(e)
    kurdish_found = sum(1 for e in candidates if is_kurdish(e["group"], e["name"]))
    log(f"Tekrar: {dupes} | +18 elenen: {adult_dropped} | sınanacak: {len(candidates)}")
    log(f"Kürtçe bulunan: {kurdish_found}")

    if not candidates:
        # Tarama da birikim de boş geldiyse kutudaki Bot grubunu
        # silmemek için POST yapmadan çık (örn. GitHub API kesintisi).
        log("HATA: sınanacak aday yok. Çıkılıyor; kutuya dokunulmadı.")
        return 3

    if args.limit:
        candidates = candidates[:args.limit]
        log(f"--limit: ilk {len(candidates)} kayıt sınanıyor.")

    working = []
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(test_stream, e["url"]): e for e in candidates}
        for fut in as_completed(futs):
            done += 1
            if done % 500 == 0:
                log(f"  sınama {done}/{len(candidates)} ... çalışan {len(working)}")
            try:
                if fut.result():
                    working.append(futs[fut])
            except Exception:
                pass
    order = {id(e): i for i, e in enumerate(candidates)}
    working.sort(key=lambda e: order[id(e)])
    elapsed = time.time() - t0
    kurdish_working = sum(1 for e in working if is_kurdish(e["group"], e["name"]))
    working_urls = {e["url"] for e in working}
    prev_survived = len(prev_urls & working_urls)
    log(f"Sınama bitti: {len(candidates)} denendi, {len(working)} çalışıyor, "
        f"{elapsed:.0f} sn sürdü.")
    log(f"Kürtçe çalışan: {kurdish_working} | önceki kayıtlardan yaşayan: "
        f"{prev_survived}/{len(prev_urls)}")

    # Yerel alfabe korunmuş ad örnekleri (raporda kanıt için)
    script_examples = []
    for e in working:
        if any(ord(c) > 0x2500 or (0x400 <= ord(c) <= 0x2FFF) for c in e["name"]):
            script_examples.append({"name": e["name"][:60], "cc": e["cc"]})
        if len(script_examples) >= 8:
            break

    os.makedirs(args.out_dir, exist_ok=True)
    bot_lines = ["#EXTM3U"]
    for e in working:
        bot_lines.append(extinf(e))
        bot_lines.append(e["url"])
    bot_path = os.path.join(args.out_dir, "bot.m3u")
    with open(bot_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(bot_lines) + "\n")

    # Birleşik liste = temel liste (aynen) + Bot kayıtları.
    # GitHub'a M3U YAZILMAZ: yerel çıktı bot-cikti.m3u; asıl hedef,
    # adres verilirse npoint kutusuna POST'tur.
    merged = base_text + "\n".join(bot_lines[1:]) + ("\n" if len(bot_lines) > 1 else "")
    cikti_path = os.path.join(args.out_dir, "bot-cikti.m3u")
    with open(cikti_path, "w", encoding="utf-8") as fh:
        fh.write(merged)

    posted = False
    if args.post_url:
        try:
            body = json.dumps({"m3u": merged}, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                args.post_url, data=body, method="POST",
                headers={"User-Agent": UA, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                posted = resp.status in (200, 201)
            log(f"POST -> {args.post_url}: {'OK' if posted else 'beklenmeyen durum'}")
        except Exception as exc:
            log(f"POST hatası: {exc}")

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_rule": ("Yalnız GitHub'da son 3 ayda güncellenmiş halka açık "
                        "IPTV depoları; iptv-org ve Free-TV kaynak değildir."),
        "sources": source_stats,
        "total_entries": total,
        "duplicate_urls": dupes,
        "adult_dropped": adult_dropped,
        "tested": len(candidates),
        "working": len(working),
        "kurdish_found": kurdish_found,
        "kurdish_working": kurdish_working,
        "previous_loaded": len(prev_urls),
        "previous_survived": prev_survived,
        "previous_note": prev_note,
        "elapsed_seconds": round(elapsed, 1),
        "country_examples": country_examples,
        "script_examples": script_examples,
        "posted_to_bin": posted,
        "base_source": base_note,
        "note": ("Sınama GitHub Actions koşucusundan yapıldı; coğrafi "
                 "engelli yayınlar elenmiş olabilir."),
    }
    with open(os.path.join(args.out_dir, "bot-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    log(f"Yazıldı: {bot_path} ({len(working)} kanal), {cikti_path}, bot-report.json")
    write_step_summary(report)
    if args.post_url and not posted:
        log("HATA: POST başarısız; iş başarısız sayılıyor.")
        return 2
    return 0


def write_step_summary(report):
    """GitHub Actions iş özetine (job summary) kısa Türkçe özet yazar."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    lines = [
        "## SAT TV Bot özeti",
        "",
        f"- Taranan depo: {len(report['sources'])}",
        f"- Toplanan kayıt: {report['total_entries']}",
        f"- Tekrar adres: {report['duplicate_urls']}",
        f"- +18 elenen: {report['adult_dropped']}",
        f"- Sınanan: {report['tested']}",
        f"- **Çalışan (Bot grubuna giren): {report['working']}**",
        f"- Kürtçe bulunan: {report['kurdish_found']} | çalışan: "
        f"{report['kurdish_working']}",
        f"- Önceki kayıtlardan yaşayan: {report['previous_survived']}/"
        f"{report['previous_loaded']}",
        f"- Temel liste kaynağı: {report['base_source']}",
        f"- Kutuya POST: {'evet' if report['posted_to_bin'] else 'hayır'}",
        f"- Süre: {report['elapsed_seconds']} sn",
        "",
        "| Depo | Dosya | Kayıt |",
        "|---|---|---|",
    ]
    for s in report["sources"]:
        lines.append(f"| {s['repo']} | {s['files']} | {s['entries']} |")
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    except Exception as exc:
        log(f"Özet yazılamadı: {exc}")


if __name__ == "__main__":
    sys.exit(main())
