#!/usr/bin/env python3
"""
SAT TV "Havuz" hazırlama betiği.

Havuzdaki (npoint) M3U listelerini indirir, her liste için:
  - kanalları çıkarır (tvg-id, ad, logo, grup),
  - başlıktaki EPG adresini (url-tvg / x-tvg-url) bulur,
  - XMLTV'yi akış hâlinde ayrıştırır; yalnız listedeki kanalları ve
    geçmiş 1 gün / gelecek 7 gün penceresindeki programları tutar,
  - benzersiz logoları indirip bir zip'e koyar.

Çıktılar (--out klasörüne):
  epg.json.gz  : {kanal_kimliği: [[başlangıç, bitiş, başlık], ...]} (epoch sn, UTC)
  logos.zip    : logolar, dosya adı = sha1(adres)[:16] + uzantı
  index.json   : üretim zamanı, liste başına sayılar, adres->dosya eşlemesi
  <liste-kısa-adı>/epg.json.gz + logos.zip : aynı içerik, liste başına parçalı
    (uygulama liste liste çekebilsin diye; parça adresleri index.json'da)
  turk/list.m3u : yalnız "Turk" listesinin M3U içeriğinin olduğu gibi kopyası
    (deneme amaçlı; öteki listeler kopyalanmaz, index'te files.list ile verilir)

Yalnız Python 3 standart kitaplığı kullanılır.
"""

import argparse
import gzip
import hashlib
import json
import lzma
import os
import re
import shutil
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import xml.etree.ElementTree as ET

POOL_URL = "https://api.npoint.io/48ef04db34172413319c"
UA = "Wget/1.21"

PAST_DAYS = 1
FUTURE_DAYS = 7

LOGO_TIMEOUT = 10          # saniye
LOGO_MAX_BYTES = 2_000_000  # ~2 MB üstü logo atlanır
LOGO_WORKERS = 16

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
EPG_ATTR_RE = re.compile(r'(?:url-tvg|x-tvg-url)="([^"]*)"')


def log(msg):
    print(msg, flush=True)


def http_get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def http_download(url, path, timeout=300):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(path, "wb") as fh:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            fh.write(chunk)
    return path


# ---------------------------------------------------------------- M3U ayrıştırma

_FOLD = str.maketrans({"ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o",
                       "ç": "c", "İ": "i", "I": "i"})


def normalize_name(name):
    """EPG ad eşleşmesi için kaba normalizasyon."""
    if not name:
        return ""
    s = name.translate(_FOLD)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower()
    s = re.sub(r"\b(hd|fhd|uhd|4k|sd|tv)\b", "", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return s


def slugify(name):
    """Liste adı -> klasör kısa adı (örn. 'Turk', 'Rakuten', 'Kurd')."""
    s = (name or "liste").translate(_FOLD)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s or "liste"


def _name_after_attrs(line):
    """#EXTINF satırında tırnak dışındaki son virgülden sonrası = görünen ad."""
    in_q = False
    last = -1
    for i, ch in enumerate(line):
        if ch == '"':
            in_q = not in_q
        elif ch == "," and not in_q:
            last = i
    return line[last + 1:].strip() if last >= 0 else ""


def parse_m3u(text):
    """(epg_urls, channels) döndürür. channels: dict listesi."""
    epg_urls = []
    channels = []
    lines = text.splitlines()
    for raw in lines:
        line = raw.strip()
        if line.startswith("#EXTM3U"):
            m = EPG_ATTR_RE.search(line)
            if m:
                for u in m.group(1).split(","):
                    u = u.strip()
                    if u:
                        epg_urls.append(u)
            break
    for raw in lines:
        line = raw.strip()
        if not line.startswith("#EXTINF"):
            continue
        attrs = dict(ATTR_RE.findall(line))
        name = _name_after_attrs(line) or attrs.get("tvg-name", "")
        tvg_id = (attrs.get("tvg-id") or "").strip()
        channels.append({
            "tvg_id": tvg_id,
            "name": name,
            "logo": (attrs.get("tvg-logo") or "").strip(),
            "group": (attrs.get("group-title") or "").strip(),
            "key": tvg_id if tvg_id else normalize_name(name),
        })
    return epg_urls, channels


# ---------------------------------------------------------------- XMLTV ayrıştırma

def parse_xmltv_time(value):
    """'20261227080000 +0300' -> epoch (saniye)."""
    if not value:
        return None
    parts = value.strip().split()
    try:
        dt = datetime.strptime(parts[0], "%Y%m%d%H%M%S")
    except ValueError:
        try:
            dt = datetime.strptime(parts[0], "%Y%m%d%H%M")
        except ValueError:
            return None
    if len(parts) > 1:
        tz = parts[1]
        try:
            sign = 1 if tz[0] == "+" else -1
            off = timedelta(hours=int(tz[1:3]), minutes=int(tz[3:5]))
            dt = dt.replace(tzinfo=timezone(sign * off))
        except Exception:
            dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def _decompress_to_temp(src_path):
    """gzip/xz/zip/plain XMLTV'yi düz bir geçici dosyaya açar, yolunu döndürür."""
    with open(src_path, "rb") as fh:
        magic = fh.read(6)
    tmp = tempfile.NamedTemporaryFile(suffix=".xml", delete=False)
    out_path = tmp.name
    tmp.close()
    if magic[:2] == b"\x1f\x8b":
        opener = gzip.open(src_path, "rb")
    elif magic[:6] == b"\xfd7zXZ\x00":
        opener = lzma.open(src_path, "rb")
    elif magic[:2] == b"PK":
        zf = zipfile.ZipFile(src_path)
        names = [n for n in zf.namelist() if n.lower().endswith((".xml", ".xmltv"))]
        if not names:
            raise ValueError("zip içinde XML bulunamadı")
        with zf.open(names[0]) as inp, open(out_path, "wb") as out:
            while True:
                chunk = inp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
        return out_path
    else:
        return src_path
    with opener as inp, open(out_path, "wb") as out:
        while True:
            chunk = inp.read(1 << 16)
            if not chunk:
                break
            out.write(chunk)
    return out_path


def process_epg(epg_url, wanted_keys, tmpdir):
    """
    Tek EPG kaynağını işler.
    wanted_keys: {normalize edilmiş aranan kimlikler} — kanal anahtarları kümesi
      (tvg-id'ler ve normalize adlar birlikte).
    Dönüş: ({çıktı_anahtarı: [[start, stop, title], ...]},
            {çıktı_anahtarı: çözülen_epg_id}, hata|None)
    """
    raw = os.path.join(tmpdir, hashlib.sha1(epg_url.encode()).hexdigest() + ".bin")
    http_download(epg_url, raw, timeout=600)
    xml_path = _decompress_to_temp(raw)

    now = datetime.now(timezone.utc)
    win_start = int((now - timedelta(days=PAST_DAYS)).timestamp())
    win_end = int((now + timedelta(days=FUTURE_DAYS)).timestamp())

    # 1. geçiş: EPG kanalları (id -> normalize adlar)
    epg_channels = {}   # gerçek id -> set(normalize ad)
    for _event, elem in ET.iterparse(xml_path, events=("end",)):
        if elem.tag == "channel":
            cid = elem.get("id") or ""
            names = set()
            for dn in elem.findall("display-name"):
                if dn.text:
                    names.add(normalize_name(dn.text))
            if cid:
                epg_channels[cid] = names
            elem.clear()

    # Çözümleme: aranan anahtar -> EPG kanal id
    id_by_lower = {}
    id_by_normname = {}
    for cid, names in epg_channels.items():
        id_by_lower.setdefault(cid.lower(), cid)
        for n in names:
            if n:
                id_by_normname.setdefault(n, cid)
    resolve = {}  # çıktı anahtarı -> epg id
    for key in wanted_keys:
        if not key:
            continue
        cid = id_by_lower.get(key.lower())
        if cid is None and "@" in key:  # 'Kanal.tr@SD' gibi besleme eklerini at
            cid = id_by_lower.get(key.split("@")[0].lower())
        if cid is None:
            cid = id_by_normname.get(normalize_name(key))
        if cid is not None:
            resolve[key] = cid
    wanted_epg_ids = {}
    for key, cid in resolve.items():
        wanted_epg_ids.setdefault(cid, []).append(key)

    # 2. geçiş: programlar
    result = {}
    for _event, elem in ET.iterparse(xml_path, events=("end",)):
        if elem.tag != "programme":
            continue
        cid = elem.get("channel") or ""
        keys = wanted_epg_ids.get(cid)
        if keys:
            start = parse_xmltv_time(elem.get("start"))
            stop = parse_xmltv_time(elem.get("stop"))
            if start is not None:
                if stop is None:
                    stop = start
                if stop > win_start and start < win_end:
                    title_el = elem.find("title")
                    title = (title_el.text or "").strip() if title_el is not None else ""
                    entry = [start, stop, title]
                    for key in keys:
                        result.setdefault(key, []).append(entry)
        elem.clear()

    for entries in result.values():
        entries.sort(key=lambda e: e[0])
    return result, resolve, None


# ---------------------------------------------------------------- Logo indirme

def _image_ext(data, content_type):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    head = data[:512].lstrip()
    if head.startswith(b"<svg") or head.startswith(b"<?xml"):
        return ".svg"
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        return {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
                "image/webp": ".webp", "image/svg+xml": ".svg",
                "image/x-icon": ".ico", "image/vnd.microsoft.icon": ".ico"}.get(ct)
    return None


def fetch_logo(url):
    """(dosya_adı, veri) ya da None döndürür."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=LOGO_TIMEOUT) as resp:
            data = resp.read(LOGO_MAX_BYTES + 1)
            ctype = resp.headers.get("Content-Type")
        if not data or len(data) > LOGO_MAX_BYTES:
            return None
        ext = _image_ext(data, ctype)
        if ext is None:
            return None
        fname = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + ext
        return fname, data
    except Exception:
        return None


# ---------------------------------------------------------------- Ana akış

def main(argv=None):
    ap = argparse.ArgumentParser(description="SAT TV havuz EPG/logo hazırlama")
    ap.add_argument("--pool-url", default=POOL_URL)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    ap.add_argument("--no-logos", action="store_true", help="logo indirmeyi atla")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    log(f"Havuz çekiliyor: {args.pool_url}")
    pool = json.loads(http_get(args.pool_url, timeout=60).decode("utf-8"))
    lists = pool.get("lists", [])
    log(f"{len(lists)} liste bulundu.")

    epg_all = {}
    logo_urls = set()
    list_stats = []
    per_list = []
    used_slugs = set()

    with tempfile.TemporaryDirectory() as tmpdir:
        for item in lists:
            name = item.get("name", "?")
            url = item.get("url", "")
            base_slug = slugify(name)
            slug = base_slug
            n = 2
            while slug in used_slugs:
                slug = f"{base_slug}-{n}"
                n += 1
            used_slugs.add(slug)
            entry = {"slug": slug, "epg": {}, "logo_urls": set(),
                     "epg_bytes": 0, "logos_bytes": 0,
                     "list_bytes": 0, "m3u_raw": None}
            per_list.append(entry)
            stat = {"name": name, "slug": slug, "url": url, "channels": 0, "epg_urls": [],
                    "epg_matched_channels": 0, "epg_channels_with_programmes": 0,
                    "programmes": 0, "logos": 0, "error": None}
            try:
                log(f"[{name}] M3U indiriliyor...")
                raw = http_get(url, timeout=180)
                text = raw.decode("utf-8", errors="replace")
                if name.strip() == "Turk":
                    # Yalnız Turk listesi: M3U olduğu gibi kopyalanacak.
                    entry["m3u_raw"] = raw
                epg_urls, channels = parse_m3u(text)
                stat["channels"] = len(channels)
                stat["epg_urls"] = epg_urls
                list_logos = {c["logo"] for c in channels if c["logo"]}
                stat["logos"] = len(list_logos)
                logo_urls |= list_logos
                entry["logo_urls"] = list_logos

                wanted = {c["key"] for c in channels if c["key"]}
                merged = {}
                resolved_keys = set()
                for epg_url in epg_urls:
                    try:
                        log(f"[{name}] EPG işleniyor: {epg_url}")
                        part, resolve, _ = process_epg(epg_url, wanted, tmpdir)
                        resolved_keys |= set(resolve.keys())
                        for k, entries in part.items():
                            merged.setdefault(k, []).extend(entries)
                    except Exception as exc:  # tek kaynak bozuksa listeyi düşürme
                        log(f"[{name}] EPG hatası ({epg_url}): {exc}")
                for k in merged:
                    merged[k].sort(key=lambda e: e[0])
                    epg_all.setdefault(k, []).extend(merged[k])
                entry["epg"] = merged
                stat["epg_matched_channels"] = len(resolved_keys)
                stat["epg_channels_with_programmes"] = len(merged)
                stat["programmes"] = sum(len(v) for v in merged.values())
                log(f"[{name}] kanal={stat['channels']} eslesen={stat['epg_matched_channels']} "
                    f"program={stat['programmes']} logo={stat['logos']}")
            except Exception as exc:
                stat["error"] = str(exc)
                log(f"[{name}] HATA: {exc}")
            list_stats.append(stat)

    for entries in epg_all.values():
        entries.sort(key=lambda e: e[0])

    # ---- EPG çıktısı
    epg_path = os.path.join(args.out, "epg.json.gz")
    payload = json.dumps(epg_all, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(epg_path, "wb", compresslevel=9) as fh:
        fh.write(payload)
    epg_size = os.path.getsize(epg_path)
    log(f"epg.json.gz: {epg_size} bayt, {len(epg_all)} kanal, "
        f"{sum(len(v) for v in epg_all.values())} program")

    # ---- Liste başına EPG + bayat klasör temizliği
    current_slugs = {e["slug"] for e in per_list}
    for d in os.listdir(args.out):
        full = os.path.join(args.out, d)
        if (os.path.isdir(full) and d not in current_slugs and
                (os.path.exists(os.path.join(full, "epg.json.gz")) or
                 os.path.exists(os.path.join(full, "logos.zip")))):
            shutil.rmtree(full)
            log(f"Bayat liste klasörü silindi: {d}")
    for entry in per_list:
        d = os.path.join(args.out, entry["slug"])
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "epg.json.gz")
        data = json.dumps(entry["epg"], ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")
        with gzip.open(p, "wb", compresslevel=9) as fh:
            fh.write(data)
        entry["epg_bytes"] = os.path.getsize(p)
        log(f"{entry['slug']}/epg.json.gz: {entry['epg_bytes']} bayt, "
            f"{len(entry['epg'])} kanal")
        if entry["m3u_raw"] is not None:
            lp = os.path.join(d, "list.m3u")
            with open(lp, "wb") as fh:
                fh.write(entry["m3u_raw"])
            entry["list_bytes"] = os.path.getsize(lp)
            log(f"{entry['slug']}/list.m3u: {entry['list_bytes']} bayt")

    # ---- Logo paketi (toplu + liste başına)
    logo_map = {}
    logo_failed = 0
    zip_path = os.path.join(args.out, "logos.zip")
    results = {}
    if not args.no_logos and logo_urls:
        log(f"{len(logo_urls)} benzersiz logo indiriliyor...")
        with ThreadPoolExecutor(max_workers=LOGO_WORKERS) as pool:
            futs = {pool.submit(fetch_logo, u): u for u in logo_urls}
            for fut in as_completed(futs):
                u = futs[fut]
                res = fut.result()
                if res is None:
                    logo_failed += 1
                else:
                    results[u] = res
    for u, (fname, _data) in results.items():
        logo_map[u] = fname
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        written = set()
        for u, (fname, data) in results.items():
            if fname not in written:
                zf.writestr(fname, data)
                written.add(fname)
    log(f"logos.zip: {os.path.getsize(zip_path)} bayt, {len(logo_map)} logo, "
        f"{logo_failed} başarısız")
    for entry in per_list:
        zp = os.path.join(args.out, entry["slug"], "logos.zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            written = set()
            for u in entry["logo_urls"]:
                res = results.get(u)
                if res is not None and res[0] not in written:
                    zf.writestr(res[0], res[1])
                    written.add(res[0])
        entry["logos_bytes"] = os.path.getsize(zp)
        log(f"{entry['slug']}/logos.zip: {entry['logos_bytes']} bayt, "
            f"{len(written)} logo")

    for stat, entry in zip(list_stats, per_list):
        stat["files"] = {
            "epg": f"{entry['slug']}/epg.json.gz",
            "epg_bytes": entry["epg_bytes"],
            "logos": f"{entry['slug']}/logos.zip",
            "logos_bytes": entry["logos_bytes"],
        }
        if entry["list_bytes"]:
            stat["files"]["list"] = f"{entry['slug']}/list.m3u"
            stat["files"]["list_bytes"] = entry["list_bytes"]

    index = {
        "generated_at": generated_at,
        "window": {"past_days": PAST_DAYS, "future_days": FUTURE_DAYS},
        "lists": list_stats,
        "totals": {
            "channels": sum(s["channels"] for s in list_stats),
            "programmes": sum(len(v) for v in epg_all.values()),
            "epg_channels": len(epg_all),
            "logos_unique": len(logo_urls),
            "logos_downloaded": len(logo_map),
            "logos_failed": logo_failed,
        },
        "files": {
            "epg.json.gz": epg_size,
            "logos.zip": os.path.getsize(zip_path),
        },
        "logos": logo_map,
    }
    with open(os.path.join(args.out, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    # Havuz defterinin GitHub kopyası: uygulama havuz listesini buradan okur
    # (kutu = npoint girdilerinin aynası; yazma hâlâ kutuya, hazırlık buraya işler).
    pool_reg = {"lists": [{"name": e.get("name", ""), "url": e.get("url", "")} for e in lists]}
    with open(os.path.join(args.out, "pool.json"), "w", encoding="utf-8") as fh:
        json.dump(pool_reg, fh, ensure_ascii=False, indent=1)
    log("index.json + pool.json yazıldı. Bitti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
