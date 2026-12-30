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
  - İÇERİK FİLTRESİ (kullanıcı şartnamesi, 2026-12-28): Bot listesine
    YALNIZ gerçek canlı TV kanalları girer. Şunlar elenir: test/fixture/
    örnek/demo kayıtları, VOD (film/dizi; ENDLIST'li kısa listeler),
    podcastler, RADYO ve ses-only yayınlar (aşağıdaki İÇERİK FİLTRESİ
    bölümü). Sınama da SIKI'dır: liste açılışı yetmez, ilk medya
    parçasının gerçekten inmesi ve makul olması gerekir.
  - +18 kuralı: yetişkin kanallar Bot gruplarına GİRMEZ.
    Yetişkin/XXX diye işaretli kategoriler ve adı açıkça yetişkin
    içeriği olan kanallar elenir (aşağıdaki ADULT denetimi).
  - ÜCRETLİ KURALI (kullanıcı kararı, 2026-12-29 — 2026-12-28
    kararı İPTAL): ücretli/premium markalı kanallar (beIN başta;
    aşağıdaki PREMIUM denetimi) de oynatma sınamasından (test_stream)
    geçer; sınamayı GEÇEMEYEN listeye girmez. İçerik filtreleri (+18,
    radyo, podcast, VOD, test) ücretlilere de AYNEN uygulanır. Premium
    işareti yalnız sıralama içindir: sınamayı geçen ücretliler tek
    "Bot" grubunun üstünde, blok içinde TR > JP sırasında yer alır.
  - TEK GRUP (kullanıcı kararı, 2026-12-29): Bot kayıtları ülke
    kategorilerine AYRILMAZ; çalışan ve ücretli hepsi tek grupta
    toplanır: group-title "Bot". Sıralama: ücretliler üstte, sonra
    çalışanlar.
  - ÜLKE ÖNCELİĞİ (kullanıcı kararı, 2026-12-29): Bot çıktısında
    Türk ve Japon kanallar her zaman en başta olur. Ücretli blok
    yine en üsttedir; ücretli bloğun İÇİNDE ve çalışan kayıtların
    içinde sıra şöyledir: önce TR, sonra JP, sonra diğer ülkeler.
    Sıralama kararlıdır; aynı ülke içinde mevcut sıra bozulmaz.
    Favori korumayla eklenen kayıtlar da aynı önceliğe uyar. Ülke çözümlemesi (sıra: tvg-id, sonra grup başlığının
    BAŞINDAKİ ülke kısaltması — "TR | Ulusal / Genel" gibi — son
    olarak dosya adı ipucu; kullanıcı düzeltmesi, 2026-12-29) yalnız
    iç sıralama ve rapor için sürer, çıktı grubuna yazılmaz.
  - ARAMA ülke ülkedir ve İKİ DİLDE yapılır: İngilizce + o ülkenin
    kendi dili (aşağıdaki COUNTRY_SEARCH). Kanal adları kendi
    dilinde/alfabesinde aynen korunur.
  - İÇERİK ARAMASI (kullanıcı kararı, 2026-12-29): bot yalnız depo
    ADI aramaz; GitHub kod aramasıyla, içinde "#EXTINF" / "#EXTM3U"
    geçen liste dosyalarını da bulur (uzantılar: m3u, m3u8, ts, txt).
    Her M3U listesi bu satırları içerdiği için, adı alakasız depolar
    da yakalanır. Bu dosyalar "son 3 ay" depo güncellik kuralına
    TABİ DEĞİLDİR; dosyanın kendisi liste olduğu için içerik taze
    sayılır. Bulunan dosyalar ana hattın AYNISINDAN geçer (içerik
    filtreleri, ücretli kuralı, tekrar ayıklama, tek grup).
    Kod araması kimlik doğrulama ister (GITHUB_TOKEN); token yoksa
    adım atlanır ve rapora not düşülür, bot çökmez.
  - Ülke/kanal eşlemesi çok dillidir: ülke adları Türkçe / İngilizce /
    yerel dilde ve yerel alfabede (örn. Rusya = Russia = Россия) aynı
    ülkeye bağlanır. Kanal adlarındaki yerel alfabe (Kiril, Arap,
    Çince vb.) AYNEN korunur; ülke kodu öneki çözülen ülkeden gelir.
  - Sınama GitHub Actions koşucusundan yapılır; coğrafi engelli
    yayınlar elenmiş olabilir (cihazda açılsa bile koşucudan
    açılmıyorsa listeye girmez).

Temel liste:
  Tek kaynak KUTUDUR: kutudaki mevcut listenin "Bot" grubu dışındaki
  kısmı temel sayılır ve aynen korunur; ayrı temel liste dosyası
  tutulmaz, Bot kayıtları her zaman temel listenin sonuna eklenir.
  İSTİSNA (kullanıcı kararı, 2026-12-29): "Canlı TV" ve "Radyo"
  grupları kalıcı olarak kaldırıldı; kutuda yeniden belirseler bile
  bot onları temel listeye TAŞIMAZ, geri eklemez. Temel liste boş
  olabilir; bot o durumda yalnız Bot gruplarıyla çalışır. Kutu hiç
  okunamazsa bot durur ve kutuya dokunmaz (güvenlik).

Çıktılar:
  bot-cikti.m3u   : birleşik liste = temel liste (aynen) + sonda
                    Bot kayıtları. YEREL dosyadır; GitHub'a M3U içeriği
                    YAZILMAZ (kullanıcı kararı).
  bot.m3u         : yalnız Bot kayıtları (yerel ara çıktı)
  bot-report.json : sayılar + taranan depoların tek tek listesi
  POST (isteğe bağlı): --post-url ya da BOT_POST_URL ortam değişkeni
    verilirse birleşik liste o adrese {"m3u": "<birleşik M3U metni>"}
    gövdesiyle POST edilir (npoint kutusu). Adres verilmezse POST yok.
    POST geçici hatalarda (5xx/ağ) 30/60/120 sn arayla toplam 4 kez
    denenir; 4xx hatada denenmez. POST başarısız olursa betik SIFIRDAN
    FARKLI kodla çıkar (iş görünür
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

# Ülke ülke arama (kullanıcı şartnamesi): her ülke için İKİ sorgu —
# biri İngilizce, biri o ülkenin KENDİ DİLİNDE. Ayrıca her ülkenin
# KISALTMASIYLA da aranır (örn. "tr iptv"); bu sorgu arama kurulurken
# koddan otomatik üretilir (kullanıcı kararı 2026-12-29). Kanal adları
# kendi dilinde/alfabesinde aynen kalır; buradaki terimler yalnız depo
# bulmak içindir.
COUNTRY_SEARCH = {
    "TR": ["turkey iptv", "türk iptv kanalları"],
    "DE": ["germany iptv", "deutsche iptv kanäle"],
    "FR": ["france iptv", "chaînes iptv françaises"],
    "ES": ["spain iptv", "canales iptv españoles"],
    "IT": ["italy iptv", "canali iptv italiani"],
    "PT": ["portugal iptv", "canais iptv portugueses"],
    "NL": ["netherlands iptv", "nederlandse iptv zenders"],
    "BE": ["belgium iptv", "belgische iptv zenders"],
    "AT": ["austria iptv", "österreichische iptv sender"],
    "CH": ["switzerland iptv", "schweizer iptv sender"],
    "PL": ["poland iptv", "polskie kanały iptv"],
    "CZ": ["czech iptv", "české iptv kanály"],
    "SK": ["slovakia iptv", "slovenské iptv kanály"],
    "HU": ["hungary iptv", "magyar iptv csatornák"],
    "RO": ["romania iptv", "canale iptv românești"],
    "BG": ["bulgaria iptv", "български iptv канали"],
    "GR": ["greece iptv", "ελληνικά iptv κανάλια"],
    "HR": ["croatia iptv", "hrvatski iptv kanali"],
    "RS": ["serbia iptv", "srpski iptv kanali"],
    "BA": ["bosnia iptv", "bosanski iptv kanali"],
    "AL": ["albania iptv", "kanale iptv shqiptare"],
    "MK": ["macedonia iptv", "македонски iptv канали"],
    "ME": ["montenegro iptv", "crnogorski iptv kanali"],
    "SI": ["slovenia iptv", "slovenski iptv kanali"],
    "RU": ["russia iptv", "русские iptv каналы"],
    "UA": ["ukraine iptv", "українські iptv канали"],
    "SE": ["sweden iptv", "svenska iptv kanaler"],
    "NO": ["norway iptv", "norske iptv kanaler"],
    "DK": ["denmark iptv", "danske iptv kanaler"],
    "FI": ["finland iptv", "suomalaiset iptv kanavat"],
    "AZ": ["azerbaijan iptv", "azərbaycan iptv kanalları"],
    "GE": ["georgia iptv", "ქართული iptv არხები"],
    "AM": ["armenia iptv", "հայկական iptv ալիքներ"],
    "IR": ["iran iptv", "کانال های iptv ایرانی"],
    "EG": ["egypt iptv", "قنوات iptv مصرية"],
    "SA": ["saudi iptv", "قنوات iptv سعودية"],
    "AE": ["emirates iptv", "قنوات iptv إماراتية"],
    "IQ": ["iraq iptv", "قنوات iptv عراقية"],
    "IL": ["israel iptv", "ערוצי iptv ישראל"],
    "IN": ["india iptv", "भारतीय iptv चैनल"],
    "PK": ["pakistan iptv", "پاکستانی iptv چینلز"],
    "BD": ["bangladesh iptv", "বাংলাদেশি iptv চ্যানেল"],
    "ID": ["indonesia iptv", "saluran iptv indonesia"],
    "MY": ["malaysia iptv", "saluran iptv malaysia"],
    "TH": ["thailand iptv", "ช่อง iptv ไทย"],
    "VN": ["vietnam iptv", "kênh iptv việt nam"],
    "PH": ["philippines iptv", "mga channel ng iptv pilipinas"],
    # "CN" YOK: Çin kategorisi kullanıcı kararıyla kalıcı kaldırıldı
    # (2026-12-30); bot Çin'i aramaz, ayrıca is_cin_kaydi() toplama
    # aşamasında da Çin kayıtlarını eler.
    "TW": ["taiwan iptv", "台灣 iptv 頻道"],
    "JP": ["japan iptv", "日本のiptvチャンネル"],
    "KR": ["korea iptv", "한국 iptv 채널"],
    "BR": ["brazil iptv", "canais iptv brasileiros"],
    "MX": ["mexico iptv", "canales iptv mexicanos"],
    "AR": ["argentina iptv", "canales iptv argentinos"],
    "CO": ["colombia iptv", "canales iptv colombianos"],
    "CL": ["chile iptv", "canales iptv chilenos"],
    "PE": ["peru iptv", "canales iptv peruanos"],
    "US": ["usa iptv", "american iptv channels"],
    "GB": ["uk iptv", "british iptv channels"],
    "CA": ["canada iptv", "canadian iptv channels"],
    "AU": ["australia iptv", "australian iptv channels"],
}
MAX_REPOS = 35               # taranacak depo üst sınırı
MAX_FILES_PER_REPO = 60
MAX_FILE_BYTES = 10_000_000
# İçerik (kod) araması sınırları — Actions süresi ve GitHub kod
# araması kotası (dakikada 10 istek) patlamasın diye dar tutulur.
CODE_SEARCH_TERMS = ("#EXTINF", "#EXTM3U")
CODE_SEARCH_EXTS = ("m3u", "m3u8", "ts", "txt")
CODE_SEARCH_PAGES = 2        # (terim × uzantı) sorgusu başına sayfa
CODE_SEARCH_PER_PAGE = 50
CODE_SEARCH_MAX_FILES = 300  # indirilecek dosya toplam üst sınırı
CODE_SEARCH_COUNTRY_PER_PAGE = 30  # ülke sorgusu: tek sayfa, 30 sonuç
EXCLUDED_OWNERS = {"iptv-org", "free-tv"}   # kaynak DEĞİL (kesin kural)
EXCLUDED_NAME_PARTS = ("iptv-org", "free-tv")

# Sabit kaynaklar (kullanıcı kararı, 2026-12-29): Japon kanalları
# Çinli bakıcıların Japonya listelerinden geldi; bu depolar arama
# sonucuna bakılmaksızın HER tur doğrudan taranır ve MAX_REPOS
# sınırına sayılmaz. Kayıtlar mevcut tarama + filtre + test hattından
# aynen geçer; dosya yolu ülke ipucu vermezse ipucu JP sayılır
# (tvg-id ve grup kodu her zamanki gibi önceliklidir).
FIXED_SOURCE_REPOS = (
    "wanghailing0119/IPTV-JAPAN-M3U",
    "yashanlangzi/iptv-m3u-Japan",
    "yuncheng2006/iptv-m3u",
    "Jsan-PC/IPTV_JP",
    "MrKagesan/JP-IPTV",
    "DimaSvitenko2009/IPTV-JP",
    "satohtoshiaki89/-iptv-jp-vn",
    "gaofeng21cn/japan-iptv",
)

FETCH_TIMEOUT = 5            # saniye (ana/variant listesi)
SEG_TIMEOUT = 5              # saniye (ilk parça sınaması)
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


# ------------------------------------------------------- ücretli kuralı
# Kullanıcı kararı (2026-12-29): ücretli/premium markalı kanallar da
# sınanır; sınamayı geçemeyen listeye girmez (2026-12-28'deki
# "sınanmadan girer" kararı İPTAL). Tek grup düzeninde sınamayı geçen
# ücretliler "Bot" grubunun ÜSTÜNDE sıralanır, ayrı kategori yoktur;
# premium işareti yalnız bu sıralama içindir.
# YALNIZ aşağıdaki çekirdek markalar premium sayılır; "sport" ya da
# "hd" gibi genel sözcükler tek başına premium işareti DEĞİLDİR.
PREMIUM_RE = re.compile(
    r"(?i)(\bbein\b|beinsports|\bsky\b|dazn|canal\s*\+|canal\s+plus"
    r"|digiturk|d[\s\-]?smart|tivibu|exxen|\bs\s?sport\b|ssport"
    r"|movistar|rmc\s+sport|\bpremiere\b|\bhbo\b)")


def is_premium(group, name):
    """Ücretli/premium marka denetimi: ad ya da grupta çekirdek marka."""
    text = f"{group or ''} {name or ''}"
    return bool(PREMIUM_RE.search(text))


def mark_premium_entries(candidates):
    """Ücretli işaretini uygular; işaretli kayıtları sırayla döner.

    İşaret, kaydın kendisinde de (e["premium"] = True) güncellenir.
    Önceki turlardan "Bot XX Ücretli" grubuyla gelen kayıtlar da
    (e["premium"] zaten True) işaretli sayılır. İşaret 2026-12-29
    kuralıyla yalnız sıralama içindir; işaretli kayıtlar da sınanır.
    """
    marked = []
    for e in candidates:
        if e.get("premium") or is_premium(e["group"], e["name"]):
            e["premium"] = True
            marked.append(e)
    return marked


def split_passing_entries(passing):
    """Sınamayı geçenleri (ücretli blok, çalışanlar) diye ayırır.

    Her iki listede de giriş sırası korunur. Sınamayı geçemeyenler
    (ücretli olsun olmasın) bu fonksiyona hiç ulaşmaz: 2026-12-29
    kuralıyla listeye girmezler.
    """
    premium = [e for e in passing if e.get("premium")]
    working = [e for e in passing if not e.get("premium")]
    return premium, working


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


# ------------------------------------------------------- içerik filtresi
# Kullanıcı şartnamesi (2026-12-28): Bot listesine YALNIZ gerçek canlı
# TV kanalları girer. Aşağıdaki kayıt düzeyi eleme; liste düzeyi
# (ENDLIST/VOD, ses-only varyant, parça denetimi) test_stream içindedir.

# Depo içi dosya yolu ipuçları: test/fixture/sample/demo dosyaları ve
# VOD arşiv klasörleri (movies/series/vod ...) hiç indirilmez.
TEST_PATH_RE = re.compile(
    r"(?i)(^|[/._\-])(test|tests|testing|fixture|fixtures|sample|samples"
    r"|demo|demos)([/._\-]|$)")
VOD_PATH_RE = re.compile(
    r"(?i)(^|[/._\-])(vod|movies?|series|serials?|films?|diziler|filmler)"
    r"([/._\-]|$)")

# Kanal adı ipuçları: bilinen test içerikleri + test/sample/demo işaretleri.
# (Not: "America's Test Kitchen" gibi gerçek adlar elenmesin diye çıplak
# "test" sözcüğü tek başına yetmez; kalıplar aşağıdakilerle sınırlıdır.)
TEST_NAME_RE = re.compile(
    r"(?i)(\bbig\s*buck\s*bunny|\bmux\s*test|\bhls\s*test|\btest\s*(stream"
    r"|channel|kanal|tv|signal|pattern|card|yay[ıi]n)|\btest\s*\d"
    r"|\bfixture\b|\bsample\b|\bdemo\b|^\s*test\b)")
TEST_ID_RE = re.compile(r"(?i)(^test([.\-_]|$)|[.\-_]test[.\-_]|[.\-_]test$)")

PODCAST_RE = re.compile(r"(?i)(podcast|подкаст)")

# Radyo / ses-only ipuçları: ad ya da grupta radio/radyo/fm (ve başlıca
# dillerde karşılıkları), bit hızı son eki (örn. "·128k"), ses dosyası
# uzantılı ya da icecast/shoutcast/zeno adresleri.
RADIO_NAME_RE = re.compile(
    r"(?i)(\bradio\b|\bradyo\b|\bfm\b|(?<![а-яё])радио(?![а-яё])"
    r"|راديو|رادیو|电台|廣播|广播)")
RADIO_BITRATE_RE = re.compile(r"(?i)(·\s*\d{2,3}\s*k\b|\b\d{2,3}\s*kbps\b)")
RADIO_URL_RE = re.compile(
    r"(?i)(icecast|shoutcast|zeno\.fm|/listen/"
    r"|\.(mp3|aac|m4a|ogg|opus)($|\?))")

# VOD ipuçları: grup adı film/dizi arşivi ise; ad bölüm/bölüm kodu
# (S01E02) ya da parantez içinde yıl taşıyorsa (film kayıtları).
VOD_GROUP_RE = re.compile(
    r"(?i)\b(vod|video on demand|movies?|films?|series|tv shows"
    r"|diziler|filmler)\b")
VOD_NAME_RE = re.compile(
    r"(?i)(S\d{1,2}E\d{1,2}\b|\(\s*(?:19|20)\d{2}\s*\)|\bVOD\b)")


def content_filter_reason(entry):
    """Kayıt içerik filtresinden geçemezse eleme türünü döndürür.

    Dönüş: "test" | "podcast" | "radyo" | "vod" | None (geçer).
    Sıra, rapor kırılımında tek türe saymak içindir.
    """
    name = entry.get("name") or ""
    group = entry.get("group") or ""
    url = entry.get("url") or ""
    tvg_id = entry.get("tvg_id") or ""
    path = entry.get("path") or ""
    text = f"{group} {name}"
    if (path and TEST_PATH_RE.search(path)) \
            or TEST_NAME_RE.search(name) or TEST_ID_RE.search(tvg_id):
        return "test"
    if PODCAST_RE.search(text):
        return "podcast"
    if RADIO_NAME_RE.search(text) or RADIO_BITRATE_RE.search(name) \
            or RADIO_URL_RE.search(url):
        return "radyo"
    if VOD_GROUP_RE.search(group) or VOD_NAME_RE.search(name) \
            or (path and VOD_PATH_RE.search(path)):
        return "vod"
    return None


# ------------------------------------------------ bozuk ad (teknik eleme)
# KULLANICI KURALI DEĞİŞMEZ: kilitli eleme listesi yalnız VOD, radyo,
# podcast, test, +18 ve tekrarlardır. Aşağıdaki denetim bir İÇERİK
# elemesi DEĞİLDİR; içeriğe hiç bakmaz. Bazı kaynak EXTINF satırlarında
# kanal adı, user-agent dizgesini yutarak teknik olarak kırık gelir
# (örn. 'INT: like Gecko) Chrome/120.0.0.0 Safari/537.36" ...').
# Böyle bir "ad" gerçek bir kanal adı değildir; kayıt bozuktur ve
# yalnız bu kırık kayıtlar elenir (2026-12-29 yaması).

# User-agent dizgesinden kopup kanal adına karışan parçalar.
BOZUK_AD_ISARETLERI = ("like Gecko", "Chrome/", "Safari/", "Mozilla/")


def is_bozuk_ad(name):
    """Kanal adı user-agent parçası taşıyorsa True (teknik bozuk ad)."""
    if not name:
        return False
    return any(isaret in name for isaret in BOZUK_AD_ISARETLERI)


# --------------------------------------------------------- Çin kuralı
# Kullanıcı kararı (2026-12-30): Çin kategorisi kalıcı olarak
# kaldırıldı. Bot Çin'i ARAMAZ (COUNTRY_SEARCH'te CN yok) ve
# topladığı kayıtlar arasında Çin kayıtlarını listeye ALMAZ: ülke
# kodu CN olan, adı "CN:" ile başlayan ya da adında Çince (Han)
# karakter taşıyan kayıt elenir. Bu, kullanıcının açıkça istediği
# ülke elemesidir; kilitli içerik eleme listesiyle (VOD/radyo/
# podcast/test/+18/tekrar) karıştırılmamalıdır.
#
# JP KORUMASI (kritik): Japon kanalları da kanji (Han) kullanır.
# Şu kayıtlar bu kuralın DIŞINDADIR:
#   - ülke kodu JP olanlar ve adı "JP:" ile başlayanlar;
#   - JP sabit kaynaklarından (FIXED_SOURCE_REPOS) gelen kayıtlar:
#     o depoların işi Japon listeleridir, onlardan gelen bir
#     kaydın adındaki Han Japonca kanjidir. Sabit kaynak kaydı
#     tvg-id/grup yüzünden başka ülke kodu almış olsa bile kaynak
#     denetimi onu yine korur.

HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def is_cin_kaydi(entry):
    """Çin kaydı mı? (JP kayıtları ve JP sabit kaynakları hariç.)"""
    name = entry.get("name") or ""
    cc = (entry.get("cc") or "").upper()
    if cc == "JP" or name.startswith("JP:"):
        return False
    if (entry.get("source") or "") in FIXED_SOURCE_REPOS:
        return False
    if cc == "CN" or name.startswith("CN:"):
        return True
    return bool(HAN_RE.search(name))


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


_GROUP_CODE_RE = re.compile(r"^\s*([A-Za-z]{2})(?=[\s|\-:]|$)")

# Grup öneki eşlemesinde geçerli kodlar: bilinen kodlar (VALID_CODES)
# + arama ülkeleri (COUNTRY_SEARCH anahtarları). TW yalnız
# COUNTRY_SEARCH'te var (COUNTRY_ALIASES'ta yok); diğer
# çözümleyicilerin davranışı değişmesin diye birleşim yalnız
# burada kullanılır.
_GROUP_CODES = VALID_CODES | set(COUNTRY_SEARCH)


def country_from_group(group):
    """Grup başlığının BAŞINDAKİ ülke kısaltmasını çözer.

    Listeler grupları sıkça ülke koduyla başlatır: "TR | Ulusal /
    Genel", "JP - Anime", "DE: Nachrichten", "TR Genel", tek başına
    "TR". Kod, bilinen ülke kodlarından biriyle TAM sınırda
    eşleşmelidir; "TRT | Genel" içindeki TR sayılmaz. Çözülemezse
    None. (Kullanıcı düzeltmesi, 2026-12-29; cehri50 listesi örneği.)
    """
    if not group:
        return None
    m = _GROUP_CODE_RE.match(group)
    if not m:
        return None
    cc = m.group(1).upper()
    if cc in _GROUP_CODES:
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
            # "Bot" (eski) ve "Bot TR" gibi ülke kategorilerinin hepsi.
            block_is_bot = group == "bot" or group.startswith("bot ")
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


# Kullanıcı kararı (2026-12-29): "Canlı TV" ve "Radyo" grupları Canlı
# bölümünden kalıcı olarak kaldırıldı; bot bu grupları temel listeye
# hiçbir koşulda geri eklemez (kutuda yeniden belirseler bile taşınmaz).
REMOVED_BASE_GROUPS = {"Canlı TV".casefold(), "Radyo".casefold()}


def strip_removed_base_groups(text):
    """M3U metninden REMOVED_BASE_GROUPS gruplarının kayıtlarını çıkarır.

    Diğer her şey (başlık, diğer gruplar, satır sırası) AYNEN korunur;
    strip_bot_group ile aynı blok mantığını kullanır.
    """
    out = []
    block = []          # o anki #EXTINF bloğunun satırları
    block_dropped = False

    def flush():
        if block and not block_dropped:
            out.extend(block)

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXTINF"):
            flush()
            block = [raw]
            attrs = dict(ATTR_RE.findall(line))
            group = (attrs.get("group-title") or "").strip().casefold()
            block_dropped = group in REMOVED_BASE_GROUPS
        elif block and line.startswith("#"):
            block.append(raw)          # #EXTVLCOPT vb. kayıt satırları
        elif block:
            block.append(raw)          # adres satırı: blok biter
            flush()
            block = []
            block_dropped = False
        else:
            out.append(raw)
    flush()
    return "\n".join(out).strip("\n") + "\n"


def strip_bozuk_ad_entries(text):
    """M3U metninden bozuk adlı kayıtları metin düzeyinde çıkarır.

    Ad, parse_m3u ile aynı yoldan çözülür (_name_after_attrs, olmazsa
    tvg-name); is_bozuk_ad denetimini geçemeyen bloğun tamamı (EXTINF
    + ek satırlar + adres) düşer. Diğer her şey (başlık, gruplar,
    satır sırası) AYNEN korunur; strip_bot_group ile aynı blok
    mantığını kullanır. Amaç: eski kutudan temel listeye taşınan
    kırık kayıtların her tur listenin başına geri gelmesini kesmek.
    Bu da bir içerik elemesi değildir; yalnız teknik bozuk adlardır.
    """
    out = []
    block = []          # o anki #EXTINF bloğunun satırları
    block_dropped = False

    def flush():
        if block and not block_dropped:
            out.extend(block)

    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("#EXTINF"):
            flush()
            block = [raw]
            attrs = dict(ATTR_RE.findall(line))
            name = _name_after_attrs(line) or \
                (attrs.get("tvg-name") or "").strip()
            block_dropped = is_bozuk_ad(name)
        elif block and line.startswith("#"):
            block.append(raw)          # #EXTVLCOPT vb. kayıt satırları
        elif block:
            block.append(raw)          # adres satırı: blok biter
            flush()
            block = []
            block_dropped = False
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
    # Genel + Kürtçe sorgular 2 sayfa; ülke sorguları (İngilizce + kendi
    # dili + ülke kısaltması) 1 sayfa — ülke ülke arama, şişirmeden.
    queries = [(q, (1, 2)) for q in SEARCH_QUERIES]
    for code, pair in COUNTRY_SEARCH.items():
        for q in pair:
            queries.append((q, (1,)))
        # Kullanıcı kararı (2026-12-29): ülke KISALTMASIYLA da ara
        # (örn. TR için "tr iptv"). Marka araması YOK.
        queries.append((f"{code.lower()} iptv", (1,)))
    for q, pages in queries:
        for page in pages:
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


def fixed_repos():
    """FIXED_SOURCE_REPOS depolarını tarama listesi biçiminde hazırlar.

    Dal/yıldız bilgisi GitHub API'sinden alınır; alınamazsa dal "main"
    varsayılır (tarama o depoda notla düşer, tur yine de sürer).
    """
    out = []
    for full in FIXED_SOURCE_REPOS:
        meta = {"full_name": full, "pushed_at": "",
                "default_branch": "main", "stars": 0, "hint_cc": "JP"}
        try:
            data = _gh_get_json(f"{GH_API}/repos/{full}")
            meta["pushed_at"] = data.get("pushed_at", "")
            meta["default_branch"] = (data.get("default_branch")
                                      or "main")
            meta["stars"] = data.get("stargazers_count", 0)
        except Exception as exc:
            log(f"Sabit kaynak bilgisi alınamadı ({full}): {exc}")
        out.append(meta)
    return out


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
        if not ((low.endswith(".m3u") or low.endswith(".m3u8"))
                and (node.get("size") or 0) <= MAX_FILE_BYTES):
            continue
        # Test/fixture dosyaları ve VOD arşiv klasörleri hiç indirilmez.
        if TEST_PATH_RE.search(path) or VOD_PATH_RE.search(path):
            continue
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
        # Sabit kaynaklar depo düzeyi ipucu taşıyabilir (örn. JP);
        # yalnız dosya yolundan ipucu çıkmazsa kullanılır.
        hint_cc = country_from_hint(path) or repo.get("hint_cc")
        for e in parse_m3u(text):
            tvg_cc = country_of(e["tvg_id"])
            # Öncelik: tvg-id > grup başlığındaki ülke kodu > dosya ipucu.
            group_cc = country_from_group(e["group"])
            e["cc"] = tvg_cc or group_cc or hint_cc or "INT"
            e["cc_hint"] = path if (not tvg_cc and not group_cc
                                    and hint_cc) else ""
            e["source"] = full
            e["path"] = path
            entries.append(e)
    return entries, used_files, ""


def discover_code_files():
    """GitHub KOD aramasıyla liste dosyalarını bulur (kullanıcı
    kararı, 2026-12-29).

    Depo adı aramasının kaçırdığı, adı alakasız depoları da yakalar:
    her M3U listesi "#EXTINF" satırı ve "#EXTM3U" başlığı içerdiği
    için dosya İÇERİĞİ aranır. Uzantılar: m3u, m3u8, ts, txt (bazı
    listeler .ts / .txt uzantısıyla yükleniyor).

    Kod araması kimlik doğrulama ister: GH_TOKEN yoksa adım atlanır
    (bot ÇÖKMEZ), dönüşteki not rapora yazılır.

    Güncellik kararı: bu dosyalar "son 3 ay" depo kuralına TABİ
    DEĞİLDİR; arama sonuçları güncelliğe yakın sıralanır ve dosyanın
    kendisi bir liste olduğu için içerik taze sayılır.

    Ülke sorguları (kullanıcı kararı, 2026-12-29): genel sorgulardan
    sonra her ülke için grup işaretiyle de aranır — listelerde gruplar
    group-title="TR | ..." diye yazıldığı için sorgu, dosyada hem
    "#EXTINF" hem group-title="{CC} geçmesini ister. Ülke başına tek
    sorgu, ilk sayfa; uzantı kısıtı yok. İndirilecek dosya sınırı
    (CODE_SEARCH_MAX_FILES) dolarsa kalan ülke sorguları atlanır ve
    bu, dönüş notuna yazılır.

    Dönüş: ([(repo, dal, yol), ...], not)
    """
    if not GH_TOKEN:
        return [], "token yok (GITHUB_TOKEN), içerik araması atlandı"
    found = {}
    first = True

    def collect(items):
        for it in items:
            repo = it.get("repository") or {}
            full = repo.get("full_name", "")
            path = it.get("path", "")
            if not full or not path:
                continue
            owner = full.split("/")[0].casefold()
            low = full.casefold()
            if owner in EXCLUDED_OWNERS or any(
                    p in low for p in EXCLUDED_NAME_PARTS):
                continue
            if repo.get("private") or repo.get("archived"):
                continue
            # Test/fixture ve VOD arşiv yolları hiç indirilmez
            # (scan_repo ile aynı kural).
            if TEST_PATH_RE.search(path) or VOD_PATH_RE.search(path):
                continue
            found[(full, path)] = (
                full, repo.get("default_branch") or "HEAD", path)

    def ask(url):
        nonlocal first
        if not first:
            # Kod araması kotası: dakikada 10 istek.
            time.sleep(7)
        first = False
        return _gh_get_json(url)

    # 1) Genel sorgular: terim × uzantı.
    for term in CODE_SEARCH_TERMS:
        for ext in CODE_SEARCH_EXTS:
            for page in range(1, CODE_SEARCH_PAGES + 1):
                q = urllib.parse.quote(f'"{term}" extension:{ext}')
                url = (f"{GH_API}/search/code?q={q}"
                       f"&per_page={CODE_SEARCH_PER_PAGE}&page={page}")
                try:
                    data = ask(url)
                except Exception as exc:
                    note = f"kod araması yarıda kesildi: {exc}"
                    log(note)
                    return list(found.values())[:CODE_SEARCH_MAX_FILES], note
                items = data.get("items", [])
                collect(items)
                if len(items) < CODE_SEARCH_PER_PAGE:
                    break

    # 2) Ülke sorguları: ülke başına tek sorgu, ilk sayfa.
    note = ""
    skipped = []
    for cc in COUNTRY_SEARCH:
        if len(found) >= CODE_SEARCH_MAX_FILES:
            skipped.append(cc)
            continue
        q = urllib.parse.quote(f'"#EXTINF" group-title="{cc}')
        url = (f"{GH_API}/search/code?q={q}"
               f"&per_page={CODE_SEARCH_COUNTRY_PER_PAGE}&page=1")
        try:
            data = ask(url)
        except Exception as exc:
            note = f"kod araması yarıda kesildi: {exc}"
            log(note)
            return list(found.values())[:CODE_SEARCH_MAX_FILES], note
        collect(data.get("items", []))
    if skipped:
        note = (f"dosya sınırı ({CODE_SEARCH_MAX_FILES}) doldu, ülke "
                f"sorguları atlandı: {', '.join(skipped)}")
        log(note)
    files = list(found.values())[:CODE_SEARCH_MAX_FILES]
    log(f"Kod araması: {len(files)} liste dosyası bulundu.")
    return files, note


def fetch_code_files(files):
    """Kod aramasıyla bulunan dosyaları indirip kayıtları çıkarır.

    Dosyalar scan_repo ile AYNI ayrıştırma hattına girer; içerik
    filtreleri, ücretli kuralı ve sınama ana akışta aynen uygulanır.
    Dönüş: (kayıtlar, kullanılan_dosya_sayısı)
    """
    entries = []
    used_files = 0
    for full, branch, path in files:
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
            tvg_cc = country_of(e["tvg_id"])
            # Öncelik: tvg-id > grup başlığındaki ülke kodu > dosya ipucu.
            group_cc = country_from_group(e["group"])
            e["cc"] = tvg_cc or group_cc or hint_cc or "INT"
            e["cc_hint"] = path if (not tvg_cc and not group_cc
                                    and hint_cc) else ""
            e["source"] = full
            e["path"] = path
            entries.append(e)
    return entries, used_files


# ------------------------------------------------------------ birikim

_PREFIX_RE = re.compile(r"^([A-Z]{2,3}):\s+")


def _previous_from_m3u(text, source_label):
    """Önceki Bot kayıtlarını ("Bot" / "Bot XX" grupları) geri yükler."""
    out = []
    for e in parse_m3u(text):
        g = (e["group"] or "").strip()
        gl = g.casefold()
        if gl != "bot" and not gl.startswith("bot "):
            continue
        # "Bot TR Ücretli" grubu: kayıt ücretli işaretlidir (işaret
        # ana akışta yalnız sıralama içindir; kayıt yine sınanır).
        if "ücretli" in gl or "ucretli" in gl:
            e["premium"] = True
        cc = country_of(e["tvg_id"])
        m = _PREFIX_RE.match(e["name"] or "")
        if m:
            if not cc:
                cc = m.group(1)
            e["name"] = e["name"][m.end():]
        if not cc:
            # Ülke kategorisinin son ekinden de çözülebilir: "Bot TR"
            # (ücretli eşi: "Bot TR Ücretli").
            mg = re.fullmatch(r"bot\s+([A-Za-z]{2,3})(?:\s+(?:ücretli|ucretli))?",
                              g, re.IGNORECASE)
            if mg:
                cand = mg.group(1).upper()
                if cand == "INT" or cand in VALID_CODES:
                    cc = "GB" if cand == "UK" else cand
        e["cc"] = cc or "INT"
        e["path"] = ""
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


def load_base(bin_text):
    """Temel listeyi kutudaki listeden alır.

    Bot grupları ve kaldırılan "Canlı TV"/"Radyo" grupları ayıklanır;
    bozuk adlı (user-agent parçası yutmuş) kayıtlar da düşer — bu bir
    içerik elemesi değil, teknik bozuk kayıt temizliğidir; yoksa eski
    kutudaki kırık kayıtlar her tur temel listenin başına taşınırdı.
    Kalan Bot dışı kayıtlar aynen korunur. Ayrı temel liste dosyası
    (--base) artık YOKTUR; tek kaynak kutunun kendisidir, böylece
    kaldırılan 19 kanal hiçbir dosyadan geri gelemez.

    Kutu başarıyla okunduysa boş temel geçerlidir: (başlık, not) döner
    ve bot yalnız Bot gruplarıyla sürer. Kutu okunamadıysa (None/boş)
    (None, not) döner; çağıran botu durdurur, kutuya dokunulmaz.
    """
    if not bin_text:
        return None, "kutu okunamadı"
    base = strip_removed_base_groups(strip_bot_group(bin_text))
    base = strip_bozuk_ad_entries(base)
    if parse_m3u(base):
        return base, "kutu (Bot + kaldırılan gruplar ayıklandı)"
    return ("#EXTM3U\n",
            "kutu (temel liste boş; Canlı TV/Radyo kullanıcı kararıyla kaldırıldı)")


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


# ------------------------------------------------------ ülke önceliği
# Kullanıcı kararı (2026-12-29): Bot çıktısında Türk ve Japon
# kanallar her zaman en başta olur. Ücretli blok yine en üsttedir;
# ücretli bloğun İÇİNDE ve çalışan (ücretli olmayan) kayıtların
# içinde sıra: önce TR, sonra JP, sonra diğer ülkeler. Favori
# korumayla eklenen kayıtlar da aynı önceliğe uyar.
#
# DÜZELTME (2026-12-29, tur #8 sonrası): sıralama önceden yalnız
# apply_favorite_protection() fonksiyonunun İÇİNDE, onun dönüş
# değerine uygulanıyordu; main akışında çıktı öncesi bağımsız bir
# sıralama adımı yoktu ve tur #8'in ücretli bloğu kutuya sırasız
# (kaynak sırasında) yazıldı. Artık sıralama TEK noktada toplanır:
# build_final_entries(), main'de bütün birleştirme/eklemeler
# (favori koruma dahil) bittikten sonra, çıktı yazılmadan hemen
# önce, listelerin SON hâline bir kez uygulanır.

COUNTRY_PRIORITY = {"TR": 0, "JP": 1}


def country_priority_rank(entry):
    """Ülke öncelik sırası: TR=0, JP=1, diğerleri=2."""
    return COUNTRY_PRIORITY.get((entry.get("cc") or "").upper(), 2)


def order_country_priority(entries):
    """Kayıtları ülke önceliğine göre sıralar: TR, JP, diğerleri.

    Python'un sorted() KARARLI sıralaması kullanılır: aynı öncelikteki
    kayıtların göreli sırası aynen korunur.
    """
    return sorted(entries, key=country_priority_rank)


def build_final_entries(premium_entries, working_entries):
    """Son Bot listesini kurar: ücretli blok üstte, sonra çalışanlar.

    Ülke önceliği (TR > JP > diğerleri, kararlı sıralama) her bloğun
    SON hâline burada, bir kez uygulanır. main bunu bütün
    birleştirme/eklemeler bittikten sonra, çıktı yazılmadan hemen
    önce çağırır; sıralamanın tek noktası burasıdır.
    """
    return order_country_priority(premium_entries) \
        + order_country_priority(working_entries)


# ------------------------------------------------------ favori koruma
# Kullanıcı kararı (2026-12-29): kullanıcı bir Bot kanalını favoriye
# eklerse o kanal haftalık yenilemede kaybolmaz. Uygulama, favori Bot
# kanallarını (ad/grup/URL) bu kutuya {"favorites":[...]} olarak yazar;
# bot her turda kutuyu okur ve listedeki kayıtları (o turda bulunamasa
# ya da sınamadan geçemese bile) zorla listeye dahil eder. Koruma,
# kanal favoriden çıkarılınca biter (uygulama kutuyu günceller).
FAV_PROTECT_URL = "https://api.npoint.io/3404779a69f210334bc2"


def load_protected_favorites(url=FAV_PROTECT_URL):
    """Koruma kutusundaki favori Bot kayıtlarını giriş sözlüklerine çevirir.

    Dönüş: (kayıtlar, not). Kutu okunamazsa bot durmaz: ([], not) döner
    ve tur korumasız sürer. Yalnız "Bot ..." grupları kabul edilir
    (uygulama da yalnız onları yazar); ülke kodu ve ücretli işareti
    _previous_from_m3u ile aynı kuralla grup adından çözülür. Aynı
    adres bir kez alınır.
    """
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as resp:
            doc = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as exc:
        return [], f"koruma kutusu okunamadı: {exc}"
    out = []
    seen = set()
    items = doc.get("favorites") if isinstance(doc, dict) else None
    for it in items or []:
        if not isinstance(it, dict):
            continue
        name = (it.get("name") or "").strip()
        group = (it.get("group") or "").strip()
        u = (it.get("url") or "").strip()
        gl = group.casefold()
        if not u or u in seen:
            continue
        if gl != "bot" and not gl.startswith("bot "):
            continue
        seen.add(u)
        premium = "ücretli" in gl or "ucretli" in gl
        cc = None
        mg = re.fullmatch(r"bot\s+([A-Za-z]{2,3})(?:\s+(?:ücretli|ucretli))?",
                          group, re.IGNORECASE)
        if mg:
            cand = mg.group(1).upper()
            if cand == "INT" or cand in VALID_CODES:
                cc = "GB" if cand == "UK" else cand
        out.append({
            "name": name or "Kanal",
            "tvg_id": "",
            "logo": "",
            "group": group,
            "url": u,
            "cc": cc or "INT",
            "premium": premium,
            "path": "",
            "cc_hint": "",
            "source": "favori-koruma",
        })
    return out, f"{len(out)} korunan kayıt"


def apply_favorite_protection(premium_entries, working, protected):
    """Korunan favorileri listelere zorla dahil eder.

    Adresi listede zaten olan kayıt aynen kalır (yinelenmez). Olmayan
    kayıt, +18 ve içerik filtrelerinden geçerse (donmuş kayıt daha önce
    bu filtrelerden geçmiş olur; bu denetim ek güvencedir) ücretliyse
    ücretli bloğuna, değilse çalışanlara katılır. Çin kuralı
    (2026-12-30) burada da geçerlidir: korunan kayıt Çin kaydıysa
    eklenmez (JP korunan kayıtlar is_cin_kaydi() ile korunur).

    Bu fonksiyon SIRALAMA YAPMAZ (2026-12-29 düzeltmesi): birleşmiş
    listeleri olduğu gibi döner; ülke önceliği sıralaması main'de,
    bütün birleştirme/eklemeler bittikten sonra, çıktı yazılmadan
    hemen önce build_final_entries() ile SON hâle bir kez uygulanır.
    Dönüş: (ücretli_birleşmiş, çalışan_birleşmiş,
            {"eklenen": n, "filtrelenen": m})
    """
    present = {e["url"] for e in premium_entries}
    present |= {e["url"] for e in working}
    prot_premium, prot_working = [], []
    skipped = 0
    for e in protected:
        if e["url"] in present:
            continue
        if is_adult(e["group"], e["name"]) or content_filter_reason(e) \
                or is_cin_kaydi(e):
            skipped += 1
            continue
        if e.get("premium"):
            prot_premium.append(e)
        else:
            prot_working.append(e)
        present.add(e["url"])
    stats = {"eklenen": len(prot_premium) + len(prot_working),
             "filtrelenen": skipped}
    return premium_entries + prot_premium, working + prot_working, stats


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


SEG_MIN_BYTES = 4096         # ilk parçada aranan en küçük gerçek veri
SEG_HEAD_BYTES = 1 << 16     # sıkılaştırma (2026-12-30 denemesi): ilk
                             # parçada aranan veri 64 KB; parça bundan
                             # küçükse tamamı gelmeli (bkz. _fetch_segment)
SEG_FETCH_LIMIT = 1 << 18    # parça okuma üst sınırı (256 KB, eski değer)
VOD_MAX_SECONDS = 7200       # ENDLIST'li listenin canlı sayılma eşiği


def _fetch_bytes(url, timeout, limit=1 << 18, byte_range=None):
    """(durum_kodu, baytlar) döndürür; hata olursa (None, b'')."""
    headers = {"User-Agent": UA}
    if byte_range:
        headers["Range"] = byte_range
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(limit)
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.read(limit)
        except Exception:
            return exc.code, b""
    except Exception:
        return None, b""


def _fetch_segment(url, timeout):
    """İlk medya parçasını indirir; (kod, veri, tam_mi) döndürür.

    Sıkılaştırma (2026-12-30 denemesi): sınama, parçadan gerçekten
    yayın verisi aktığını görmeden geçmez. tam_mi, parçanın TAMAMI
    elde edildiyse True olur:
      - 206 + Content-Range: bildirilen toplamın hepsi geldiyse, ya da
      - 200: gövde okuma sınırına (SEG_FETCH_LIMIT) ulaşmadan bittiyse
        (akış sonu = parçanın sonu).
    Toplam bilinmiyor ve veri SEG_HEAD_BYTES altında kaldıysa tam_mi
    False kalır; çağıran o kanalı eler. Hata: (None, b'', False).
    Kimlik başlıklarına dokunulmaz: istek eskisi gibi yalnız botun
    kendi UA'sını ve Range başlığını taşır.
    """
    headers = {"User-Agent": UA,
               "Range": "bytes=0-%d" % (SEG_FETCH_LIMIT - 1)}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(SEG_FETCH_LIMIT)
            if resp.status == 206:
                crange = ""
                if resp.headers is not None:
                    crange = resp.headers.get("Content-Range", "") or ""
                m = re.match(r"bytes (\d+)-(\d+)/(\d+)", crange)
                if m:
                    return resp.status, data, len(data) >= int(m.group(3))
                return resp.status, data, False
            return resp.status, data, len(data) < SEG_FETCH_LIMIT
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.read(SEG_FETCH_LIMIT), False
        except Exception:
            return exc.code, b"", False
    except Exception:
        return None, b"", False


def _media_duration(playlist_text):
    """Medya listesindeki #EXTINF sürelerinin toplamı (saniye)."""
    total = 0.0
    for line in playlist_text.splitlines():
        if line.startswith("#EXTINF:"):
            try:
                total += float(line.split(":", 1)[1].split(",", 1)[0])
            except ValueError:
                pass
    return total


_VIDEO_CODEC_RE = re.compile(
    r"(?i)(avc1|hev1|hvc1|vp09|vp08|av01|mp4v)")


def _master_audio_only(playlist_text):
    """Ana listedeki tüm varyantlar yalnız ses kodeği taşıyorsa True."""
    codecs = re.findall(r'#EXT-X-STREAM-INF:[^\n]*CODECS="([^"]*)"',
                        playlist_text)
    if not codecs:
        return False
    return all(not _VIDEO_CODEC_RE.search(c) for c in codecs)


def test_stream(url):
    """SIKI sınama: yayın gerçekten canlı TV yayını olarak açılıyor mu?

    Liste açılışı YETMEZ:
      - Ses-only ana liste (varyantların hepsi ses kodekli) elenir.
      - #EXT-X-ENDLIST taşıyan ve toplam süresi kısa (<2 sa) liste
        VOD sayılır, elenir.
      - Parçaları ses dosyası (.aac/.mp3/.m4a) olan liste elenir.
      - İlk medya parçası gerçekten iner; en az SEG_HEAD_BYTES
        (64 KB) veri gelmeli, parça 64 KB'dan küçükse tamamı
        gelmeli (sıkılaştırma, 2026-12-30 denemesi), TS ise senkron
        baytı (0x47), MP4 parçası ise kutu imzası (ftyp/styp/sidx)
        denetlenir.
    Düz akış: 200/206 + en az 1 KB veri; ID3 başlıklı (ses) elenir.
    """
    low = url.lower().split("?")[0]
    if ".m3u8" not in low and ".m3u" not in low:
        code, data = _fetch_bytes(url, SEG_TIMEOUT, limit=1 << 15,
                                  byte_range="bytes=0-32767")
        if code not in (200, 206) or len(data) < 1024:
            return False
        if data[:3] == b"ID3":
            return False    # ses akışı (radyo), TV değil
        return True
    code, text = _fetch(url, FETCH_TIMEOUT)
    if code != 200 or "#EXTM3U" not in text:
        return False
    if "#EXT-X-STREAM-INF" in text:
        if _master_audio_only(text):
            return False
        variant = _first_target(text, url)
        if not variant:
            return False
        code, text = _fetch(variant, FETCH_TIMEOUT)
        if code != 200 or "#EXTM3U" not in text:
            return False
        url = variant
    if "#EXTINF" not in text:
        return False
    if "#EXT-X-ENDLIST" in text and _media_duration(text) < VOD_MAX_SECONDS:
        return False        # kısa VOD listesi; canlı yayın değil
    seg = _first_target(text, url)
    if not seg:
        return False
    seg_low = seg.lower().split("?")[0]
    if seg_low.endswith((".aac", ".mp3", ".m4a")):
        return False        # ses-only yayın (radyo)
    code, data, seg_complete = _fetch_segment(seg, SEG_TIMEOUT)
    if code not in (200, 206):
        return False
    if len(data) < SEG_HEAD_BYTES and not seg_complete:
        return False
    if seg_low.endswith(".ts"):
        if data[0:1] != b"\x47":
            return False
        if len(data) >= 189 and data[188:189] != b"\x47":
            return False
    elif seg_low.endswith((".m4s", ".mp4", ".cmfv", ".m4v")):
        if not any(sig in data[:16] for sig in (b"ftyp", b"styp", b"sidx")):
            return False
    return True


# ------------------------------------------------------------ çıktı

def extinf(entry):
    # Kanal adı AYNEN korunur (yerel alfabe dahil); önek ülke kodudur.
    name = entry["name"].replace("\n", " ").strip() or "Kanal"
    attrs = []
    if entry["tvg_id"]:
        attrs.append(f'tvg-id="{entry["tvg_id"]}"')
    if entry["logo"]:
        attrs.append(f'tvg-logo="{entry["logo"]}"')
    # TEK GRUP (kullanıcı kararı, 2026-12-29): ülke kategorileri
    # kaldırıldı; çalışan ve ücretli TÜM Bot kayıtları tek grupta:
    # group-title "Bot". Ülke kodu (cc) ve ücretli işareti yalnız iç
    # sıralama/rapor içindir, çıktı grubuna yazılmaz. Sıralama:
    # ücretliler üstte, sonra çalışanlar; her bloğun içinde ülke
    # önceliği TR > JP > diğerleri (main'deki final_entries düzeni);
    # favori korumayla eklenenler de bu gruptadır.
    attrs.append('group-title="Bot"')
    return f'#EXTINF:-1 {" ".join(attrs)},{entry["cc"]}: {name}'


def post_to_bin(post_url, merged):
    """Birleşik listeyi kutuya POST eder; geçici hatalarda yeniden dener.

    Dayanıklılık düzeltmesi (2026-12-29): 4. turda bot listeyi üretti ama
    son POST npoint'ten tek seferlik HTTP 502 aldı ve iş başarısız sayıldı.
    Artık toplam 4 deneme yapılır; bekleme 30/60/120 sn. 5xx ve ağ
    hataları yeniden denenir; 4xx (kalıcı) hatalarda deneme yapılmaz.
    """
    body = json.dumps({"m3u": merged}, ensure_ascii=False).encode("utf-8")
    waits = (30, 60, 120)
    for attempt in range(1, 5):
        try:
            req = urllib.request.Request(
                post_url, data=body, method="POST",
                headers={"User-Agent": UA, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                status = resp.status
            if status in (200, 201):
                log(f"POST deneme {attempt}/4 -> {post_url}: OK")
                return True
            log(f"POST deneme {attempt}/4 -> {post_url}: "
                f"beklenmeyen durum HTTP {status}")
            if not 500 <= status < 600:
                return False
        except urllib.error.HTTPError as exc:
            log(f"POST deneme {attempt}/4 -> {post_url}: HTTP {exc.code}")
            if not 500 <= exc.code < 600:
                return False
        except Exception as exc:
            log(f"POST deneme {attempt}/4 -> {post_url}: hata: {exc}")
        if attempt < 4:
            wait = waits[attempt - 1]
            log(f"POST {wait} sn sonra yeniden denenecek.")
            time.sleep(wait)
    return False


def main(argv=None):
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(here)
    ap = argparse.ArgumentParser(description="SAT TV Bot (GitHub depo taraması)")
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

    # Kutu okunamazsa DUR: POST yapılmaz (uzun taramaya da girilmez).
    # Kutu okunduysa boş temel de geçerlidir (Canlı TV/Radyo kaldırıldı).
    base_text, base_note = load_base(bin_text)
    if base_text is None:
        log(f"HATA: {base_note}. Çıkılıyor; kutuya dokunulmadı.")
        return 2
    if not base_text.endswith("\n"):
        base_text += "\n"
    log(f"Temel liste: {base_note} ({len(parse_m3u(base_text))} kayıt).")

    repos = discover_repos(months=args.months, max_repos=args.max_repos)

    # Sabit kaynaklar (Japonya listeleri): arama sınırına takılmadan
    # her tur taranır; aramada zaten bulunan depo ikinci kez taranmaz.
    seen_repos = {r["full_name"].casefold() for r in repos}
    added_fixed = 0
    for fr in fixed_repos():
        if fr["full_name"].casefold() not in seen_repos:
            repos.append(fr)
            seen_repos.add(fr["full_name"].casefold())
            added_fixed += 1
    log(f"Sabit kaynak: {added_fixed} depo eklendi; "
        f"toplam {len(repos)} depo taranacak.")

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

    # İçerik (kod) araması: adı alakasız depoların liste dosyaları da
    # aynı hatta katılır (kullanıcı kararı, 2026-12-29).
    code_files, code_note = discover_code_files()
    code_search_files = 0
    if code_files:
        cs_entries, code_search_files = fetch_code_files(code_files)
        all_entries.extend(cs_entries)
        log(f"Kod araması: {code_search_files} dosyadan "
            f"{len(cs_entries)} kayıt katıldı.")
    if code_note:
        log(f"Kod araması notu: {code_note}")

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

    # +18 kuralı
    candidates = []
    adult_dropped = 0
    for e in unique:
        if is_adult(e["group"], e["name"]):
            adult_dropped += 1
        else:
            candidates.append(e)

    # İçerik filtresi: yalnız gerçek canlı TV kanalları sınamaya girer
    # (test/VOD/podcast/radyo kayıt düzeyinde elenir). Bozuk ad denetimi
    # bunun yanındadır ama içerik elemesi DEĞİLDİR: teknik olarak kırık
    # (user-agent yutmuş) adları eler, aynı sayaçta ayrı alanla
    # (bozuk_ad) raporlanır; kilitli eleme listesi değişmez.
    # Çin denetimi de aynı yerdedir: kullanıcı kararıyla (2026-12-30)
    # kaldırılan Çin kategorisi, ayrı alanla (cin) raporlanır;
    # is_cin_kaydi() JP kayıtlarını ve JP sabit kaynaklarını korur.
    content_dropped = {"test": 0, "vod": 0, "podcast": 0, "radyo": 0,
                       "bozuk_ad": 0, "cin": 0}
    kept = []
    for e in candidates:
        if is_bozuk_ad(e["name"]):
            content_dropped["bozuk_ad"] += 1
            continue
        if is_cin_kaydi(e):
            content_dropped["cin"] += 1
            continue
        reason = content_filter_reason(e)
        if reason:
            content_dropped[reason] += 1
        else:
            kept.append(e)
    candidates = kept
    kurdish_found = sum(1 for e in candidates if is_kurdish(e["group"], e["name"]))
    log(f"Tekrar: {dupes} | +18 elenen: {adult_dropped} | "
        f"içerik filtresi: {content_dropped} | aday: {len(candidates)}")
    log(f"Kürtçe bulunan: {kurdish_found}")

    # Ücretli işareti (kullanıcı kararı, 2026-12-29): premium markalı
    # kayıtlar da SINANIR; sınamayı geçemeyen listeye girmez.
    # 2026-12-28'deki "sınanmadan girer" kuralı İPTAL. İşaret yalnız
    # sıralama içindir: sınamayı geçen ücretliler "Bot" grubunun
    # üstünde yer alır. Önceki turlardan gelen ücretli kayıtlar da
    # (gruplarından tanınır) aynı sınamadan geçer.
    premium_candidates = mark_premium_entries(candidates)
    test_candidates = list(candidates)
    log(f"Ücretli işaretli (sınanacak): {len(premium_candidates)} | "
        f"sınanacak toplam: {len(test_candidates)}")

    if not candidates:
        # Tarama da birikim de boş geldiyse kutudaki Bot grubunu
        # silmemek için POST yapmadan çık (örn. GitHub API kesintisi).
        log("HATA: sınanacak aday yok. Çıkılıyor; kutuya dokunulmadı.")
        return 3

    if args.limit:
        test_candidates = test_candidates[:args.limit]
        log(f"--limit: ilk {len(test_candidates)} kayıt sınanıyor.")

    working = []
    done = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(test_stream, e["url"]): e for e in test_candidates}
        for fut in as_completed(futs):
            done += 1
            if done % 500 == 0:
                log(f"  sınama {done}/{len(test_candidates)} ... çalışan {len(working)}")
            try:
                if fut.result():
                    working.append(futs[fut])
            except Exception:
                pass
    order = {id(e): i for i, e in enumerate(test_candidates)}
    working.sort(key=lambda e: order[id(e)])
    # Sınamayı geçenler ücretli bloğu / çalışanlar diye ayrılır;
    # geçemeyen ücretliler de artık listede yoktur.
    premium_entries, working = split_passing_entries(working)
    elapsed = time.time() - t0
    kurdish_working = sum(1 for e in working if is_kurdish(e["group"], e["name"]))
    working_urls = {e["url"] for e in working}
    kept_urls = working_urls | {e["url"] for e in premium_entries}
    prev_survived = len(prev_urls & kept_urls)
    log(f"Sınama bitti: {len(test_candidates)} denendi, {len(working)} çalışıyor, "
        f"{len(premium_entries)} ücretli sınamayı geçip eklendi, "
        f"{len(premium_candidates) - len(premium_entries)} ücretli elendi, "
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

    # Favori koruma (kullanıcı kararı, 2026-12-29): kutudaki korunan
    # favoriler, bu turda bulunamasalar/sınamadan geçemeseler bile
    # listeye zorla girer. Kutu okunamazsa tur korumasız sürer.
    protected, protect_note = load_protected_favorites()
    premium_all, working_all, protect_stats = apply_favorite_protection(
        premium_entries, working, protected)
    log(f"Favori koruma: {len(protected)} kayıt ({protect_note}); "
        f"{protect_stats['eklenen']} zorla eklendi, "
        f"{protect_stats['filtrelenen']} filtreye takıldı.")

    # Bot listesi: ücretliler bot kısmının EN ÜSTÜNDE (kullanıcı
    # kararı, 2026-12-29), ardından sınamadan geçenler.
    # SON SIRALAMA (2026-12-29 düzeltmesi): ülke önceliği, bütün
    # birleştirme/eklemeler (favori koruma dahil) bittikten sonra,
    # çıktı yazılmadan hemen önce, iki bloğun da SON hâline burada
    # bir kez uygulanır: her bloğun içinde TR > JP > diğerleri
    # (kararlı sıralama; blok içi eski sıra korunur). Sıralama
    # önceden favori koruma fonksiyonunun içindeydi ve tur #8'in
    # ücretli bloğu kutuya sırasız yazıldı; artık tek noktası
    # build_final_entries().
    # Temel liste birleşimde her zamanki gibi en başta, aynen kalır.
    final_entries = build_final_entries(premium_all, working_all)

    os.makedirs(args.out_dir, exist_ok=True)
    bot_lines = ["#EXTM3U"]
    for e in final_entries:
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
        posted = post_to_bin(args.post_url, merged)

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_rule": ("Yalnız GitHub'da son 3 ayda güncellenmiş halka açık "
                        "IPTV depoları; iptv-org ve Free-TV kaynak değildir."),
        "sources": source_stats,
        "code_search_files": code_search_files,
        "code_search_note": code_note,
        "total_entries": total,
        "duplicate_urls": dupes,
        "adult_dropped": adult_dropped,
        "content_dropped": content_dropped,
        "working_by_country": {
            cc: sum(1 for e in working if e["cc"] == cc)
            for cc in sorted({e["cc"] for e in working})
        },
        "tested": len(test_candidates),
        "working": len(working),
        "ucretli_eklenen": len(premium_entries),
        "ucretli_sinanan": len(premium_candidates),
        "ucretli_elenen": len(premium_candidates) - len(premium_entries),
        "ucretli_by_country": {
            cc: sum(1 for e in premium_entries if e["cc"] == cc)
            for cc in sorted({e["cc"] for e in premium_entries})
        },
        "kurdish_found": kurdish_found,
        "kurdish_working": kurdish_working,
        "previous_loaded": len(prev_urls),
        "previous_survived": prev_survived,
        "previous_note": prev_note,
        "output_groups": ["Bot"],
        "siralama_notu": ("Ücretli blok üstte; her bloğun içinde ülke "
                          "önceliği TR > JP > diğerleri (kararlı "
                          "sıralama; favori korumayla eklenenler dahil)."),
        "favori_koruma": {
            "okunan": len(protected),
            "eklenen": protect_stats["eklenen"],
            "filtrelenen": protect_stats["filtrelenen"],
            "not": protect_note,
        },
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
    log(f"Yazıldı: {bot_path} ({len(final_entries)} kanal), {cikti_path}, bot-report.json")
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
        f"- İçerik aramasıyla bulunan dosya: "
        f"{report.get('code_search_files', 0)}",
        f"- Toplanan kayıt: {report['total_entries']}",
        f"- Tekrar adres: {report['duplicate_urls']}",
        f"- +18 elenen: {report['adult_dropped']}",
        f"- İçerik filtresi elenen: {report.get('content_dropped', {})}",
        f"- Sınanan: {report['tested']}",
        f"- **Çalışan (tek 'Bot' grubuna giren): {report['working']}**",
        f"- Sıralama: {report.get('siralama_notu', '')}",
        f"- Ücretli (sınanıp geçen, 'Bot' grubunun üstünde): "
        f"{report.get('ucretli_eklenen', 0)} / sınanan "
        f"{report.get('ucretli_sinanan', 0)} — "
        f"{report.get('ucretli_by_country', {})}",
        f"- Ülke dağılımı: {report.get('working_by_country', {})}",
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
