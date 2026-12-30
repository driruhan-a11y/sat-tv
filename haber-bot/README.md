# Haber Botu

Türk haber sitelerini takip eden, haberleri tek listede toplayıp bir
kutuya yazan bot. Haber uygulaması haberleri bu kutudan okur.

## Ne yapar

- 30 haber kaynağının RSS beslemelerini gezer (kaynaklar `bot.py`
  içinde; deneme kayıtları `kaynaklar.json` dosyasında).
- Her haberden başlık, resim, link, saat ve kategori toplar.
- Aynı haberi bir kez alır: aynı link ve başlık benzerliğiyle
  (Türkçe küçük harf düzeltmesi + kelime kümesi benzerliği) tekrarları
  eler; en yeni kayıt kalır.
- Her haberin resmi yalnız o haberin kendi kaydından gelir.
- Sonuç en yeniden eskiye sıralanır, en fazla 600 haber tutulur.

## Çalışma düzeni

- GitHub Actions ile **5 dakikada bir** kendi kendine çalışır
  (`.github/workflows/haber-bot.yml`).
- Topladığı haberleri npoint kutusuna POST ile yazar; kutu adresi
  kodda yazmaz, GitHub Actions secret'ı (NPOINT_BIN) ile verilir.
- Başka çıktı üretmez, depoya commit atmaz.
- Yalnız Python standart kütüphanesini kullanır; kurulacak bağımlılık
  yoktur.

## Elle çalıştırma

- GitHub'da: Actions sekmesi → "Haber Botu" → "Run workflow"
  (workflow_dispatch).
- Yerelde: `python bot.py` — ayrıca `haberler.json` dosyası da üretir.
- Kutu adresini değiştirmek için `NPOINT_BIN` ortam değişkeni verilir
  (tam adres ya da yalnız kutu kimliği); verilmezse yukarıdaki
  varsayılan kutu kullanılır.
