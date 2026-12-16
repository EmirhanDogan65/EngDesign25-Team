# Takım 25 · EngDesign Forum V2

> Bu dosya özgün 24 soruluk deneyin kaydıdır. Paylaşım sürümünde ekip bilgileri çıkarıldı, moderatör adı değişti ve ekran görüntüleri yeniden çekildi. [Geniş demoyu başlatma](README.md) ve [35 testin çıktısı](evidence/team/unit.log) ayrıca bulunuyor.

**16 Aralık 2026** · Uygulama `b7afd33` · Deney ve testler `b8ceb80` · Temiz kopyanın ekran görüntüleri ve test çıktıları `4d7d301`.

## Başlatma ve prova

Arşivi açıp `main.py` bulunan klasörde `python3 main.py` komutunu çalıştır. [Yerel forumu aç](http://127.0.0.1:8000/). Python 3.10 ve FTS5 trigram desteği bulunan SQLite ile yeni dosyaya 24 kurgusal soru yüklenir. Anahtar zorunlu değildir. Yerel demo hesapları `defne` ve `moderator`, parola `Forum25!demo`. Ayrı tarayıcı profilleri kullan.

1. Tek kutuda **veritabanı kilitlenmesi** yaz. 7 numaralı sorunun hazır çözümünü, tartışma haritasını ve çözüm yolunu göster. Soru formunda aynı metinle **Bu sorunumu çözdü** seçimini dene.
2. Defne ile ayrı bir soru aç, kategori ve iki etiket ekle. Moderatör ile oy ver, yön değiştir ve yanıtla. Defne ile canlı uyarıyı aç, alt yanıt yaz ve çözümü seç.
3. İnternetsiz provada Defne ile **Sen aptalsın** örneğine itiraz et. Moderatör ile **Masa** üzerinden kaldır, sonra Defne’nin bildirimini kontrol et. Laboratuvarda **veritabanı kilitlenmesi** ve **kelime başlangıcı** sorgularını karşılaştır.
4. Anahtar tanımlı bilgisayarda yerel filtreyi göstermek için `GEMINI_API_KEY='' python3 main.py` ile başlat. Uygulama çevrimdışıyken laboratuvarın anlam sütunu boş kalır. Ölçülen dört yöntemi anahtarsız tekrarlamak için `python3 checks/experiment.py` çalıştır.

## Dosyalar

- [İngilizce final raporu](delivery/CEN317_Takim25_Final.pdf) 126 fiziksel sayfa. Basılı numaralarla Ek A sayfa 7–9’da deney ve testleri, Ek B 10–13’te sekiz görüntüyü, Ek C 14–122’de uygulama kaynak kodunu içerir. [Düzenlenebilir rapor](delivery/CEN317_Takim25_Final.docx) takım taslağından üretildi.
- [Türkçe sunum](delivery/CEN317_Takim25_Sunum.pptx) 10 slayt, [PDF yedeği](delivery/CEN317_Takim25_Sunum.pdf) ve [zamanlı konuşma notları](delivery/Sunum_Notlari.md). Üç üyeyle süreli prova yapılmadı.
- [Altı sayfalık proje turu](delivery/Takim25_Proje_Turu.pdf) bir dakikalık özeti, okuma sırasını, üç akışı, modül ve tablo haritasını, dört kararı ve 13 olası soruyu içerir. [Metin sürümü](PROJE_TURU.md).
- Kaynaklar paketin kökünde. [Kurulum, hesaplar ve yeniden sınama](README.md) ile [V2 sözleşmesi](PLAN_V2.md) aynı dizinde. [Kanıt klasörü](evidence/v2/) 32 ham PNG, JSON çıktıları, vektörler ve günlükleri içerir. `evidence/ranking.json` yalnız Kasım karşılaştırmasının V1 referansıdır.

## Doğrulama kaydı

`git archive` ile boş dizine çıkarılan uygulamada kayıtlı oturum, gerçek veritabanı veya anahtar yoktu. [Ortam ve sürüm](evidence/v2/version.txt) Python 3.10.12, SQLite 3.37.2 ve Chrome 147. Günlükler aşağıdaki bağlantılardadır. Testlerdeki gerçek istekleri, benzetimleri ve canlı moderasyon örneklerini ayrı değerlendirdik.

| Beklenti | Gözlenen sonuç | Kanıt |
|---|---|---|
| Kategori, çoklu etiket ve konu açma | 24 konu iki sayfada açıldı. Yeni soru, yanıt ve çözüm dört görünümde tamamlandı. | [Tarayıcı](evidence/v2/browser.log), [dört görünüm](evidence/v2/capture.log) |
| Etiket, kategori, sorgu ve açık durum | Düzenlenen soru yeni etiketi ve kategorisiyle bulundu, eski etiketle çıkmadı. Açık listede çözüm işareti yoktu. | [Sunucu testleri](test_server.py), [32 test](evidence/v2/unit.log) |
| FTS5 ve tutarlılık | `robo` hedef 5’i, `mutex` yalnız 2’yi getirdi. Yalnız yanıttaki terim bulunmadı. Bağ taşıma, etiket değişimi, silme ve hata sonrası iki indeks denetlendi. | [SQL](evidence/v2/sql.log), [son kontroller](checks/test_final.py) |
| Yorum ve beğeni | Aynı beğeniyi iki kez göndermek tek satır bıraktı. Üst yanıt silindiğinde alt yanıt kaldı. | [Birim ve HTTP](evidence/v2/unit.log), [Chrome](evidence/v2/browser.log) |
| Türkçe yerel filtre | Teknik eleştiri yayımlandı, kişisel hakaret engellendi ve itiraz açıldı. | [Tarayıcı](evidence/v2/browser.log) |
| Tek oy | +1, +1, −1 ve 0 adımlarında beklenen iki sayaç doğrulandı. Kendi sorusuna oy vermek 403 döndü. | [Üyelik testi](test_server.py), [günlük](evidence/v2/unit.log) |
| Yanıt ağacı | Başka konunun ebeveyni reddedildi. Derinlik 50 görüntülendi ve 51’e yanıt eklendi. Konu başına sınır 200 satır. | [SQL](evidence/v2/sql.log), [tarayıcı](evidence/v2/browser.log) |
| Sıralama | Eşit beğenide büyük kimlik iki denemede de önce geldi. Arama ilgililikle, akış son hareketle açıldı. | [Son sınamalar](checks/test_final.py), [test çıktısı](evidence/v2/unit.log) |
| Model ve yedek | Benzetilen 429, zaman aşımı ve bozuk yanıtta yerel yöntem çalıştı. Canlı 15 örnekte 9 karar beklenenle uyuştu. | [Testler](evidence/v2/unit.log), [canlı örnekler](evidence/v2/moderation.json) |
| Benzer sorular | Kilitlenme sorgusunda 7 ilk sıradaydı. “hava durumu” sonuç vermedi. | [Akış](evidence/v2/browser.log), [öneri](evidence/v2/screens/desktop-light-suggest.png) |
| Tek çözüm | Başka yazar 403, başka konudan yanıt 422 aldı. Seçim değişti ve kaldırıldı. | [Testler](evidence/v2/unit.log), [çözüm](evidence/v2/screens/mobile-light-solution.png) |
| Oturum, sınırlar ve metin | Süresi biten oturum reddedildi. Altıncı hatalı giriş 429, web kökü dışı istekler 404 aldı. Kod metni çalışmadı. | [SQL](evidence/v2/sql.log), [birim ve HTTP](evidence/v2/unit.log) |
| İki yazar ve canlılık | İki ayrı kayıt oluştu. Yeniden bağlanan istemci diğer yazarın olayını aldı. İki Chrome sürecinde taslak korundu. | [Testler](evidence/v2/unit.log), [tarayıcı](evidence/v2/browser.log) |
| Moderatör masası | Benzetilen bekleme kararında taslak gizli kaldı. Üye masaya giremedi. İtiraz, kaldırma ve bildirim tamamlandı. | [Masa](evidence/v2/screens/desktop-light-desk.png), [akış](evidence/v2/browser.log) |
| Gerçek arayüz | 1366 × 900 ve 390 × 844, açık ve koyu tema. Ölçülen karelerde yatay taşma, izlenen sayfada JavaScript hatası görülmedi. | [32 PNG](evidence/v2/screens/), [koşu günlüğü](evidence/v2/capture.log) |

## Deneylerin sınırları

- **Arama** · Sorgular `8cb2114`, uygulama `b7afd33`. [A kümesi](checks/queries.tsv) için Kasım 14/20, kelime 18/20, harf parçasıyla 19/20, anlam eklenince 19/20. “kelime başlangıcı” dört yöntemde de kaçtı. [Her sıranın ilk üçü](evidence/v2/search.json) ve [tekrar özeti](evidence/v2/replay.log). Eşik için seçilmiş 15 ilgisiz denemede bir yanlış öneri kaldı. [Kalibrasyon](evidence/v2/calibration.log) bağımsız bir başarı oranı vermez.
- **Moderasyon** · [Beklentiler](checks/moderation_cases.tsv) `a13249b` sürümünde sabitlendi. Gemini kararları 5/8, yerel yedek 4/7, ortalama 1,985 saniye. H4 geçti. S2 engellendi. S1, S3, S4 ve S5 yayımlandı. Sınırdaki beş örnekten hiçbiri incelemeye yönelmedi. Kayıtlar her geri dönüşün kesin nedenini göstermiyor.
- **Yarar** · `helped` temiz başlangıçta 0. İki test kullanıcısının üç seçimi iki satır oluşturdu. Bu değer öğrencilerde gerçekten önlenen tekrar sayısını göstermez.
- **Kapsam** · Kasım `60a4dac`, ilk geri kurulum `b99310b`, V2 omurga `b6b4da7`. Ara rapor temel akışları ve beğenmeme, alt yanıt, sıralama, Gemini vaatlerini belgeliyor. Benzer soru ve çözüm ekip ekleri. V2’de yorum sayısına göre sıralamanın yerini son hareket aldı. Durum filtresi açık konularla sınırlı. Bağımsız bir derinlik sınırı yok.
- **Bekleyenler** · B kümesi için takımın onar sorgusu bulunmuyor. Üyeler adına sorgu yazılmadı. Kişi katkıları ara raporun 7. sayfasıyla sınırlı. Final katkılarını ekip daha sonra belirleyecek. Takıma özel özgün görev metni bulunamadı. Hoca geri bildirimi yok.

## Resmî teslim

[Şablonlar ve ders bilgisi](https://bmb.cu.edu.tr/cu/student/cen317-engineering-design) ile [değerlendirme ölçütleri](https://bmb.cu.edu.tr/storage/engineering%20design/CEN317_Engineering_desing_rubicle__turkish_final.pdf) uyarınca bilgilendirme %5, ara rapor %35, final raporu ve sunum birlikte %60.

[Final duyurusu](https://bmb.cu.edu.tr/haber-detay/719/cen317-engineering-design-final-raporu-ve-sunumu-hk) uyarınca **18 Aralık 2026 saat 23.59** son tarih. Alıcı **cen317engineeringdesign@gmail.com**, konu **25. Takım**. E-posta eki final PDF’sidir. ZIP yerel proje paketidir. 25 Aralık’ta ayrı slayt dosyasıyla 15 dakika sunum ve 5 dakika soru-cevap var. Üç ekip üyesi de katılacak. E-posta gönderilmedi.
