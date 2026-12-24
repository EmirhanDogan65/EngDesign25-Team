> **Arşiv · 40 konuluk sürüm** — [Güncel 120 konuluk demo ve kurulum](README.md)

# Arkadaşlara 90 saniyede EngDesign Forum

“Laboratuvarda SQLite kilitlendi. Aynı sorunu geçen hafta başka birinin çözmüş olma ihtimali yüksek. Bizim forumun çıkış noktası bu. Yeni soru açmaya başlamışken eski çözümü bulalım istedik.

Şuraya **veritabanı kilitlenmesi** yazıyorum. Eski başlıkta ‘veri tabanı’ ayrı yazılmış ve ‘kilitli’ denmiş. Buna rağmen ilgili soruyu buluyoruz. Yeşil kutuda soruyu açanın kabul ettiği çözüm var. Ayrıntıyı merak edersem haritadan o yanıta gidebiliyorum.

Çözüm işime yaramadı diyelim. Yeni bir soru açıp kategori ve etiket seçiyorum. Başka biri cevap yazınca sayfayı yenilemeden haberim oluyor. Çözümü yalnız soru sahibi seçebiliyor. Sunucu bunu oturumdan kontrol ediyor.

Uygulamada üç ana parça var. JavaScript ekranı oluşturuyor, Python istekleri ve kuralları yönetiyor, SQLite içeriği ve arama indekslerini saklıyor. Gemini isteyenler için ek bir arama ve moderasyon seçeneği. Anahtarı olmayan kişi de demoyu çalıştırabiliyor.

Rapordaki 20 aramada doğru soruyu ilk üçte bulma sayısı 14’ten 19’a çıktı. Anlam katmanını ekleyince sonuç yine 19 oldu. Sizin kendi kelimelerinizle yazacağınız sorularda ne olduğunu merak ediyoruz.”

## Ekranda gösterilecek üç yer

1. [Ana sayfa](http://127.0.0.1:8000/) → **veritabanı kilitlenmesi** → [kabul edilen çözüm](http://127.0.0.1:8000/#/konu/7).
2. [Yeni soru](http://127.0.0.1:8000/#/sor) → `python` ve `sqlite` etiketleri → ikinci pencereden yanıt → ilk pencereden çözüm seçimi.
3. [Laboratuvar](http://127.0.0.1:8000/#/laboratuvar) → **kelime başlangıcı** → hedefi bulamayan örneği birlikte inceleyin. Rapordaki sayıları görmek için 24 soruluk kurulumla başlayın.

## Birlikte karar verelim

- Ana sayfaya ilk baktığınızda nereden başlayacağınız açık mı? Çok fazla seçenek varsa hangisini çıkarırdınız?
- Yan sütun, rozetler veya profil istatistikleri fazla mı? Hangisi size gerçekten yardımcı olur?
- Çözümü haritadan bulmak kolay mı? Harita hangi durumda gereksiz kalıyor?
- İleri özelliklerden hangisini sunumda göstermek yerine soru-cevaba bırakırdınız?

**Benim önerim** ilk kez anlatırken arama, çözüm ve canlı yanıta odaklanmak. Rozet, kaydetme ve profil istatistikleri ikinci planda kalabilir. Yetki, veri bütünlüğü ve moderasyon kontrolleri görünür olmasalar da korunmalı.

## Kopyalayıp paylaşılacak kısa mesaj

Arkadaşlar, forumu buradan deneyebilirsiniz → [EngDesign25-Team](https://github.com/MuhittinYilmazer/EngDesign25-Team). İndirip klasörde `python3 genis_demo.py` çalıştırın ve [yerel sayfayı açın](http://127.0.0.1:8000/). Gemini anahtarı gerekmiyor. “Veritabanı kilitlenmesi” yazıp hazır çözümü bulun. Sonra kendi sorunuzu açmayı deneyin. Özellikle ilk bakışta karışık gelen ya da çıkarılmasını istediğiniz yerleri söylerseniz sevinirim.
