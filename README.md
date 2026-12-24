# Buffer Overflow · Takım 25 · V2 · Final

**Ekip sürümü · 24 Aralık 2026**

Güncel kod için `main` dalını kullanın. [Güncel ZIP arşivini indirin](https://github.com/MuhittinYilmazer/EngDesign25-Team/archive/refs/heads/main.zip) veya `git pull --ff-only origin main` çalıştırın. `delivery/` ve `sources/` altındaki eski paketler arşivdir. Geniş demo için `python3 genis_demo.py` çalıştırın.

Proje dizininde `python3 main.py` çalıştırıp [yerel forumu aç](http://127.0.0.1:8000/). Python 3.10 ve FTS5 ile trigram destekli SQLite yeterli. Uygulama yeni paket gerektirmez. Sunucuyu Ctrl+C ile durdurabilirsin.

## Geniş demo (120 konu)

```sh
python3 genis_demo.py
```

Windows'ta `py genis_demo.py`. Beş kategoride 120 kurgusal konu, 127 yanıt ve 80 kabul edilmiş çözüm `forum.genis.db` dosyasına yüklenir (24 temel konu + `demo_ek.json` 16 + `demo_kampus.json` 80). Deneylerin ölçüldüğü 24 konuluk set `python3 main.py` ile açılır ve değişmez. İkisi aynı anda çalışacaksa farklı `PORT` ver. Ekran görüntüleri 120 konuluk geçici veritabanından alınır: `python3 checks/capture.py`.

## Demo hesapları

Eski `moderator` kullanıcı adıyla da giriş yapabilirsiniz. Aynı adlı eski bir hesap varsa kendi parolası ve yetkileri korunur. Yeni kurulumda bu ad `muhittin` hesabına yönlenir.

|Kullanıcı|Rol|Yalnız yerel demo parolası|
|---|---|---|
|muhittin|Moderatör|Forum25!demo|
|defne|Üye|Forum25!demo|
|selin|Üye|Forum25!demo|

Eski kurgusal yazarların giriş parolası yoktur. V1 veritabanı ilk çalıştırmada `forum.v1.db` olarak korunur. V2 temiz veriyle başlar. `demo.json` sırası sabittir. `demo_threads.json` beş konunun tartışmalarını değiştirir. Başka bir dosya veya port için `FORUM_DB` ve `PORT` ortam değişkenleri kullanılabilir.

## Beş adımda demo

1. Ayrı iki tarayıcıda `muhittin` ve `defne` hesaplarına gir. Aynı tarayıcıdaki sekmeler oturum çerezini paylaşır.
2. Defne olarak **Soru sor** ekranında “veritabanı kilitlenmesi” yaz. SQLite sorusunun kabul edilmiş yanıtını incele. **Bu sorunumu çözdü** düğmesi üye ve soru başına tek kayıt oluşturur. “hava durumu” için öneri beklenmez.
3. İki tarayıcıda da aynı [SQLite sorusunu](http://127.0.0.1:8000/#/konu/7) aç. Birinde yanıt yaz. Diğerinde çıkan **yanıtladı, göster** düğmesi yeni yanıta götürür. Yazılmakta olan taslak kalır.
4. Yerel filtreyle itirazı denemek için sunucuyu `GEMINI_API_KEY='' python3 main.py` ile çalıştır. Defne olarak “Sen aptalsın” yaz ve **Moderatör baksın** seçeneğine bas. Muhittin olarak **Masa** sayfasında karar ver. Kararı Defne bildirimlerinde görür.
5. **Laboratuvar** sayfasında aynı sorgunun dört yöntemle sıralamasını karşılaştır. Bir hazır sorgu seçildiğinde beklenen konu yeşil işaretlenir. Bu işaret sıralamayı etkilemez. Sonuç sayısı, önlenen tekrar sayısından bağımsızdır.

## Davranış ve sınırlar

- Soru, yanıt, düzenleme, silme, oy, beğeni, çözüm, kaydetme, profil ve rozetler Tur 1'den korunur. Bir konuda en fazla 200 yanıt satırı tutulur. Yanıt ağacı en fazla 50 düzey iner (51. düzey 422 döner).
- Sıralama aramada ilgililik, diğer listelerde son hareket ile başlar. Başlık, etiket ve metin BM25 ağırlıkları 8, 4 ve 1. Kelime önekleri ve üç harfli parçalar RRF ile birleştirilir (`k=60`). Öneri için metin yakınlığı veya anlam eşiği gerekir. Arama listesi kelime eşleşmelerini de kabul eder.
- Sunucu, anahtar tanımlıysa yazılan metinleri moderasyon ve soru vektörleri için, aramaları da anlam katmanı için Gemini'ye gönderebilir. Demo için yalnızca kurgusal içerik kullan. Anahtarı `.env` içinde veya ortamda tut. Anahtar ve veritabanı dosyaları Git dışında kalır.
- Model kapalıysa veya çağrı başarısızsa arama yerel katmanlarla, moderasyon `forum/local_filter.py` ile sürer. Yerel filtre `publish`, `block` ve belirsizlikte (alıntı, aktarım, muhatap yok) `review` döndürür. İma ve iğneleme yakalanmaz. Gemini'nin neden yanıt vermediği `moderation_log.cause` sütununda ve moderatör masası çıktısında durur (`no_key`, `timeout`, `http_error:<kod>` ...). Gemini için çağrı başına 6 sn, toplam 8 sn, 429/5xx ve ağ hatasında tek yeniden deneme. Anlam sıralaması hesaplanamıyorsa laboratuvar bu sütunu boş gösterir. Kayıtlı sonuçların eksik olduğu yönteme isabet sayısı yazılmaz. Laboratuvardaki B yuvası takımın kendi sorgularını bekliyor (`checks/queries_team.tsv` yok). Kör B kümesi ayrıca `checks/additional_search.py` ile ölçülür.
- İnceleme bekleyen taslak yayına girmez. Düzenlemelerde eski sürüm kalır. İtiraz bir defa yapılabilir. Moderatör kendi içeriğini karara bağlayamaz. Bildirimler alıcıya özeldir. Canlı akış tek sunucu sürecinde çalışır ve 50 bağlantıyla sınırlıdır.

## Doğrulama

```sh
python3 -m unittest discover -v
python3 checks/invariants.py
python3 checks/moderation_contract.py
python3 checks/report_evidence.py
python3 checks/report_search.py
python3 checks/calibrate.py
python3 checks/experiment.py
python3 checks/moderation_eval.py --skip-gemini   # anahtarla: --skip-gemini olmadan
python3 checks/additional_search.py --offline
python3 checks/verify.py --browser
python3 checks/capture.py --out /tmp/engdesign25-yeni-cekimler
```

Bu kontroller Gemini anahtarı gerektirmez. Tarayıcı testleri için `python3 -m pip install playwright` ve `python3 -m playwright install chromium` çalıştırın. Alternatif olarak `CHROMIUM_EXECUTABLE` ortam değişkenine Chromium dosyasının tam yolunu verin. Uygulamayı başlatmak için tarayıcı test araçları gerekmez.

### 24 Aralık 2026 doğrulaması

[62 test](evidence/regression/unit.log) · [Tarayıcı akışları](evidence/regression/browser.log) · [Veritabanı ve arama](evidence/regression/offline.log)

Yerel filtre doğrudan bir kişiyi hedefleyen bazı açık hakaret kalıplarını engeller. Alıntıları ve hedefi belirsiz ifadeleri incelemeye gönderir. 60 etiketli örnekte 48 karar eşleşti. Bu örnekler geliştirme sırasında görüldü. Ölçüm canlı Gemini performansını göstermez. Arama ve kalibrasyon artık aynı toplama yöntemini kullanır. `evidence/v2` önceki ölçümleri içerir.

`checks/calibrate.py` 24 kurgusal soru ve 15 ilgisiz arama için `evidence/semantic_controls.json.gz` içindeki 39 vektörü kullanır. En fazla bir yanlış öneri bırakan eşik `checks/semantic_threshold.json` içinde. `checks/experiment.py` 20 kayıtlı sorgu vektörünü aynı laboratuvar işlevine verir ve `evidence/v2/search.json` dosyasını çevrimdışı yeniden üretir. Bu tekrar normal tarayıcı oturumunu etkilemez.

[Kanıtlar ve teslim bilgisi](TESLIM.md) · [Muhittin için proje turu](PROJE_TURU.md) · [V2 planı ve sözleşme](PLAN_V2.md). Çelişen maddelerde V2 geçerli.
