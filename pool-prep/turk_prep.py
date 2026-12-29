#!/usr/bin/env python3
"""
SAT TV "GitHub tek motor" hazırlığı — yalnız kullanıcının KENDİ listesi (Turk).

Havuz > GitHub modu için özel, sık yenilenen hazır paket üretir:
  <out>/epg.json.gz : {kanal_kimliği: [[başlangıç, bitiş, başlık], ...]}
                      (epoch sn, UTC; prep.py ile aynı pencere: -1 gün / +7 gün)
  <out>/logos.zip   : logolar, dosya adı = sha1(adres)[:16] + uzantı
                      + varsayilan.png (betiğin yanındaki SAT TV simgesi;
                      logos eşlemesinde "sattv-varsayilan" anahtarıyla)
  <out>/index.json  : liste bilgisi + adres->dosya eşlemesi ("logos")

prep.py'nin ayrıştırma/indirme yardımcılarını aynen kullanır; prep.py'nin
genel (3 saatlik, bütün listeler) düzenine DOKUNMAZ. Bu betik yalnız
"Turk" girdisini işler ve çıktıyı ayrı klasöre (pool/github/) yazar.

Belirlenimlilik: gzip başlığı mtime=0, zip kayıtları sabit tarih
(1980-01-01) — içerik aynıysa baytlar da aynı; iş akışı boş commit atmaz.

Güvenlik: Turk girdisi bulunamazsa, M3U inmezse ya da hem EPG hem logo
boş çıkarsa çıkış kodu 1 — eski iyi paketin üstüne boş paket yazılmaz.

Yalnız Python 3 standart kitaplığı (prep.py ile aynı).
"""

import argparse
import gzip
import io
import json
import os
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prep  # noqa: E402  (parse_m3u, process_epg, fetch_logo, http_get, ...)

LIST_NAME = "Turk"
FIXED_ZIP_DT = (1980, 1, 1, 0, 0, 0)

# Varsayilan simge (kullanici onayi, 2026-12-30): logosu olmayan
# kanallar GitHub modunda SAT TV simgesini gosterir. Simge dosyasi
# bu betigin yaninda durur (varsayilan.png; kucuk, tam saydam
# zeminli, mat + yari saydam logo). logos eslemesine ozel anahtarla
# girer; uygulama (3.172+) bu anahtari tanir ve logos2/
# sha1(anahtar) dosyasini logosuz kanallarda gosterir.
DEFAULT_LOGO_KEY = "sattv-varsayilan"
DEFAULT_LOGO_FILE = "varsayilan.png"


def log(msg):
    print(msg, flush=True)


def gzip_deterministic(payload: bytes) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf,
                       compresslevel=9, mtime=0) as fh:
        fh.write(payload)
    return buf.getvalue()


def main(argv=None):
    ap = argparse.ArgumentParser(description="SAT TV GitHub tek motor (Turk) hazırlığı")
    ap.add_argument("--pool-url", default=prep.POOL_URL)
    ap.add_argument("--out", required=True, help="çıktı klasörü (örn. pool/github)")
    ap.add_argument("--no-logos", action="store_true")
    args = ap.parse_args(argv)

    log(f"Havuz çekiliyor: {args.pool_url}")
    pool = json.loads(prep.http_get(args.pool_url, timeout=60).decode("utf-8"))
    lists = pool.get("lists", [])
    item = None
    for e in lists:
        if (e.get("name") or "").strip() == LIST_NAME:
            item = e
            break
    if item is None:
        log(f"HATA: havuzda '{LIST_NAME}' listesi yok; paket güncellenmedi.")
        return 1
    url = item.get("url", "")
    if not url:
        log("HATA: Turk girdisinin adresi boş; paket güncellenmedi.")
        return 1

    stat = {"name": LIST_NAME, "slug": "github", "url": url, "channels": 0,
            "epg_urls": [], "epg_matched_channels": 0,
            "epg_channels_with_programmes": 0, "programmes": 0,
            "logos": 0, "error": None}

    try:
        log(f"[{LIST_NAME}] M3U indiriliyor...")
        raw = prep.http_get(url, timeout=180)
        text = raw.decode("utf-8", errors="replace")
    except Exception as exc:
        log(f"HATA: M3U indirilemedi: {exc}")
        return 1

    epg_urls, channels = prep.parse_m3u(text)
    stat["channels"] = len(channels)
    stat["epg_urls"] = epg_urls
    logo_urls = {c["logo"] for c in channels if c["logo"]}
    stat["logos"] = len(logo_urls)
    wanted = {c["key"] for c in channels if c["key"]}

    merged = {}
    resolved_keys = set()
    with tempfile.TemporaryDirectory() as tmpdir:
        for epg_url in epg_urls:
            try:
                log(f"[{LIST_NAME}] EPG işleniyor: {epg_url}")
                part, resolve, _ = prep.process_epg(epg_url, wanted, tmpdir)
                resolved_keys |= set(resolve.keys())
                for k, entries in part.items():
                    merged.setdefault(k, []).extend(entries)
            except Exception as exc:  # tek kaynak bozuksa ötekilerle devam
                log(f"[{LIST_NAME}] EPG hatası ({epg_url}): {exc}")
    for k in merged:
        merged[k].sort(key=lambda e: e[0])
    stat["epg_matched_channels"] = len(resolved_keys)
    stat["epg_channels_with_programmes"] = len(merged)
    stat["programmes"] = sum(len(v) for v in merged.values())
    log(f"[{LIST_NAME}] kanal={stat['channels']} eslesen={stat['epg_matched_channels']} "
        f"program={stat['programmes']} logo={stat['logos']}")

    # ---- Logolar
    results = {}
    logo_failed = 0
    if not args.no_logos and logo_urls:
        log(f"{len(logo_urls)} benzersiz logo indiriliyor...")
        with ThreadPoolExecutor(max_workers=prep.LOGO_WORKERS) as ex:
            futs = {ex.submit(prep.fetch_logo, u): u for u in logo_urls}
            for fut in as_completed(futs):
                res = fut.result()
                if res is None:
                    logo_failed += 1
                else:
                    results[futs[fut]] = res
    logo_map = {u: fname for u, (fname, _d) in results.items()}

    # ---- Varsayilan simge (dosya betigin yaninda; yoksa paketsiz de
    # calisir - uygulama eski bos davranisa doner, kirilma olmaz)
    default_logo_bytes = None
    if not args.no_logos:
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 DEFAULT_LOGO_FILE)
        try:
            with open(icon_path, "rb") as fh:
                default_logo_bytes = fh.read()
            if default_logo_bytes:
                logo_map[DEFAULT_LOGO_KEY] = DEFAULT_LOGO_FILE
                log(f"Varsayilan simge eklendi: {DEFAULT_LOGO_FILE} "
                    f"({len(default_logo_bytes)} bayt, anahtar={DEFAULT_LOGO_KEY})")
            else:
                default_logo_bytes = None
                log("UYARI: varsayilan simge dosyasi bos; eklenmedi.")
        except OSError as exc:
            log(f"UYARI: varsayilan simge okunamadi ({exc}); eklenmedi.")

    if not merged and not logo_map:
        log("HATA: EPG de logo da boş; eski paket korunuyor, yazılmadı.")
        return 1

    os.makedirs(args.out, exist_ok=True)

    # ---- epg.json.gz (belirlenimli)
    payload = json.dumps(merged, ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    epg_bytes = gzip_deterministic(payload)
    with open(os.path.join(args.out, "epg.json.gz"), "wb") as fh:
        fh.write(epg_bytes)
    log(f"epg.json.gz: {len(epg_bytes)} bayt, {len(merged)} kanal")

    # ---- logos.zip (belirlenimli: sabit tarih, ada göre sıralı)
    zip_path = os.path.join(args.out, "logos.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as zf:
        written = set()
        for u in sorted(results, key=lambda u: results[u][0]):
            fname, data = results[u]
            if fname in written:
                continue
            zi = zipfile.ZipInfo(fname, date_time=FIXED_ZIP_DT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, data)
            written.add(fname)
        if default_logo_bytes and DEFAULT_LOGO_FILE not in written:
            zi = zipfile.ZipInfo(DEFAULT_LOGO_FILE, date_time=FIXED_ZIP_DT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, default_logo_bytes)
            written.add(DEFAULT_LOGO_FILE)
    logos_size = os.path.getsize(zip_path)
    log(f"logos.zip: {logos_size} bayt, {len(logo_map)} logo, {logo_failed} başarısız")

    # ---- index.json (prep.py semasi; generated_at YOK - bos commit olmasin)
    stat["files"] = {"epg": "epg.json.gz", "epg_bytes": len(epg_bytes),
                     "logos": "logos.zip", "logos_bytes": logos_size}
    index = {
        "engine": "github-tek-motor",
        "list": LIST_NAME,
        "window": {"past_days": prep.PAST_DAYS, "future_days": prep.FUTURE_DAYS},
        "lists": [stat],
        "totals": {"channels": stat["channels"],
                   "programmes": stat["programmes"],
                   "epg_channels": len(merged),
                   "logos_unique": len(logo_urls),
                   "logos_downloaded": len(logo_map),
                   "logos_failed": logo_failed},
        "files": {"epg.json.gz": len(epg_bytes), "logos.zip": logos_size},
        "logos": logo_map,
    }
    with open(os.path.join(args.out, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, indent=1)
    log("index.json yazıldı. Bitti.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
