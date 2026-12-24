> **Arşiv · 40 konuluk sürüm** — [Güncel 120 konuluk demo ve kurulum](README.md)

# Projede ne nerede?

**İlk bakışta** [README](README.md) ile uygulamayı açın. [Tanıtım](TANITIM.md) 90 saniyelik anlatımı, kısa paylaşım mesajını ve ekip içinde tartışılabilecek sadeleştirmeleri içerir.

| Aradığım şey | Dosya |
|---|---|
| Başlatma | [24 soruluk özgün veri](main.py) · [40 soruluk geniş demo](genis_demo.py) · [boş ortam örneği](.env.example) |
| Uygulama | [Python modülleri](forum/) · [SQL şeması](forum/schema.sql) · [web istemcisi](web/) |
| Örnek içerik | [Özgün sorular](demo.json) · [tartışma dalları](demo_threads.json) · [16 yeni soru](demo_ek.json) |
| Kararlar ve API | [İlk plan](PLAN.md) · [V2 sözleşmesi](PLAN_V2.md) |
| Final raporu | [PDF](delivery/CEN317_Takim25_Final.pdf) · [düzenlenebilir DOCX](delivery/CEN317_Takim25_Final.docx) |
| 15 dakikalık sunum | [PPTX](delivery/CEN317_Takim25_Sunum.pptx) · [PDF](delivery/CEN317_Takim25_Sunum.pdf) · [zamanlı konuşma notları](delivery/Sunum_Notlari.md) |
| Savunma çalışması | [Türkçe proje turu](delivery/Takim25_Proje_Turu.pdf) · [metin ve 13 soru](PROJE_TURU.md) · [teslim kaydı](TESLIM.md) |
| Deneyler | [Sorgular](checks/queries.tsv) · [protokol](checks/protocol_v2.md) · [arama sonuçları](evidence/v2/search.json) · [moderasyon sonuçları](evidence/v2/moderation.json) |
| Kanıt ve testler | [32 ekran görüntüsü](evidence/v2/screens/) · [paylaşım kopyası testleri](evidence/team/) · [test kodu](checks/) · [sunucu testleri](test_server.py) |
| Belge üretimi | [Rapor, slayt ve rehber betikleri](documents/) |
| Prototip ve arayüz paketi | [Kasım kaynakları](november/) · [V1 ZIP](delivery/v1/) · [V2 örnek arayüzü ve referansları](sources/v2/) · [V2 paketinin temiz ZIP’i](sources/EngDesign_Forum_v2.zip) |
| Başlangıç belgeleri | [Ara rapor PDF](sources/CEN317_Interim_Report.pdf) · [DOCX](sources/CEN317_Interim_Report.docx) · [final taslağı](sources/CEN317_Takim25_Final_Raporu_Taslak.docx) · [şablonlar](sources/) |
| Çalışan paket | [Kod, ekran görüntüleri ve teslim belgeleri](delivery/EngDesign25_Team.zip) · [SHA-256](delivery/EngDesign25_Team.zip.sha256) |

Klasörün tamamını GitHub’da **Code → Download ZIP** üzerinden de indirebilirsiniz. `sources/v2/` içindeki HTML bağımsız bir önizlemedir. Gerçek sunucu güncel `web/` klasörünü kullanır.

## Sürümler ve gizlilik

Paylaşıma özel temiz bir Git geçmişi oluşturuldu. Raporun 24 soruluk deneyi ve 32 testi özgün V2 sürümünü anlatır. Geniş demo ve üç ek test bu ölçümden sonra eklendi. 40 soruluk demoda görülen sıralar bu yüzden değişebilir. Deneyi tekrar çalıştıran `checks/experiment.py` her zaman 24 soruluk temiz bir geçici veritabanı kullanır.

Üye kimlikleri ve belge üst verileri paylaşım için düzenlendi. Moderatör kullanıcı adı `moderator` oldu, ilgili ekran görüntüleri yeniden alındı. Buradaki rapor ve sunum paylaşım kopyalarıdır. Ad ve okul numarası içeren teslim asılları bu depoya eklenmedi. Aynı dosyanın birden çok indirmesi tek kopya olarak bulunur. Anahtarlar, kişisel veritabanları ve oturumlar paylaşılmaz.

## Belgeleri yeniden üretmek için

Bu adım sadece belgeleri güncelleyecek kişilere yönelik. Proje kökünden `python3 documents/report.py`, `python3 documents/slides.py` ve `python3 documents/guide.py` çalıştırılabilir. Bunun için python-docx, Pillow, python-pptx, Markdown, Playwright ve Chrome kullanıldı. Rapor ve sunumun PDF çıktıları LibreOffice ile oluşturuldu. Sunucunun bunlara ihtiyacı yok.
