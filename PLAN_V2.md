# EngDesign Forum, ikinci sürüm planı

Takım 25, CEN317. Yazıldığı gün: 16 Aralık 2026. Bu plan PLAN.md'nin yerine geçmez, üstüne eklenir. Çelişki olursa bu dosya geçerlidir.

## 0. Çalışma biçimi

- Mimari kararlar 1. bölümde verildi. Yeniden tasarlama turu yapma. Bir karar uygulanamıyorsa dur, nedenini ve tek bir önerini yaz.
- Uygulamayı Luna High yapsın. Pahalı model yalnızca her turun sonundaki incelemede kullanılsın.
- Arayüz hazır. `web/` klasörü, bu plandaki API'yi taklit eden bir sunucuya karşı baştan sona denendi. 320 ile 1920 piksel arasında taşma yok, iki temada da yazı karşıtlığı yeterli. Görünümünü değiştirme. Hata bulursan en küçük düzeltmeyi yap ve commit mesajında yaz.
- Üç tur var. Her turun sonunda testler geçer, commit atılır, en fazla on satır özet yazılır ve **durulur**. "Devam" denmeden sonraki tura geçilmez.
- Kota biterse yarım iş bırakma. Son çalışan commit'e dön ve durumu yaz.
- `python3 main.py` kurulum gerektirmeden çalışmaya devam eder. Yeni Python paketi yok.
- 5. bölümdeki "yapılmayacaklar" listesindeki hiçbir şeyi ekleme.

Paketin içi:

| Yol | Ne işe yarar |
|---|---|
| `web/` | Hazır arayüz. Projedeki `web/` klasörünün yerine geçer |
| `EngDesign_Forum_v2.html` | Aynı arayüzün örnek veriyle çalışan önizlemesi. Davranış ve görünüm referansı. İçindeki sayılar örnektir |
| `referans/arama.py` | Denenmiş arama katmanları ve öneri kuralı |
| `referans/demo_threads.json` | Derin tartışmalar ve kod blokları |
| `referans/alakasiz_sorgular.txt` | Önerinin susması gereken 15 arama |
| `referans/arayuz_akisi.py` | Arayüzün tarayıcı testi. Gerçek sunucuya uyarlanıp kabul testi olur |

## 1. Mimari kararlar

Her karar rapora şu dört satırla girer: seçenekler, seçim, neden, bedel.

### Karar 1. Yapı: tek uygulama, ayrı modüller
- **Seçenekler:** tek dosya, modüllü tek uygulama, ayrı servisler.
- **Neden:** Her parçanın tek işi olur ve ayrı test edilir. Yine de tek komutla açılır.
- **Bedel:** Bir modüldeki çökme bütün uygulamayı etkiler. Bu ölçekte kabul ediyoruz.

### Karar 2. Arama: kelime, harf parçası ve anlam birlikte
- **Seçenekler:** yalnız kelime, kelime ve harf parçası, buna ek olarak anlam.
- **Neden:** Türkçe ekler kelimeyi değiştiriyor ("kilitli", "kilitlenmesi"). Öğrenciler bazen İngilizce terimle arıyor ("merge conflict"). İlkini harf parçası, ikincisini anlam katmanı çözer.
- **Bedel:** İkinci bir indeks tutulur. Anlam katmanı internet ister. Gemini yoksa ilk iki katman çalışır.
- **Ön deneme:** Karar vermek için yazılan 20 zor aramada doğru soru ilk üçe kelimeyle 12, harf parçası eklenince 17 kez girdi. Kalan üçü İngilizce terimdi. Bu sayılar rapora girmez, rapora 7. bölümdeki deneyin çıktısı girer.

### Karar 3. Canlılık: sunucudan tek yönlü yayın (SSE)
- **Seçenekler:** sayfayı yenilemek, birkaç saniyede bir sormak, tek yönlü yayın, WebSocket.
- **Neden:** Haber yalnızca sunucudan tarayıcıya gidiyor. Standart kitaplıkla yazılıyor, tarayıcı kopunca kendisi bağlanıyor.
- **Bedel:** Açık her sekme sunucuda bir iş parçacığı tutar. Sınır 50 bağlantı.

### Karar 4. Moderasyon: makine karar verir, emin değilse insana sorar
- **Seçenekler:** yalnız makine, yalnız insan, makine ve insan.
- **Neden:** Kumar ve ark. (2024) model sonuçlarının topluluğa göre değiştiğini gösteriyor. Sınırdaki yazıyı insan görmeli, engellenen kişi itiraz edebilmeli.
- **Bedel:** Moderatör gerekir, belirsiz yazı bekler.

### Değişmeyen ilkeler
- **Dış servis varsa daha iyi, yoksa yine çalışır.** Gemini kapalıyken forumun her özelliği açılır.
- **Sayaç tutma, satırı say.** Oy, beğeni, çözüm ve puan satırlardan hesaplanır.
- **Yetkiye sunucu karar verir.** Arayüzde gizlenen düğme güvenlik sayılmaz.

## 2. Modüller

```
main.py              başlatır, .env okur
forum/server.py      istek alır, yönlendirir, JSON ve statik dosya döner
forum/accounts.py    kayıt, giriş, oturum, rol, profil, rozet
forum/topics.py      soru, yanıt, oy, beğeni, çözüm, kaydetme
forum/search.py      üç arama katmanı, öneri, laboratuvar
forum/moderation.py  karar, masa, itiraz, bildirme
forum/live.py        canlı yayın ve bildirimler
forum/gemini.py      Gemini ile konuşan tek dosya
forum/db.py          bağlantı açan tek dosya, demo verisi
forum/schema.sql     tablolar, kısıtlar, tetikleyiciler
web/                 arayüz
```

Mimari kuralları `checks/test_architecture.py` denetler ve ihlalde kalır:
1. `sqlite3` yalnızca `db.py` içinde import edilir.
2. `urllib.request` yalnızca `gemini.py` içinde import edilir.
3. `server.py` içinde SQL yok.
4. `web/js` altında `fetch` ve `EventSource` yalnızca `api.js` içinde, adres değiştirme yalnızca `route.js` içinde geçer. `innerHTML` hiçbir yerde geçmez.

İşlevler kısa kalsın. Bugünkü `do_GET` ve `mutate` gibi tek parça büyük işlevler yönlendirme tablosuna ve modüllere bölünür.

## 3. Veri modeli

Var olan tablolar kalır. Değişenler ve yeniler:

- **users**: `username` (benzersiz, `^[a-z0-9_-]{3,24}$`), `name`, `password_hash`, `salt`, `role` (`member`, `moderator`), `created_at`.
- **sessions**: anahtarın kendisi değil SHA-256 özeti, `user_id`, `expires_at` (7 gün).
- **posts**: `edited_at`.
- **comments**: üst sınır kalkar, `CHECK(depth >= 0)`. Derinliğin ebeveynden bir fazla olmasını ve aynı konuya ait olmayı denetleyen kurallar kalır. `edited_at`, `deleted_at` eklenir.
- **comment_likes**(comment_id, user_id, birlikte birincil anahtar).
- **saves**(post_id, user_id, birlikte birincil anahtar).
- **notifications**(id, user_id, actor_id, kind, text, post_id, comment_id, created_at, read_at).
- **moderation_items**(id, source, author_id, post_id, comment_id, payload, reason, state, created_at, decided_by, decided_at). `source`: `model`, `report`, `appeal`. `state`: `blocked`, `open`, `closed`.
- **moderation_log**: `decision`, `method` (`gemini`, `local`, `moderator`), `ms`, `excerpt` (en fazla 40 karakter).
- **embeddings**(post_id birincil anahtar, model, content_hash, vector BLOB).
- **helped**(post_id, user_id, query, created_at, post ve üye birlikte benzersiz).
- **posts_tri**: `fts5(title,tags,content,tokenize='trigram')`. Metin `fold()` ile yazılır. `fold`, `db.connect()` içinde SQLite işlevi olarak kaydedilir ve tetikleyiciler onu kullanır, böylece iki indeks de konuyla aynı işlemde güncellenir.

**Onay bekleyen yazı `posts` veya `comments` tablosuna hiç girmez.** Taslak `payload` içinde durur, onaylanınca yayınlanır. Böylece bekleyen yazının listeye, aramaya veya bildirime sızma yolu kalmaz. Karar verilince `payload` silinir, yalnızca 40 karakterlik özet kalır.

Eski `forum.db` ilk açılışta `forum.v1.db` adıyla yedeklenir ve yeni şemayla kurulur. `demo.json` **değişmez**, çünkü arama deneyi ona bağlı. Tartışmalar `demo_threads.json` dosyasından gelir.

Demo hesapları: `moderator` (moderatör), `defne` ve `selin` (üye). Parolaları README'de yazar, yalnızca yerel demo içindir. Var olan demo yazarları giriş yapılamayan hesaplardır.

## 4. API sözleşmesi

Kaynak `web/js/api.js`. Bütün yollar `/api` altında. Hata gövdesi `{detail}`. Zaman ISO 8601 UTC. Yazma istekleri yalnızca `application/json`.

| İstek | Gövde | Yanıt |
|---|---|---|
| GET /session | | `{user: {username,name,role} \| null}` |
| POST /register, /login | `{username,password}` | `{user}` ve çerez |
| POST /logout | | `{}` |
| GET /sidebar | | `{categories:[{id,name,count}], unanswered:[{id,title}], helpers:[{name,username,solutions}], activity:[{name,text,title,post_id,at}]}` |
| GET /posts | `q, tag, category_id, status=open, sort=active\|new\|likes\|relevance, offset` | `{items:[Post], total}`, sayfa boyu 12 |
| GET /posts/{id} | | `Post` ve `comments:[Comment], watching:[ad], similar:[{id,title,solution_id}]` |
| POST /posts, PATCH /posts/{id} | `{title,content,category_id,tags}` | Karar |
| DELETE /posts/{id} | | `{}` |
| PUT /posts/{id}/vote | `{value:-1\|0\|1}` | `{ok}` |
| PUT /posts/{id}/save | `{on}` | `{ok}` |
| PUT /posts/{id}/solution | `{comment_id: id \| null}` | `{ok}` |
| POST /posts/{id}/helped | `{q}` | `{ok}` |
| POST /posts/{id}/comments | `{content,parent_id}` | Karar |
| PATCH, DELETE /comments/{id} | `{content}` | Karar, `{}` |
| PUT /comments/{id}/like | `{on}` | `{ok}` |
| GET /suggestions | `q` | `[Post]`, en fazla 4 |
| POST /reports | `{kind:'post'\|'comment',id,reason}` | `{ok}` |
| GET /users/{username} | | `{username,name,role,solutions,top_category,questions:[Satır],answers:[Satır],saved?:[Satır],badges:[{name,rule,icon,earned}]}` |
| GET /notifications | | `[{id,name,text,post_id,at,read}]` |
| PUT /notifications/read | | `{}` |
| GET /moderation | | `{counts:{published,pending,blocked}, items:[{id,source,post_id,author_name,content,reason,created_at,is_mine}], log:[{text,decision,method,ms,at}]}` |
| PUT /moderation/{id} | `{decision:'publish'\|'remove'}` | `{ok}` |
| POST /moderation/{id}/appeal | | `{ok}` |
| GET /lab | `q` | `{target:{id,title}\|null, methods:[{key,name,note,ids,items:[{id,title}]}]}` |
| GET /lab/results | | `{samples:[q], prevented, sets:[{name,note,total,scores:[{name,hits\|null,best}]}]}` |
| GET /live | `post_id` | SSE |

- **Karar:** 201 `{state:'published',id}`, 202 `{state:'pending',detail}`, 422 `{state:'blocked',detail,item_id}`. Alan hataları `state` olmadan 422 döner.
- **Post:** `id,title,content,category_id,category_name,tags,author_name,author_username,created_at,edited_at,likes_count,dislikes_count,comments_count,my_vote,saved,is_owner,solution_id,last_reply_name,last_reply_username,last_reply_at`
- **Comment:** `id,author_name,author_username,content,parent_id,depth,created_at,edited_at,likes_count,my_like,is_mine,deleted`
- **Satır:** `post_id,title,text,solved,count,at`
- **Rozet simgeleri:** `reply, check, orange, up`
- **Laboratuvar:** Yöntem adları sırayla Kasım, Kelime, + Harf parçası, + Anlam. Gemini yoksa dördüncüde `ids` ve `items` yer almaz.

## 5. Davranış kuralları

**Hesap.** Parola en az 8 karakter. `hashlib.scrypt(n=2**14, r=8, p=1)`, kişiye özel 16 bayt salt, `hmac.compare_digest`. Yanlış ad ve yanlış parola aynı mesajı verir. Bir ad için 5 dakikada 5 yanlış denemeden sonra 429. Çerez `HttpOnly; SameSite=Strict; Path=/`. Okumak herkese açık, yazmak giriş ister.

**Yanıt ağacı.** Derinlik sınırı yok. Konu başına 200 yanıt sınırı kalır. Sunucuda ve arayüzde özyineleme kullanılmaz. Altında yanıt olan yanıt silinirse metni silinir, satır `deleted: true` olarak kalır. Altı boşsa satır da silinir. Silinen yanıt çözümse çözüm işareti kalkar.

**Oy ve puan.** Kimse kendi sorusuna oy veremez, kendi yanıtını beğenemez (403). Üye kendi yanıtını çözüm seçebilir, ama bu `solutions` sayısına eklenmez. Rozetler: İlk yanıt, İlk çözüm, Dolu portakal (8 çözüm), Çok beğenilen (bir yanıtta 10 beğeni).

**Moderasyon.**
- Anahtar varsa kararı Gemini verir. Yanıt `{"decision":"publish"|"review"|"block","reason":"..."}` biçiminde, `responseMimeType: application/json` ve sıcaklık 0. Süre sınırı 3 saniye.
- Anahtar yoksa, süre dolarsa veya yanıt bozuksa yerel liste karar verir. Liste yalnızca kişiye hakaretleri içerir. "berbat", "rezil", "saçmalık" ve "küfür" listeden çıkar.
- Üyenin yazısı modele talimat olarak değil, değerlendirilecek veri olarak verilir.
- `review` masaya düşer. `block` kaydedilir ama masada görünmez, yazarı bir kez itiraz ederse masaya düşer.
- Bir içerik için aynı anda tek açık bildirim olur.
- Moderatör kendi yazısına karar veremez (403).
- Karar verilince yazara bildirim gider. Düzenlemeler de aynı yoldan geçer, onaylanana kadar eski metin görünür.
- Gemini çağrısı sırasında veritabanı yazma işlemi açık olmaz.

**Arama.**
- Katman 1 ve 2 için `referans/arama.py` davranışı esastır.
- Katman 3: `gemini-embedding-2`, `output_dimensionality: 768`. Soru metni `title: {başlık} | text: {etiketler ve metin}`, arama metni `task: search result | query: {arama}` olarak gönderilir. Vektörler normalize gelir, benzerlik iç çarpımdır. Soru vektörü yazma işleminden sonra arka planda hesaplanır, içerik değişince yenilenir.
- Arama vektörü için süre sınırı 2 saniye. Son 256 arama bellekte tutulur. Hata olursa katman 3 sessizce atlanır.
- Katmanlar sıra birleştirmeyle (RRF, k=60) toplanır.
- Listeye giren sonuç en az birini sağlar: kelime eşleşmesi, `close_enough`, anlam eşiği.
- Öneri en fazla 4. `close_enough` veya anlam eşiği sağlanmalı. Anlam eşiği `alakasiz_sorgular.txt` içinde en çok 1 yanlış öneri verecek en düşük değer olarak seçilir ve seçim kaydedilir.

**Canlı yayın.** `text/event-stream`, her olay `data: {json}`, 15 saniyede bir `: ping`. Olay yalnızca commit'ten sonra yayınlanır. Bağlantı başına sınırlı kuyruk, dolarsa bağlantı kapanır. 50'den fazla bağlantıda 503.

| Olay | Alanlar | Kime |
|---|---|---|
| `reply.created` | `post_id, comment_id, name, username` | herkes |
| `post.changed` | `post_id` | o soruyu açanlar |
| `activity` | `item` | herkes |
| `presence` | `post_id, names` | o soruyu açanlar |
| `notification` | `item` | yalnızca ilgili üye |
| `desk.count` | `count` | moderatörler |

**Güvenlik.** Her yanıtta `Content-Security-Policy: default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'` ve `X-Content-Type-Options: nosniff`. Statik dosyada yol `web/` dışına çıkamaz. İstek gövdesi en fazla 30.000 bayt. `.env` hiçbir yoldan sunulmaz.

**Yapılmayacaklar.** Özel mesaj, dosya yükleme, e-posta, takip, yapay zekâ ile otomatik cevap, yeni framework, internet üzerinde yayınlama.

## 6. Turlar

### Tur 1: Omurga
1. `gh auth status` başarılıysa özel bir GitHub reposu aç ve bugünkü hâli yedekle. Değilse çalıştırılacak komutu yaz ve devam et.
2. Modüller, şema, yedekleme, demo verisi.
3. Hesap, rol, oturum.
4. Derin yanıt, düzenleme, silme, beğeni, kaydetme, profil, yan sütun, "son hareket" sıralaması.
5. Moderasyonda `publish` ve `block`. Yerel listeyi düzelt, `.env` oku.
6. Yeni `web/` klasörünü bağla. Henüz yazılmayan yollar geçerli ama boş yanıt döner: `/notifications` `[]`, `/moderation` sıfır sayılar ve boş listeler, `/live` yalnızca ping, `/lab` boş yöntemler.

Kabul: 50 derinlikte yanıt yazılır ve görünür. Başkasının yazısını düzenleme ve silme 403. "Bu yöntem berbat sonuç veriyor" geçer, "Sen aptalsın" durur. Yazı içindeki `<script>` metin olarak görünür. Eski 20 aramada yeni sıralama Kasım'dan iyi değilse test **kalır**. Mimari testi geçer.

### Tur 2: Zekâ ve canlılık
1. Harf parçası katmanı, birleştirme, öneri kuralı. Sonra anlam katmanı.
2. Canlı yayın ve bildirimler.
3. `review`, moderatör masası, itiraz, bildirme.
4. "Bu sorunumu çözdü" ve laboratuvar sayfası.

Kabul: İki ayrı tarayıcıda biri yanıt yazınca diğerinde sayfa yenilenmeden görünür. "veritabanı kilitlenmesi" yazınca SQLite sorusu önerilir, "hava durumu" yazınca öneri çıkmaz. Gemini kapalıyken arama, yazma ve canlı yayın çalışır. Bekleyen yazı listede, aramada ve profilde görünmez. Üye masayı açamaz.

### Tur 3: Kanıt ve teslim
1. 7. bölümdeki deneyler.
2. Testler: oturum, yetki, hız sınırı, yol dışına çıkma, kod bloğu güvenliği, eşzamanlı iki yazar, yayın kopması, kota aşımında yedeğe dönüş.
3. Arayüzü iki genişlikte ve iki temada baştan sona dene, ekran görüntülerini son sürümden al.
4. Rapor, sunum, Türkçe proje turu ve ZIP'i yeniden üret.

Süre veya kota yetmezse şu sırayla vazgeç: rozetler, kaydetme, anlam katmanı, bildirme düğmesi. Hesap, yeni arayüz, harf parçası katmanı ve Tur 3 vazgeçilmezdir. 17 Aralık akşamından sonra yeni özellik eklenmez.

## 7. Deneyler

**Arama.** Dört yöntem, iki sorgu kümesi, ölçü: doğru soru ilk üçte mi.
- Küme A: `checks/queries.tsv`, 8cb2114 sürümünde sabitlenen 20 arama.
- Küme B: `checks/queries_team.tsv`, sütunlar `yazan, arama, konu`. **Üç ekip üyesi sonuçları görmeden onar arama yazar.** Bu aramaları sen üretme. Dosya yoksa laboratuvarda ve raporda "bekliyor" yaz. Dosya gelince önce commit'le, sonra ölç.
- Ağırlıklar ve eşikler ölçümden önce sabitlenir, sonuç görülünce değiştirilmez.
- Gemini vektörleri bir kez alınıp `evidence/` altına kaydedilir. Deney internetsiz tekrarlanabilir.
- Bütün başarısız aramalar raporda listelenir.

**Moderasyon.** Canlı anahtarla 15 kurgusal örnek: 5 sert ama kurallara uygun eleştiri, 5 hakaret, 5 sınırda. Beklenen kararlar denemeden önce commit'lenir. Yanlışlar ve ortalama süre raporda yer alır. Örnekler kurgusal olmalı, çünkü ücretsiz katmanda gönderilen içerik Google tarafından ürün geliştirmede kullanılabiliyor.

**Önlenen tekrar.** `helped` satır sayısı forumun amacına ulaşıp ulaşmadığını gösterir. Demo verisindeki sayı gerçek kullanım gibi sunulmaz.

## 8. Rapor ve sunum

- Gözlenen sonuç sütunu yalnızca test çıktısından doldurulur. Çıktısı olmayan satır yazılmaz.
- Eskiyen ifadeler düzeltilir: derinlik sınırı, hesap olmaması, moderasyon akışı, arama ağırlıkları, Gemini'nin denenmediği.
- Dört karar, seçenek ve bedelleriyle birlikte girer.
- Kasım sürümünden bugüne değişenler tek tabloda gösterilir.
- Yazar katkılarını üyeler doğrular. Üye adına yeni katkı yazılmaz.
- Teşekkür bölümünde yapay zekâ desteği açıkça yazılır: Codex uygulama, test ve belgeleme; Claude arayüz tasarımı, arayüz kodu ve mimari inceleme.
- Sunumda en fazla 10 slayt. Demo sırası: tek kutu, hazır çözüm, derin tartışma ve harita, iki tarayıcıda canlı yanıt, moderatör masası, laboratuvar.
- Türkçe proje turu her modülü iki cümleyle ve her kararı tek cümlelik savunmayla anlatır.
