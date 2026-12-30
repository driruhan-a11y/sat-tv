#!/usr/bin/env python3
"""
Haber Botu — Türk haber sitelerini takip eder, tek listede toplar.

GitHub Actions'ta 5 dakikada bir çalışacak şekilde tasarlandı
(kullanıcı kararı, 2026-12-30). Kaynakları gezer; başlık + resim +
link + saat + kategori toplar; aynı haberi (başlık benzerliğiyle)
bir kez alır; her haberin resmi YALNIZ kendi kaydından gelir.

Çıktı: haberler.json (yerel) ve npoint kutusu — POST ile kutuya yazar.
(npoint PUT'u 500 ile reddediyor; yazma yöntemi POST — 2026-12-30'da
yerel koşuda kanıtlandı. İstek tarayıcı User-Agent'ı ile gider;
varsayılan urllib imzası Cloudflare 403/1010 veriyor.)
Kutu adresi kodda YAZMAZ: NPOINT_BIN ortam değişkeninden gelir
(GitHub'da Actions secret olarak saklanır; kullanıcı kararı
2026-12-30). Değişken tam adres ya da yalnız kutu kimliği olabilir.
Adres günlüklere de yazılmaz.

Kural: kaynak adresleri probe.py / probe2.py / probe3.py ile tek tek
GERÇEKTEN denenip çalışanlardan seçildi (2026-12-30). Çalışmayanlar
RAPOR.md'de sebepleriyle yazılı.
"""
import json
import os
import re
import sys
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
TIMEOUT = 20
BESLEME_BASI_EN_FAZLA = 40      # her beslemeden en fazla öğe
CIKTI_EN_FAZLA = 600            # toplam çıktı sınırı
BENZERLIK_ESIGI = 0.55          # başlık Jaccard eşiği (üst = tekrar)

# ---------------------------------------------------------------- kaynaklar
# Her kaynak: ad + beslemeler (adres, varsayılan kategori).
# Kategori, öğenin kendi <category> alanı varsa onunla değişebilir.
KAYNAKLAR = [
    {"ad": "Anadolu Ajansı", "beslemeler": [
        ("https://www.aa.com.tr/tr/rss/default?cat=guncel", "Gündem"),
        ("https://www.aa.com.tr/tr/rss/default?cat=dunya", "Dünya"),
        ("https://www.aa.com.tr/tr/rss/default?cat=ekonomi", "Ekonomi"),
        ("https://www.aa.com.tr/tr/rss/default?cat=bilim-teknoloji",
         "Teknoloji"),
    ]},
    {"ad": "TRT Haber", "beslemeler": [
        ("https://www.trthaber.com/sondakika_articles.rss", "Son Dakika"),
        ("https://www.trthaber.com/dunya_articles.rss", "Dünya"),
        ("https://www.trthaber.com/kultur_sanat_articles.rss", "Magazin"),
    ]},
    {"ad": "NTV", "beslemeler": [
        ("https://www.ntv.com.tr/son-dakika.rss", "Son Dakika"),
        ("https://www.ntv.com.tr/dunya.rss", "Dünya"),
    ]},
    {"ad": "A Spor", "beslemeler": [
        ("https://www.aspor.com.tr/rss/anasayfa.xml", "Spor"),
    ]},
    {"ad": "Habertürk", "beslemeler": [
        ("https://www.haberturk.com/rss", "Gündem"),
        ("https://www.haberturk.com/rss/magazin.xml", "Magazin"),
    ]},
    {"ad": "Hürriyet", "beslemeler": [
        ("https://www.hurriyet.com.tr/rss/anasayfa", "Gündem"),
        ("https://www.hurriyet.com.tr/rss/teknoloji", "Teknoloji"),
        ("https://www.hurriyet.com.tr/rss/magazin", "Magazin"),
    ]},
    {"ad": "Sabah", "beslemeler": [
        ("https://www.sabah.com.tr/rss/anasayfa.xml", "Gündem"),
        ("https://www.sabah.com.tr/rss/magazin.xml", "Magazin"),
    ]},
    {"ad": "Haber Global", "beslemeler": [
        ("https://haberglobal.com/rss/son-dakika", "Son Dakika"),
        ("https://haberglobal.com/rss/magazin", "Magazin"),
    ]},
    {"ad": "Sözcü", "beslemeler": [
        ("https://www.sozcu.com.tr/rss/tum-haberler", "Gündem"),
    ]},
    {"ad": "Milliyet", "beslemeler": [
        ("https://www.milliyet.com.tr/rss/rssNew/gundemRss.xml", "Gündem"),
    ]},
    {"ad": "Cumhuriyet", "beslemeler": [
        ("https://www.cumhuriyet.com.tr/rss", "Gündem"),
    ]},
    {"ad": "Yeni Şafak", "beslemeler": [
        ("https://www.yenisafak.com/rss", "Gündem"),
    ]},
    {"ad": "Posta", "beslemeler": [
        ("https://www.posta.com.tr/rss/anasayfa.xml", "Gündem"),
    ]},
    {"ad": "Takvim", "beslemeler": [
        ("https://www.takvim.com.tr/rss/anasayfa.xml", "Gündem"),
    ]},
    {"ad": "A Haber", "beslemeler": [
        ("https://www.ahaber.com.tr/rss/anasayfa.xml", "Gündem"),
    ]},
    {"ad": "Haberler.com", "beslemeler": [
        ("https://www.haberler.com/son-dakika/rss/", "Son Dakika"),
    ]},
    {"ad": "Mynet Haber", "beslemeler": [
        ("https://www.mynet.com/haber/rss/sondakika", "Son Dakika"),
    ]},
    {"ad": "OdaTV", "beslemeler": [
        ("https://www.odatv.com/rss", "Gündem"),
    ]},
    {"ad": "Karar", "beslemeler": [
        ("https://www.karar.com/rss", "Gündem"),
    ]},
    {"ad": "Türkiye Gazetesi", "beslemeler": [
        ("https://www.turkiyegazetesi.com.tr/rss", "Gündem"),
    ]},
    {"ad": "Bloomberg HT", "beslemeler": [
        ("https://www.bloomberght.com/rss", "Ekonomi"),
    ]},
    {"ad": "Ekonomim", "beslemeler": [
        ("https://www.ekonomim.com/rss", "Ekonomi"),
    ]},
    {"ad": "Dünya Gazetesi", "beslemeler": [
        ("https://www.dunya.com/rss", "Ekonomi"),
    ]},
    {"ad": "Webtekno", "beslemeler": [
        ("https://www.webtekno.com/rss.xml", "Teknoloji"),
    ]},
    {"ad": "BBC Türkçe", "beslemeler": [
        ("https://feeds.bbci.co.uk/turkce/rss.xml", "Dünya"),
    ]},
    {"ad": "DW Türkçe", "beslemeler": [
        ("https://rss.dw.com/rdf/rss-tur-all", "Dünya"),
    ]},
    {"ad": "T24", "beslemeler": [
        ("https://news.google.com/rss/search?q=site:t24.com.tr"
         "&hl=tr&gl=TR&ceid=TR:tr", "Gündem"),
    ]},
    {"ad": "Diken", "beslemeler": [
        ("https://www.diken.com.tr/feed/", "Gündem"),
    ]},
    {"ad": "Tele1", "beslemeler": [
        ("https://www.tele1.com.tr/rss", "Gündem"),
    ]},
    {"ad": "Yeniçağ", "beslemeler": [
        ("https://www.yenicaggazetesi.com/rss", "Gündem"),
    ]},
]

BILINEN_KATEGORILER = {
    "Gündem", "Ekonomi", "Spor", "Teknoloji", "Magazin", "Dünya",
    "Son Dakika", "Yaşam", "Sağlık", "Siyaset", "Eğitim", "Otomobil",
    "Çevre", "Bilim", "Kültür Sanat", "Kültür-Sanat", "Finans",
    "Türkiye", "Yerel",
}

NS = {
    "media": "http://search.yahoo.com/mrss/",
    "atom": "http://www.w3.org/2005/Atom",
    "dc": "http://purl.org/dc/elements/1.1/",
    "content": "http://purl.org/rss/1.0/modules/content/",
}
RDF_ITEM = "{http://purl.org/rss/1.0/}item"
RDF = "{http://purl.org/rss/1.0/}"


def indir(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read(3_000_000)


def tarih_coz(text):
    if not text:
        return None
    text = text.strip()
    try:
        d = parsedate_to_datetime(text)
        if d is not None:
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            d = datetime.strptime(text, fmt)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def ogeleri_bul(root):
    items = root.findall(".//item")
    if items:
        return items, ""
    items = root.findall(".//" + RDF_ITEM)
    if items:
        return items, RDF
    items = root.findall(".//atom:entry", NS)
    if items:
        return items, "atom:"
    return [], ""


def metin(oge, yollar):
    for yol in yollar:
        el = None
        if yol.startswith("rdf:"):
            el = oge.find(RDF + yol[4:])
        elif yol.startswith("atom:"):
            el = oge.find(yol, NS)
        else:
            el = oge.find(yol, NS)
        if el is not None and el.text and el.text.strip():
            return el.text.strip()
    return ""


def resim_bul(oge, aciklama):
    """Resim YALNIZ bu öğenin kendi kaydından alınır (kural 3)."""
    for yol in ("media:content", "media:thumbnail"):
        el = oge.find(yol, NS)
        if el is not None:
            url = el.get("url")
            if url:
                return url.strip()
    enc = oge.find("enclosure")
    if enc is not None:
        url = enc.get("url") or ""
        tip = enc.get("type") or ""
        if url and ("image" in tip or
                    re.search(r"\.(jpe?g|png|webp)($|\?)", url, re.I)):
            return url.strip()
    img = oge.find("image")
    if img is not None and img.text and img.text.strip():
        return img.text.strip()
    if aciklama:
        m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', aciklama)
        if m:
            return m.group(1).strip()
    return ""


def besleme_isle(kaynak_ad, url, varsayilan_kat):
    haberler = []
    try:
        govde = indir(url)
        root = ET.fromstring(govde)
    except Exception as e:
        return haberler, f"{url}: {type(e).__name__} {e}"
    ogeler, _ = ogeleri_bul(root)
    for oge in ogeler[:BESLEME_BASI_EN_FAZLA]:
        baslik = (metin(oge, ["title", "atom:title", "rdf:title"])
                  .replace("\n", " ").strip())
        link = metin(oge, ["link", "rdf:link"])
        if not link:
            el = oge.find("atom:link", NS)
            if el is not None:
                link = el.get("href") or ""
        if not baslik or not link:
            continue
        aciklama = metin(oge, ["description", "atom:summary"])
        tarih = tarih_coz(metin(oge, ["pubDate", "dc:date",
                                      "atom:published", "atom:updated",
                                      "rdf:date"]))
        kategori = metin(oge, ["category"])
        if kategori not in BILINEN_KATEGORILER:
            kategori = varsayilan_kat
        haberler.append({
            "baslik": baslik,
            "link": link.strip(),
            "resim": resim_bul(oge, aciklama),
            "saat": tarih.isoformat() if tarih else "",
            "_tarih": tarih,
            "kaynak": kaynak_ad,
            "kategori": kategori,
        })
    return haberler, None


# ------------------------------------------------------- tekrar eleme
def baslik_anahtar(baslik):
    b = baslik.replace("İ", "i").replace("I", "ı").lower()
    b = re.sub(r"[^\w\s]", " ", b, flags=re.UNICODE)
    return set(w for w in b.split() if len(w) > 2)


def tekrarlari_ele(haberler):
    """Aynı link + başlık benzerliği (Jaccard) ile güçlü eleme.
    En yeni kayıt korunur (liste önceden tarihe göre sıralı gelir)."""
    tutulan = []
    gorulen_link = set()
    token_index = {}  # kelime -> tutulan kayıt indeksleri
    elenen = 0
    for h in haberler:
        if h["link"] in gorulen_link:
            elenen += 1
            continue
        tokens = baslik_anahtar(h["baslik"])
        adaylar = set()
        for t in tokens:
            adaylar.update(token_index.get(t, ()))
        tekrar = False
        for i in adaylar:
            diger = tutulan[i]["_tokens"]
            if not tokens or not diger:
                continue
            ortak = len(tokens & diger)
            birlesim = len(tokens | diger)
            if birlesim and ortak / birlesim >= BENZERLIK_ESIGI:
                tekrar = True
                break
        if tekrar:
            elenen += 1
            continue
        h["_tokens"] = tokens
        idx = len(tutulan)
        tutulan.append(h)
        gorulen_link.add(h["link"])
        for t in tokens:
            token_index.setdefault(t, []).append(idx)
    return tutulan, elenen


def main():
    tum = []
    hatalar = []
    kaynak_sayim = {}
    isler = [(k["ad"], url, kat) for k in KAYNAKLAR
             for (url, kat) in k["beslemeler"]]
    with ThreadPoolExecutor(max_workers=10) as ex:
        for haberler, hata in ex.map(
                lambda x: besleme_isle(*x), isler):
            if hata:
                hatalar.append(hata)
            for h in haberler:
                tum.append(h)
                kaynak_sayim[h["kaynak"]] = \
                    kaynak_sayim.get(h["kaynak"], 0) + 1
    cekilen = len(tum)
    # tarihsizler en sona; sıralama: en yeni -> en eski
    tum.sort(key=lambda h: h["_tarih"] or datetime.min.replace(
        tzinfo=timezone.utc), reverse=True)
    tutulan, elenen = tekrarlari_ele(tum)
    tutulan = tutulan[:CIKTI_EN_FAZLA]
    for h in tutulan:
        h.pop("_tarih", None)
        h.pop("_tokens", None)
    cikti = {
        "guncelleme": datetime.now(timezone.utc).isoformat(),
        "kaynak_sayisi": len(KAYNAKLAR),
        "haber_sayisi": len(tutulan),
        "haberler": tutulan,
    }
    with open("haberler.json", "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False)
    print(f"Çekilen: {cekilen} | Tekrar elenen: {elenen} | "
          f"Kalan: {len(tutulan)} | Kaynak: {len(KAYNAKLAR)}")
    for ad, n in sorted(kaynak_sayim.items(), key=lambda x: -x[1]):
        print(f"  {ad}: {n}")
    if hatalar:
        print("Hatalar:")
        for e in hatalar:
            print("  " + e[:160])
    kutu = os.environ.get("NPOINT_BIN", "").strip()
    if not kutu:
        print("HATA: NPOINT_BIN tanımlı değil; kutuya yazılmadı.")
        return 1
    if kutu:
        if not kutu.startswith("http"):
            kutu = f"https://api.npoint.io/{kutu}"
        req = urllib.request.Request(
            kutu,
            data=json.dumps(cikti, ensure_ascii=False).encode(),
            headers={"Content-Type": "application/json",
                     "User-Agent": UA},
            method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                print(f"Kutuya yazıldı (HTTP {r.status})")
        except Exception as e:
            print(f"Kutuya yazılamadı: {e}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
