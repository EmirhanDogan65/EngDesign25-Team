# Buffer Overflow · Muhittin için proje turu

## Bir dakikada anlatım

Bir öğrenci “veritabanı kilitlenmesi” diye yazıyor. Forum, başlığında “SQLite veri tabanı kilitli hatası” geçen 7 numaralı eski soruyu getiriyor. Öğrenci çözümü okuyup işine yaradığını söyleyebiliyor. Aradığı yanıtı bulamazsa aynı kutudan yeni bir soru açabiliyor.

Sunucuyu tek komutla çalıştırıyoruz. Python yetkiyi denetliyor, SQLite soruyu, etiketleri ve iki arama indeksini birlikte güncelliyor. Kelime araması teknik terimleri, üç harfli parçalar Türkçedeki benzer biçimleri yakalıyor. Gemini açıksa anlam sırası da eklenebiliyor. Yanıt geldiğinde açık sayfaya haber veriyoruz. Tartışma uzarsa harita çözümün hangi dalda olduğunu gösteriyor.

24 kurgusal soruda 20 sabit arama yaptık. Hedefin ilk üçte çıkma sayısı Kasım sıralamasında 14, kelimede 18, harf parçalarıyla 19, anlam eklenince yine 19 oldu. Bir kişinin gerçekten ikinci bir soru açmaktan vazgeçtiğini bu deneyle kanıtlayamayız.

## Önce hangi üç dosyayı okuyayım?

1. **`web/js/api.js`** içindeki `createPost`, `suggestions` ve `solve` satırlarını bul. Tarayıcının hangi adrese hangi alanları gönderdiğini gör.
2. **`forum/server.py`** içinde bu üç yolu bul. Kimliğin nereden geldiğine ve `commit` ile `live.flush` sırasına dikkat et.
3. **`forum/topics.py`** içinde `create_post`, `suggestions` ve `solution` işlevlerini takip et. Birine ait olma kontrolünün nerede yapıldığını göster.

## 15 dakikalık prova

`python3 main.py` ile başlat. [Yerel forumu aç](http://127.0.0.1:8000/). İnternetsiz prova için `GEMINI_API_KEY='' python3 main.py` kullan. Normal ve gizli pencerede ayrı ayrı `defne` ve `muhittin` ile gir. Yerel demo parolası `Forum25!demo`.

- **0–5 dakika** · Tek kutuda “veritabanı kilitlenmesi” yaz. 7 numaralı soruyu aç, çözümü ve haritayı göster. Soru sor ekranında aynı başlıkla “Bu sorunumu çözdü” seçeneğini de göster.
- **5–10 dakika** · Defne yeni bir soru açsın. Örneğin “Python ile iki bağlantıyı nasıl sıraya koyarım?” başlığına bir kategori ve `python, sqlite` eklesin. Muhittin oy versin, yanıt yazsın. Defne canlı uyarıyı açsın, alt yanıt yazıp çözümü seçsin. Defne yerel filtrede “Sen aptalsın” örneğine itiraz etsin. Muhittin masadan kaldırsın.
- **10–15 dakika** · Laboratuvarda “kilitlenmesi” ve “kelime başlangıcı” örneklerini karşılaştır. Kayıtlı sonuçları, moderasyon hatalarını ve sınırları anlat. Ardından beş dakika soru-cevap var.

## 1 · Soru nasıl yayımlanıyor?

**Tarayıcı.** `web/js/pages/ask.js` başlığı, içeriği, seçilen kategoriyi ve etiketleri toplar. `web/js/api.js → createPost`, `POST /api/posts` ile JSON yollar. İstemci yazar kimliğini seçemez.

**Sunucu.** `forum/server.py → _identity` çerezi `forum/accounts.py → identify` ile doğrular. `forum/topics.py → create_post` giriş ister. `_post_fields` başlığı 3–160, metni 1–5000 karakterle sınırlar, kategorinin varlığını denetler. `_validate_tags` en çok beş farklı, 1–24 karakterlik etikete izin verir.

**Karar.** `_moderated` başlık, içerik ve etiketleri `forum/moderation.py → assess` işlevine verir. Karar verilirken SQLite yazma işlemi açık tutulmaz. İnceleme bekleyen kayıt 202, engel 422 döner. Her ikisinde de içerik `moderation_items` içinde kalır. Yayımlanan sorunun yanıtı 201 ve yeni kimliktir.

**Kayıt.** `posts` satırı ve `_save_tags` ile bağlanan etiketler aynı işlemde yazılır. `forum/schema.sql` içindeki `fts_ai` ve `posts_tri_ai` iki indeks satırını açar. `fts_pt_ai` ve `pt_ai` etiket sütunlarını yeniler. Değişiklik ve silme tetikleyicileri de vardır. Hata halinde işlem geri alınır. Sunucu kaydı kesinleştirdikten sonra olayları yollar ve vektör güncellemesini sıraya alır.

## 2 · Benzer soruları nasıl buluyoruz?

`web/js/askbox.js` 250 ms, `web/js/pages/ask.js` 300 ms bekler. Üç karakterden kısa metinde sorgu gitmez. Geç kalan eski yanıtlar sıra numarasıyla elenir. `GET /api/suggestions?q=…` aynı `forum/search.py → rank` işlevini arama listesiyle paylaşır.

1. `by_word` sözcüklerin başını FTS5 ile arar. Başlık sorunu özetler, etiket alanı belirtir, uzun gövdede tesadüfi eşleşme artar. Bu nedenle BM25 katsayıları 8, 4 ve 1. Yorumlar indeks dışında kalır.
2. `by_part` metni sadeleştirir ve üçlü parçalara böler. `close_enough` komşu kelimeleri de birleştirerek “veri tabanı” ile “veritabanı”nı karşılaştırır. Anlamlı sorgu sözcüklerinin toplam uzunluğunun en az yarısı eşleşmelidir.
3. Geçerli 768 boyutlu vektör varsa `_semantic_scores` iç çarpımı ölçer. `merge` her listede birinciye 1/61, ikinciye 1/62 puan ekler. Eşitlikte büyük kimlik öne geçer. Öneri için metin yakınlığı veya anlam eşiği gerekir. Tek kutu dört, form üç aday gösterir. Yeni soru açma yolu hep açıktır.

## 3 · Çözümü kim seçebilir?

**Kimlik.** `web/js/pages/topic.js` içinde “Çözüm bu” ile `api.solve` çağrılır. `PUT /api/posts/7/solution` isteği yalnızca `comment_id` taşır. `accounts.identify` çerezdeki rastgele değerin SHA-256 özetini geçerli `sessions` kayıtlarında arar. Görünen ad değişse bile kimlik aynı kalır.

**Yetki.** `forum/topics.py → solution` girişsiz isteği durdurur. Oturum sahibinin kimliği `posts.author_id` ile uyuşmazsa 403, yanıt silinmişse veya başka konuya aitse 422 döner. Kendi yanıtımı seçebilirim. Bu seçim profilimdeki başkalarına sağladığım çözüm sayısını artırmaz.

**Bütünlük.** `solutions.post_id` birincil anahtardır. `(post_id, comment_id)` beraber `comments(post_id, id)` çiftine bağlanır. İlk seçim satır ekler, yeni seçim aynı satırı günceller. `null` işareti kaldırır. Yeni seçilen yanıt başka bir üyeye aitse o üyeye bildirim yazılır.

## Veri haritası

| Tablolar | Tek cümlede görevi |
|---|---|
| `users`, `sessions` | Üye, rol ve yedi günlük oturumun özeti. |
| `categories`, `posts` | Her soru bir yazara ve bir kategoriye bağlanır. |
| `tags`, `post_tags` | Aynı etiket farklı sorularda kullanılabilir. |
| `comments`, `solutions` | Ebeveyn, derinlik ve aynı konudaki tek çözüm. |
| `votes`, `comment_likes`, `saves` | Tekrar edilen seçimler benzersiz anahtarla korunur. |
| `posts_fts`, `posts_tri`, `embeddings` | Sözcükler, harf parçaları ve içerik özetiyle doğrulanan vektör. |
| `moderation_items`, `moderation_log` | Karar bekleyen içerik ile yöntem, süre ve kısa karar geçmişi. |
| `notifications`, `helped` | Kişisel bildirimler ve üye–soru başına tek yarar beyanı. |

## Dört kararı tek cümleyle savun

- **Yapı.** Tek dosya ve ayrı servisler arasından modüllü tek uygulamayı seçtik, çünkü parçaları ayrı sınarken tek komutla açabiliyoruz ve ortak süreç riskini kabul ediyoruz.
- **Arama.** Yalnız sözcük aramasının kaçırdığı Türkçe biçimler için ikinci indeksin maliyetini kabul ettik, anlam katmanını bağlantıya bağlı tuttuk.
- **Canlılık.** Tek yönlü bildirim için sürekli sorgulama ve WebSocket yerine SSE seçtik, açık bağlantı başına bir iş parçacığı kullandığımız için sınırı 50 koyduk.
- **Moderasyon.** Yalnız model veya yalnız insan seçeneği yerine karma yaklaşımı seçtik, bunun bedeli inceleme bekleyen metinler ve moderatör zamanıdır.

## Sunucu dosyalarının haritası

| Dosya | Anlatırken izle |
|---|---|
| `main.py` | Ortamı ve veritabanını hazırlar. Sunucuyu yalnız yerel adreste başlatır. |
| `forum/__init__.py` | Ortak `ApiError` sınıfını tanımlar. HTTP durumunu ve hata gövdesini taşır. |
| `forum/server.py` | HTTP yöntemini ve yolu doğru işleve bağlar. İşlem bitince kaydeder veya geri alır. |
| `forum/accounts.py` | Parolayı kişiye özgü tuz ile scrypt kullanarak doğrular. Oturum, rol, profil ve rozetleri yönetir. |
| `forum/db.py` | Bağlantıda yabancı anahtarları etkinleştirir ve `fold` işlevini kaydeder. İlk açılışta şemayı ve kurgusal veriyi kurar. |
| `forum/schema.sql` | İlişki ve benzersizlik kurallarını tanımlar. Tetikleyicilerle iki arama indeksini günceller. |
| `forum/topics.py` | Soru, yanıt, oy, kayıt ve çözümü yönetir. Yazar yetkisini ve konu ilişkilerini doğrular. |
| `forum/search.py` | İki yerel sıralamayı isteğe bağlı vektörlerle birleştirir. Öneri, laboratuvar ve yarar beyanını yönetir. |
| `forum/gemini.py` | Dış modele erişen tek modüldür. Süre dolarsa veya cevap geçersizse yerel akışa dönülmesini sağlar. |
| `forum/moderation.py` | Bir metne yayımla, beklet veya engelle kararı verir. İtirazı, bildirimi ve moderatör kararını yönetir. |
| `forum/live.py` | Değişikliği işlem bitene kadar bekletir. Olayı ilgili bağlantılara iletir ve kişisel bildirimleri yönetir. |

### Hangi dosya kanıt sağlar?

`demo.json` 24 sorunun numarasını sabit tutar. `demo_threads.json` tartışma dallarını besler. `checks/queries.tsv` hedefleri, `checks/moderation_cases.tsv` beklenen kararları içerir. `checks/experiment.py` sabit vektörlerden sıralamayı yeniden üretir. `checks/invariants.py` ilişkileri doğrudan SQLite üzerinde sınar. `checks/verify.py` gerçek HTTP sunucusunu açar. `checks/browser.py` tarayıcı senaryolarını yürütür. `checks/capture.py` iki tema ve iki genişlikte kanıt toplar.

## Tarayıcı dosyalarının haritası

Aşağıdaki JavaScript dosyaları `web/js/` altında. Ana belge `web/index.html`, görünüm ve telefon yerleşimi `web/css/style.css` içinde.

| Dosya | Anlatırken izle |
|---|---|
| `app.js` | Oturumu okuyup sayfayı açar. Temayı, üst çubuğu ve canlı olayları yönetir. |
| `api.js` | JSON isteklerini ve canlı bağlantıyı bir arada tutar. Hata gövdelerini forma iletir. |
| `route.js` | Adresin kare işaretinden sonraki kısmını okur ve yazar. Adres değişikliklerini dinler. |
| `ui.js` | Ortak düğme, kart ve iletişim kutularını oluşturur. Kullanıcı metnini tarayıcının çalıştıracağı HTML olarak yorumlamaz. |
| `askbox.js` | Yazma durunca öneri ister. Klavye seçimini ve geç kalan sonuçları yönetir. |
| `band.js` | Ana sayfadaki Taşköprü çizimini kurar. Ortak arama kutusunu bu alana yerleştirir. |
| `tree.js` | Üst yanıt kimliğinden ağaç kurar. Bir yığınla dolaşıp haritayı ve çözüme giden dalı çıkarır. |
| `pages/home.js` | Soruları ve yan sütunu gösterir. Filtreleri, sıralamayı ve sonraki sayfayı yönetir. |
| `pages/ask.js` | Yeni sorunun alanlarını toplar. Üç adaya kadar çözüm önizlemesi ve yarar düğmesi sunar. |
| `pages/topic.js` | Soruyu, çözümü ve tartışmayı çizer. Yanıt, oy, çözüm ve canlı uyarı eylemlerini işler. |
| `pages/profile.js` | Profilde soruları, yanıtları ve rozetleri gösterir. Kayıtlı sorular kişisel görünümde yer alır. |
| `pages/desk.js` | Moderatöre açık işleri ve karar günlüğünü gösterir. Kararı API’ye gönderir. |
| `pages/lab.js` | Sorguyu yöntemlere göre karşılaştırır. Bilinen hedefi ve mevcut toplamları gösterir. |

## Hoca sorarsa

1. **Neden SQLite?** Tek sınıf demosunda ek sunucu kurmadan işlem, yabancı anahtar ve FTS5 kullanabiliyoruz. Aynı anda çok sayıda yazarı olan büyük bir hizmette yazma kapasitesini yeniden ölçeriz.
2. **Bir yorum başka konuya bağlanabilir mi?** Uygulama üst yorumun konusuna bakıyor. Veritabanı da konu ve üst yorum çiftini aynı satırda arıyor.
3. **Aynı oy iki kere gelirse?** Üye ve soru ortak birincil anahtar. Artıdan eksiye geçiş aynı satırı değiştiriyor, sıfır satırı kaldırıyor. Sayıları satırlardan hesaplıyoruz. Kendi soruma oy veremem.
4. **Çözümü iki kişi seçerse?** Sunucu yalnız soru sahibini kabul ediyor. Aynı sahibin iki seçimi de tek satıra yazılıyor, son kaydedilen seçim kalıyor.
5. **Yorum derinliğini nasıl sınırladınız?** Konu başına 200 yanıt satırı ve en fazla 50 düzey var (`topics.MAX_DEPTH`). 51. düzeye yanıt 422 döner; testi `checks/test_contract.py`. Altı dolu bir yanıt silinirse dal korunuyor.
6. **Etiket değişince eski sonuç kalıyor mu?** İki FTS indeksi aynı işlemde güncelleniyor. Gecikmeli vektörün içerik özeti uyuşmuyorsa arama o vektörü atlıyor.
7. **Sıralama ve filtreler nasıl birleşir?** Sorgu adaylarının kategori, etiket ve açık durumuyla kesişimi alınır. Sorguda ilgililik, diğer durumda son hareket varsayılandır. Yeni ve beğeni sıraları da var. Her sayfa 12 kayıt.
8. **RRF neyi topluyor?** Her yöntemdeki sıranın katkısını topluyoruz. İki listede üçüncü olan aday yaklaşık 2/63 puan alır. Yalnız birinde birinci olanın puanı 1/61’dir.
9. **Arama deneyi neyi ölçüyor?** Önceden seçilen tek hedefin ilk üçe girmesini ölçüyor. A kümesinde anlam katmanı ek isabet getirmedi. 80 sorguluk kör B kümesinde (11'inin konusu var) Hit@3 11/11 verdi ama cevapsız sorgularda öneri sayısı arttı. Sonuçlar `checks/results/search_*.json` içinde. Gerçek öğrenci başarısına genelleyemeyiz.
10. **Gemini kapanırsa?** Arama iki yerel katmanla sürer. Moderasyonda üç saniyelik sınır, bozuk yanıt veya kota hatası yerel sözcük listesine götürür. Bu liste bağlamı kaçırabilir.
11. **Moderasyonda en önemli hata neydi?** 15 örneğin 9’u beklenen kararla uyuştu. Bir hakaret geçti, beş sınır örneği incelemeye gitmedi. Engellenen yazar bir kez itiraz edebilir, üyeler yayımlanmış içeriği bildirebilir.
12. **Canlı olay neden kayıttan sonra?** Geri alınmış bir yanıtı başka sekmeye duyurmak istemiyoruz. SSE bağlantısı yeniden açılabilir. Kesintide kaçan her olayın teslimi garanti edilmiyor.
13. **Kaç tekrar önlediniz?** `helped`, üyenin yaptığı yarar beyanını sayar. Test kullanıcısının tıklamasından gerçek bir tekrar azalması hesaplamıyoruz.
