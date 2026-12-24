# Takım 25 · Buffer Overflow V2

**18 Aralık 2026** · Ürün ve kanıtlar `86c0705` (59 test, iki tarayıcı, 32 görüntü; temiz kopyada üretildi) · Ad **Buffer Overflow** · 120 konuluk geniş demo birleştirildi.

## Başlatma ve prova

ZIP’i açıp klasörde `python3 genis_demo.py` (120 konu, 127 yanıt, 80 kabul edilmiş çözüm) ya da `python3 main.py` (deneylerin ölçüldüğü 24 konu) komutunu çalıştır. [Yerel forumu aç](http://127.0.0.1:8000/). Python 3.10 ve FTS5 trigram desteği bulunan SQLite ile yeni dosyaya kurgusal sorular yüklenir. Anahtar zorunlu değildir. Yerel demo hesapları `defne` ve `muhittin`, parola `Forum25!demo`. Ayrı tarayıcı profilleri kullan.

1. Tek kutuda **veritabanı kilitlenmesi** yaz. 7 numaralı sorunun hazır çözümünü, tartışma haritasını ve çözüm yolunu göster. Soru formunda aynı metinle **Bu sorunumu çözdü** seçimini dene.
2. Defne ile ayrı bir soru aç, kategori ve iki etiket ekle. Muhittin ile oy ver, yön değiştir ve yanıtla. Defne ile canlı uyarıyı aç, alt yanıt yaz ve çözümü seç.
3. İnternetsiz provada Defne ile **Sen aptalsın** örneğine itiraz et. Muhittin ile **Masa** üzerinden kaldır, sonra Defne’nin bildirimini kontrol et. Laboratuvarda **veritabanı kilitlenmesi** ve **kelime başlangıcı** sorgularını karşılaştır.
4. Anahtar tanımlı bilgisayarda yerel filtreyi göstermek için `GEMINI_API_KEY='' python3 main.py` ile başlat. Uygulama çevrimdışıyken laboratuvarın anlam sütunu boş kalır. Ölçülen dört yöntemi anahtarsız tekrarlamak için `python3 checks/experiment.py` çalıştır.

## Dosyalar

[Kurulum](README.md) · [Proje turu](PROJE_TURU.md) · [V2 sözleşmesi](PLAN_V2.md). Final belgeleri ayrı tutulur.

## Doğrulama kaydı

`git archive` ile boş dizine çıkarılan uygulamada kayıtlı oturum, gerçek veritabanı veya anahtar yoktu. [Ortam ve sürüm](evidence/v2/version.txt) Python 3.10.12, SQLite 3.37.2 ve Chrome 147. Günlükler aşağıdaki bağlantılardadır. Testlerdeki gerçek istekleri, benzetimleri ve canlı moderasyon örneklerini ayrı değerlendirdik.

| Beklenti | Gözlenen sonuç | Kanıt |
|---|---|---|
| Kategori, çoklu etiket ve konu açma | 24 konu iki sayfada açıldı. Yeni soru, yanıt ve çözüm dört görünümde tamamlandı. | [Tarayıcı](evidence/v2/browser.log), [dört görünüm](evidence/v2/capture.log) |
| Etiket, kategori, sorgu ve açık durum | Düzenlenen soru yeni etiketi ve kategorisiyle bulundu, eski etiketle çıkmadı. Açık listede çözüm işareti yoktu. | [Sunucu testleri](test_server.py), [59 test](evidence/v2/unit.log) |
| FTS5 ve tutarlılık | `robo` hedef 5’i, `mutex` yalnız 2’yi getirdi. Yalnız yanıttaki terim bulunmadı. Bağ taşıma, etiket değişimi, silme ve hata sonrası iki indeks denetlendi. | [SQL](evidence/v2/sql.log), [son kontroller](checks/test_final.py) |
| Yorum ve beğeni | Aynı beğeniyi iki kez göndermek tek satır bıraktı. Üst yanıt silindiğinde alt yanıt kaldı. | [Birim ve HTTP](evidence/v2/unit.log), [Chrome](evidence/v2/browser.log) |
| Türkçe yerel filtre | Teknik eleştiri yayımlandı, kişisel hakaret engellendi ve itiraz açıldı. | [Tarayıcı](evidence/v2/browser.log) |
| Tek oy | +1, +1, −1 ve 0 adımlarında beklenen iki sayaç doğrulandı. Kendi sorusuna oy vermek 403 döndü. | [Üyelik testi](test_server.py), [günlük](evidence/v2/unit.log) |
| Yanıt ağacı | Başka konunun ebeveyni reddedildi. Derinlik 50 görüntülendi ve 51’e yanıt eklendi. Konu başına sınır 200 satır. | [SQL](evidence/v2/sql.log), [tarayıcı](evidence/v2/browser.log) |
| Sıralama | Eşit beğenide büyük kimlik iki denemede de önce geldi. Arama ilgililikle, akış son hareketle açıldı. | [Son sınamalar](checks/test_final.py), [test çıktısı](evidence/v2/unit.log) |
| Model ve yedek | Benzetilen 429, zaman aşımı, bozuk yanıt ve anahtarsızlıkta yerel yöntem çalıştı ve neden kodu kaydedildi. Canlı sonuçlar aşağıda. | [Testler](evidence/v2/unit.log), [canlı örnekler](evidence/v2/moderation.json) |
| Benzer sorular | Kilitlenme sorgusunda 7 ilk sıradaydı. “hava durumu” sonuç vermedi. | [Akış](evidence/v2/browser.log), [öneri](evidence/v2/screens/desktop-light-suggest.png) |
| Tek çözüm | Başka yazar 403, başka konudan yanıt 422 aldı. Seçim değişti ve kaldırıldı. | [Testler](evidence/v2/unit.log), [çözüm](evidence/v2/screens/mobile-light-solution.png) |
| Oturum, sınırlar ve metin | Süresi biten oturum reddedildi. Altıncı hatalı giriş 429, web kökü dışı istekler 404 aldı. Kod metni çalışmadı. | [SQL](evidence/v2/sql.log), [birim ve HTTP](evidence/v2/unit.log) |
| İki yazar ve canlılık | İki ayrı kayıt oluştu. Yeniden bağlanan istemci diğer yazarın olayını aldı. İki Chrome sürecinde taslak korundu. | [Testler](evidence/v2/unit.log), [tarayıcı](evidence/v2/browser.log) |
| Moderatör masası | Benzetilen bekleme kararında taslak gizli kaldı. Üye masaya giremedi. İtiraz, kaldırma ve bildirim tamamlandı. | [Masa](evidence/v2/screens/desktop-light-desk.png), [akış](evidence/v2/browser.log) |
| Gerçek arayüz | 1366 × 900 ve 390 × 844, açık ve koyu tema. Ölçülen karelerde yatay taşma, izlenen sayfada JavaScript hatası görülmedi. | [32 PNG](evidence/v2/screens/), [koşu günlüğü](evidence/v2/capture.log) |

## Deneylerin sınırları

- **Arama** · A kümesi (20 sorgu, hedefler konulara bakılarak seçildi, kör değil): Hit@3 Kasım 14/20, kelime 18/20, harf parçasıyla 19/20, anlam eklenince 19/20. B kümesi (80 sorgu yalnız kategori adlarına bakılarak yazıldı, yargılar sonuçlardan önce donduruldu; yalnız 11 tanesinin konusu var): Hit@3 4, 9, 9, 11 (/11), MRR 0.735 → 0.894. Anlam katmanı konusu olmayan sorgularda da sonuç getiriyor (48 → 54 / 69). Ham sonuç: [search_2026-12-18.json](checks/results/search_2026-12-18.json), sorgular [B](checks/data/search_queries_b.tsv), yargılar [B](checks/data/search_judgments_b.json). Eşik için seçilmiş 15 ilgisiz denemede bir yanlış öneri kaldı; [kalibrasyon](evidence/v2/calibration.log) bağımsız bir başarı oranı vermez.
- **Moderasyon (yeni deney)** · 60 uydurma mesaj, 3 sınıf × 20, [etiketler](checks/data/moderation_labels.json) çalıştırmadan önce `e745092` ile donduruldu. İki tur, her turda iki koşu. Tur 1 (6 sn / 8 sn süre sınırı): [1](checks/results/moderation_2026-12-18.json), [2](checks/results/moderation_2026-12-18_tekrar.json); Gemini 60 mesajdan 24 ve 29 tanesine yanıt vermedi (çoğu zaman aşımı). Tur 2 (60 sn / 120 sn): [1](checks/results/moderation_2026-12-18_uzun1.json), [2](checks/results/moderation_2026-12-18_uzun2.json); Gemini 1 ve 28 mesaja yanıt vermedi (503 ve 429 hız sınırı, zaman aşımı yok). Tur 2 doğruluk (yerel / Gemini / gerçek sistem): koşu 1 0.767 / 0.850 / 0.867, koşu 2 0.767 / 0.533 / 0.833. Gerçek sistemde engelleme kesinliği 1.00, duyarlılığı 0.95. İroni ve ima yerel filtreden geçiyor. Etiketleyen tek kişi, liste ve test seti aynı ekipten.
- **Moderasyon (ilk deney)** · [15 örnek](checks/moderation_cases.tsv) `a13249b` ile sabitlendi: 9/15 uyuştu, 7 istek yerele düştü, sınırdaki beşi incelemeye gitmedi. Ham çıktı [evidence/v2/moderation.json](evidence/v2/moderation.json) olduğu gibi korunuyor.
- **Arama, geniş demo (küme C)** · 120 konu, 22 sorgu (18 hedefli), sorgular korpusu yazan yardımcı tarafından yazıldı: kör değil. Hit@3 3/18, 16/18, 18/18, 18/18; Hit@1 1, 14, 15, 17; MRR 0,188 / 0,848 / 0,917 / 0,972. Ham: [search_wide_2026-12-18.json](checks/results/search_wide_2026-12-18.json), betik `checks/wide_search.py`.
- **Yarar** · `helped` temiz başlangıçta 0. İki test kullanıcısının üç seçimi iki satır oluşturdu. Bu değer öğrencilerde gerçekten önlenen tekrar sayısını göstermez.
- **Kapsam** · Kasım `60a4dac`, ilk geri kurulum `b99310b`, V2 omurga `b6b4da7`. Ara rapor temel akışları ve beğenmeme, alt yanıt, sıralama, Gemini vaatlerini belgeliyor. Benzer soru ve çözüm ekip ekleri. V2’de yorum sayısına göre sıralamanın yerini son hareket aldı. Durum filtresi açık konularla sınırlı. Yanıt ağacı en fazla 50 düzey iner, aşan yanıt 422 alır.
- **Bekleyenler** · Laboratuvar sayfasındaki “B bekliyor” alanı değişmedi; rapordaki B kümesi onu değil, yapay zekâ yardımcısının yazdığı 80 sorguyu kullanır. Üyeler adına sorgu yazılmadı. ZIP (`EngDesign25_V2_41b6448.zip`) bu turdan önceki kodu içeriyor, yeniden paketlenmedi. Kişi katkıları ara raporun 7. sayfasıyla sınırlı. Final katkılarını ekip daha sonra belirleyecek. Takıma özel özgün görev metni bulunamadı. Hoca geri bildirimi yok.

