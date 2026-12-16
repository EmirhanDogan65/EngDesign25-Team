# EngDesign Forum • Takım 25

## Kapsam ve kabul

Kaynak tabanı 60a4dac. Downloads altında AGENTS.md veya proje Git geçmişi, Takım 25’e özgü görev belgesi ya da hoca geri bildirimi bulunmadı. Telegram Desktop altındaki Kasım forum.db şeması prototiple uyumlu, kodların SHA-256 değerleri eşit. Eski adları doğrulayamadığımız için veri aktarmıyoruz. Kişisel katkı için tek dayanak ara rapor s.7, final görev devri varsayılmayacak.

|Kaynak|Beklenti|Doğrulama|
|---|---|---|
|[Ölçüt](https://bmb.cu.edu.tr/storage/engineering%20design/CEN317_Engineering_desing_rubicle__turkish_final.pdf), [şablon](https://bmb.cu.edu.tr/cu/student/cen317-engineering-design)|Toplantı %5, ara %35, final ve sunum %60. PDF, kod ve görseller eklerde|Şablon, sayfa, ek ve sürüm denetimi|
|[Duyuru](https://bmb.cu.edu.tr/haber-detay/719/cen317-engineering-design-final-raporu-ve-sunumu-hk)|18.12.2026 23.59, cen317engineeringdesign@gmail.com, konu “25. Takım”. 25 Aralık üç üye, ayrı slayt 15+5 dk|Dosyaları aç, süreli demo planı. Gönderim kapsam dışı|
|Ara §3–4 + istek 1–2|Kategori, çoklu etiket, liste, detay, kesişim|İki etiketli kayıt, pozitif ve negatif filtreler|
|Ara §3.2 + 3|FTS5 başlık, gövde, etiket öneki|robo → robotik, mutex sadece gövdede eşleşir, yorumda eşleşmez. Değişiklik ve rollback testi|
|Ara §4 + 4–5|Yorum, beğen/kaldır, yerel denetim|Tarayıcı, Türkçe ret, kayıt sayısı|
|Ara §5 + 6|Tek oy, iki sayaç|Aynı PUT iki kez, yön değişimi ve silme|
|Ara §5 + 7|Aynı konu içinde kök 0, yanıt 1–2. 2’de Yanıtla gizli|Çapraz ebeveyn ve seviye 3 reddi|
|Ara §5 + 8|Yeni, beğeni veya tüm yorumlar (yanıt dahil), sorguda ilgililik|Eşit sayılar, sabit sıra, filtreli arama|
|Ara §5 + 9|Gemini ve yerel yedek|Anahtarsız, sahte timeout, bozuk cevap, kabul ve ret. Anahtar varsa canlı Türkçe iki örnek|
|Yeni 11|Yazar tek çözüm seçer, değiştirir, kaldırır|İkinci oturum, çapraz yorum, durum filtresi ve detay|
|Yeni 10|300 ms, 0–3 isteğe bağlı metin eşleşmesi|Boş, ilgisiz, SQLite ve eski yanıt yarışı|
|İstek §4–6|Temiz çevrimdışı demo, telefon ve masaüstü, savunma|Kopya, HTTP testleri, Chrome, önceden kayıtlı 20 sorgu Hit@3, Türkçe tur|

## Tasarım

- november/main.py içindeki Python standart kitaplığı ve FTS önek davranışı kalır. Tek dosyayı yamamak yerine HTTP, veri ve moderasyonu ayırmak bağımsız test sağlar, birkaç dosya ekler. SQLite ayrı sunucu kurulumunu önler, eşzamanlı yazılar sıraya girer.
- november/index.html davranış referansı. CDN ve innerHTML yerine yerel CSS ve güvenli DOM ile çevrimdışı demo, karşılığında elle durum yönetimi.
- users ve sessions, sunucuda rastgele belirteç, HttpOnly SameSite=Strict çerez. Hesap/parola kurulumunu önler, çerez kaybolursa sahiplik kurtarılamaz. İstemci yazar göndermez.
- posts → categories, users. post_tags ↔ tags. FK her bağlantıda açık. posts_fts(rowid=post id,title,tags,content) tetikleyicilerle aynı işlemde yenilenir. Elle indeks yazımına göre daha fazla yazma, doğrudan SQL güncellemelerinde de tutarlılık.
- votes PK(post_id,user_id), ±1 CHECK, 0 siler. Hazır sayaç yerine satır sayımı okumayı pahalılaştırır, sapmayı önler. comments UNIQUE(post_id,id), birleşik ebeveyn FK ve derinlik kontrolü. solutions PK(post_id) ve birleşik yorum FK. Serbest referansa göre ek anahtar, çapraz konu engeli.
- Yerel filtre önce, Gemini yalnız anahtar varsa ve yazma işleminden önce, 3 sn sınır. Servis kesintisinde yayını durdurmak yerine yerel kararı kaydet, bağlam doğruluğu azalır. moderation_log yöntem/karar/neden tutar, ham metin veya sır tutmaz.
- Kasım OR önek eşleşmesini koru. FTS5 BM25 artan, başlık 8 (sorunun amacı), etiket 4 (alan), gövde 1 (yan değinmeler). Yeniliğe göre eski yanıtlar görünür, eş anlamlılar kaçabilir. Ağırlıklar tasarım varsayımı.

## Ortak JSON sözleşmesi

Tüm yollar /api altında. Hata 400/401/403/404/422 {detail:string}. Oluşturma 201, diğer başarı 200. Sadece application/json ile yaz. Kimlikler pozitif tamsayı, zaman ISO 8601 UTC.
- GET /session çerez oluşturur → {id,name} otomatik kurgusal ad. GET /categories → [{id,name}].
- GET /posts?q=&category_id=&tag=&status=open|solved&sort=new|likes|comments|relevance&limit=20&offset=0 → {items:[Post],total}. Varsayılan boş filtreleri gönderme. q (≤160) kelimeleri OR önek, kategori/tek tam etiket/durum ile AND. Sıra açık seçim, yoksa q ile relevance, aksi new. İkincil her zaman id DESC (yeni = id DESC), limit 1–50.
- Post = {id,title,content,category_id,category_name,author_name,created_at,tags:string[],likes_count,dislikes_count,comments_count,my_vote:-1|0|1,is_owner:boolean,solution_id:number|null}. GET /posts/{id} → Post + comments:[{id,author_name,content,parent_id:number|null,depth,created_at}] (id artan, demo 200 yorum sınırı).
- POST /posts {title,content,category_id,tags} → {id}. Başlık 3–160, gövde 1–5000, en çok 5 farklı etiket (1–24 harf, sayı, _, -). POST /posts/{id}/comments {content,parent_id:null|id} → {id}, 1–2000.
- PUT /posts/{id}/vote {value:-1|0|1} ve PUT /posts/{id}/solution {comment_id:id|null} → {ok:true}, ardından detayı yenile. Her yorum seçilebilir.
- GET /suggestions?q= → [{id,title,snippet,solution_id}] düz metin. Anlamlı ≥3 karakterli terim, genel soru sözcüklerini ele, aynı arama yordamı. Arayüz geç dönen eski isteği yok sayar.

## İş bölümü ve sıra

A sözleşme, şema ve python3 main.py (127.0.0.1:8000, yeni forum.db otomatik demo). B çekirdek ve vaatler. C önce çözüm sonra öneri. D temiz kopya, deney ve ekler.
Luna sunucu main.py, db.py, schema.sql, moderation.py ve test_server.py. Luna arayüz yalnız web/ (index.html, app.js, style.css). Lider demo.json, deney, tarayıcı kabulü, rapor ve entegrasyon. demo.json = [{title,content,category_id,tags,author_name,comments:[string],solution_index:null|0-based,likes:int,dislikes:int}]. Kategoriler 1 Yazılım, 2 Veri tabanı, 3 Yapay zekâ, 4 Donanım, 5 Kampüs. İlk açılışta dosya varsa sırayla yükle. Her aşamada yalnız kendi dosyalarını commit et.
