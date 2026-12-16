# EngDesign Forum

**CEN317 · Takım 25** — Bir öğrenci “veritabanı kilitlenmesi” yazıyor. Forum daha önceki SQLite sorusunu ve işe yarayan çözümü gösteriyor. Çözüm yetmezse öğrenci yeni soru açıp tartışmayı sürdürebiliyor.

[90 saniyelik tanıtım](TANITIM.md) · [Sunum](delivery/CEN317_Takim25_Sunum.pdf) · [Rapor](delivery/CEN317_Takim25_Final.pdf) · [Kod turu ve 13 soru](PROJE_TURU.md)

![Başlık yazılırken bulunan SQLite sorusu](evidence/v2/screens/desktop-light-suggest.png)

## Hemen deneyelim

Python 3.10+ ve FTS5 ile trigram destekli SQLite yeterli. Uygulama için paket kurulumu veya API anahtarı gerekmiyor.

```bash
git clone https://github.com/MuhittinYilmazer/EngDesign25-Team.git
cd EngDesign25-Team
python3 genis_demo.py
```

Windows’ta son komut `py genis_demo.py`. [Forumu aç](http://127.0.0.1:8000). Kapatmak için Ctrl+C. Her bilgisayarda ayrı bir yerel forum açılır. Canlı yanıtları görmek için aynı bilgisayarda bir normal ve bir gizli pencere kullanın.

| Hangi demo? | Komut | Veri |
|---|---|---|
| Arkadaşlarla denemek için | `python3 genis_demo.py` | `forum.genis.db` içinde 40 soru |
| Rapordaki deneyi izlemek için | `python3 main.py` | `forum.db` içinde 24 soru |

İki sürüm de varsayılan olarak 8000 portunu kullanır. Birini durdurduktan sonra diğerini başlatın. Yeniden açınca yazdıklarınız korunur. Terminalde güncelleme için proje klasöründe `git pull --ff-only` kullanın. Sadece değişiklikleri almak için `git fetch origin` yeterli.

**Demo hesapları** · `defne` ve `selin` üye, `moderator` moderatör. Üçünün yerel demo parolası `Forum25!demo`. Bu hesapları yalnız deneme amaçlı kullanın.

## Üç dakikalık deneme

1. Defne ile **veritabanı kilitlenmesi** yazın. 7 numaralı sorudaki çözümü ve tartışma haritasını açın. **Soru sor** ekranında aynı başlığı yazarak çözümü yararlı bulduğunuzu işaretleyin.
2. İki etiketli yeni bir soru gönderin. İkinci pencerede Selin ile oy verip yanıtlayın. Defne’nin sayfasında uyarıyı açın ve **Çözüm bu** ile yanıtı işaretleyin.
3. Anahtarsız demoda “Bu yöntem berbat sonuç veriyor” ile “Sen aptalsın” örneklerini karşılaştırın. Engellenen mesaja itiraz edin. `moderator` hesabıyla **Masa** ekranını açın.
4. **Laboratuvar** içinde “kelime başlangıcı” örneğini deneyin. Hedefi kaçıran bir arama da göreceksiniz.

## İsteğe bağlı Gemini kurulumu

1. [Google AI Studio’da kişisel anahtarınızı oluşturun](https://aistudio.google.com/apikey). [Google’ın anahtar rehberi](https://ai.google.dev/gemini-api/docs/api-key) proje seçimini de anlatıyor.
2. `main.py` yanındaki [`.env.example`](.env.example) dosyasını **`.env`** adıyla kopyalayın. Var olan `.env` dosyanız varsa onu açın. Linux/macOS için `cp -n .env.example .env`, PowerShell için `Copy-Item .env.example .env` komutunu dosya yokken kullanabilirsiniz.
3. **Yalnız `.env` içinde** `GEMINI_API_KEY=` satırında eşittirin sağına kendi anahtarınızı yapıştırıp kaydedin. Sunucuyu kapatıp yeniden başlatın. Anahtarı örneğe, sohbete veya Git’e eklemeyin.
4. Kurgusal bir yorum gönderin. **Masa → Son kararlar** satırında Gemini ya da yerel yöntemi görebilirsiniz. **Laboratuvar** içinde sorgu vektörü alınabildiyse **+ Anlam** sütunu çalışır.

Anahtar açıksa soru, yanıt ve sorgu metinleri Google’a gönderilebilir. Kişisel veri girmeyin. Anahtar yoksa, kota aşılırsa veya süre dolarsa yerel kelime filtresi ve iki yerel arama katmanı çalışmaya devam eder. `.env` Git dışında, bilgisayarınızda kalır.

## Mimari

Tarayıcıdaki [`web/js/api.js`](web/js/api.js), [Python sunucusuna](forum/server.py) JSON istekleri gönderir. [Konu modülü](forum/topics.py) oturum ve sahipliği kontrol eder. [SQLite şeması](forum/schema.sql) konuyu, etiketleri ve iki FTS5 indeksini birlikte günceller. Kayıt tamamlanınca [canlı yayın](forum/live.py) ilgili tarayıcılara bildirim gönderir.

- [Arama](forum/search.py) başlığa 8, etikete 4, gövdeye 1 ağırlık verir. Harf parçaları Türkçe ekleri yakalamaya yardımcı olur. Gemini açıksa vektör sırası da eklenebilir.
- [Moderasyon](forum/moderation.py) yayımlama, engelleme veya inceleme kararı verir. İtirazı başka bir moderatör değerlendirebilir.
- [Hesaplar](forum/accounts.py) oturum, profil ve rozetleri yönetir. Bir kişi aynı soruya tek oy verir. Çözümü yalnız soruyu açan üye seçer.

## Neyi sadeleştirelim?

İlk tanıtımda soru → mevcut çözüm → canlı yanıt yolunu gösterelim. Rozetler, kaydetme, profil istatistikleri ve laboratuvarı isteyenler sonradan keşfedebilir. [Ekip için kısa anlatım ve geri bildirim soruları](TANITIM.md) hazır. Bu sürümde özellik kaldırılmadı.

## Testler ve belgeler

```bash
python3 -m unittest discover -v
python3 checks/invariants.py
python3 checks/experiment.py
```

Deney 24 soruluk sabit veriyle ve kayıtlı vektörlerle çevrimdışı çalışır. Chrome ve Playwright kuruluysa `python3 checks/verify.py --browser` ile iki tarayıcıyı, `python3 checks/capture.py --out yeni_cekimler` ile dört görünümü deneyebilirsiniz.

[Dosya dizini](DOSYALAR.md) · [Teslim ve test kayıtları](TESLIM.md) · [Mimari ve API](PLAN_V2.md) · [Sunum notları](delivery/Sunum_Notlari.md)

Bu depo paylaşım için kişisel bilgilerden arındırılmış kopyadır. Eski sürüm kimlikleri özgün deneyleri tanımlar. Raporun kişisel katkıları kesinleşmedi. Takımın bağımsız B sorguları bekliyor.
