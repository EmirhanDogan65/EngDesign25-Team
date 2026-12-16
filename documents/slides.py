"""Build the 15-minute Turkish talk using the recorded browser views."""

from pathlib import Path
import json
from statistics import mean
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from PIL import Image

deck = Presentation()
deck.slide_width = Inches(13.333)
deck.slide_height = Inches(7.5)
ink = "122E27"
green = "086448"
accent = "E68121"
grey = "47635B"
bg = "F5F7F1"
pale = "D9EDE2"
white = "FFFFFF"
version = "V2 · Team"
ev = Path("evidence/v2")
stats = json.loads((ev / "search.json").read_text())
moderation = json.loads((ev / "moderation.json").read_text())["rows"]
notes = []


def box(x, y, w, h, color):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor.from_string(color)
    shape.line.fill.background()
    shape.shadow.inherit = False


def txt(x, y, w, h, t, sz=20, c=ink, b=False):
    f = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    f.word_wrap = True
    f.auto_size = None
    f.margin_left = f.margin_right = f.margin_top = f.margin_bottom = 0
    for i, line in enumerate(t.split("\n")):
        p = f.add_paragraph() if i else f.paragraphs[0]
        p.space_before = p.space_after = Pt(0)
        p.line_spacing = 1.03
        r = p.add_run()
        r.text = line
        r.font.name = "Lato"
        r.font.size = Pt(sz)
        r.font.bold = b
        r.font.color.rgb = RGBColor.from_string(c)


def screen(name, x, y, width):
    f = ev / "screens" / (name + ".png")
    w, h = Image.open(f).size
    box(x - 0.024, y - 0.024, width + 0.048, width * h / w + 0.048, "C3D8CD")
    slide.shapes.add_picture(str(f), Inches(x), Inches(y), width=Inches(width))


def page(section, title, seconds, note, dark=False):
    global slide
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    notes.append((seconds, title, note))
    box(0, 0, 13.333, 7.5, ink if dark else bg)
    idx = len(deck.slides)
    box(0.63, 0.45, 0.35, 0.065, accent)
    txt(1.1, 0.345, 11, 0.33, section, 13, pale if dark else green, True)
    if idx > 1:
        txt(0.61, 0.84, 12.25, 0.76, title, 32, white if dark else ink, True)
    box(0.63, 6.93, 12.05, 0.013, grey if dark else "C3D8CD")
    txt(
        0.63,
        7.035,
        11,
        0.25,
        "CEN317     /     TAKIM 25      •      ENGDESIGN FORUM      /      " + version,
        10,
        pale if dark else grey,
        True,
    )
    txt(12.28, 7.00, 0.45, 0.3, str(idx).zfill(2), 13, accent if dark else green, True)
    slide.notes_slide.notes_text_frame.text = (
        f"{seconds // 60} dk {seconds % 60} sn. " + note
    )


def feature(section, title, shot, first, body, second, body2, note, seconds=90):
    page(section, title, seconds, note)
    screen("desktop-" + shot, 0.65, 1.8, 7.43)
    for y, label, t in [(2.0, first, body), (4.40, second, body2)]:
        txt(8.52, y, 4.18, 0.52, label, 21, green, True)
        txt(8.52, y + 0.57, 4.09, 1.70, t, 17.5, ink)


page(
    "ÇUKUROVA ÜNİVERSİTESİ     /     BİLGİSAYAR MÜHENDİSLİĞİ",
    "EngDesign Forum",
    60,
    "Bir laboratuvar sorusunu örnek verin. SQLite veri tabanı kilitlendiğinde bir öğrenci aynı soruyu yeniden açmadan cevaba ulaşabilir mi? Sunuma iki ayrı oturum hazır halde başlayın. Defne normal pencerede, Moderatör gizli pencerede. İnternetsiz prova için yerel filtreyi kullanın.",
    True,
)
txt(0.61, 1.44, 8.1, 1.0, "EngDesign Forum", 48, white, True)
txt(
    0.65,
    2.79,
    7.95,
    1.84,
    "Aynı soruyu tekrar sormadan\nçözüme ulaşabilir miyiz?",
    31,
    pale,
    True,
)
box(0.65, 5.22, 0.88, 0.08, accent)
txt(
    0.65,
    5.68,
    8.7,
    0.88,
    "Takım 25   ·   CEN317 Engineering Design",
    16,
    white,
    True,
)
screen("mobile-dark-home", 9.14, 0.76, 2.73)
feature(
    "DEMO     /     01     TEK KUTU",
    "Öğrenci hatayı kendi sözcükleriyle yazıyor",
    "light-suggest",
    "“veritabanı kilitlenmesi”",
    "İlk öneri, “SQLite veri tabanı kilitli hatası” başlıklı 7 numaralı soru.",
    "Seçim öğrencide",
    "Mevcut çözümü açabilir veya aynı metinle yeni bir soru yazabilir.",
    "Ana sayfada sorguyu yavaşça yazın. Öneri çıkınca bir an durun. Birleşik ve ayrı yazılan kelimeleri, kilitli ile kilitlenmesi arasındaki farkı söyleyin. “hava durumu” ile alakasız aramada öneri gelmediğini gösterin. İlk sorguya geri dönün ve soruyu açın.",
)
feature(
    "DEMO     /     02     HAZIR ÇÖZÜM",
    "İşe yarayan yanıt, tartışmanın en üstünde",
    "light-solution",
    "Tek çözüm",
    "Sunucu soru sahibini ve yanıtın aynı konuya ait olduğunu doğrular. Yazar işareti değiştirebilir.",
    "Bir yarar beyanı",
    "Soru formunda “Bu sorunumu çözdü” seçimi üye ve soru başına bir kez sayılır.",
    "Çözümün kilidi neden açıkladığını okuyun. Soru sor ekranında aynı başlığı girip ilk adayın yanıtını gösterin. Defne ile yarar düğmesine basın. Bir tıklamanın gerçek dünyada bir tekrarı engellediğini kanıtlamadığını söyleyin.",
)
feature(
    "DEMO     /     03     TARTIŞMA HARİTASI",
    "Çözüme giden dalı haritadan izliyoruz",
    "dark-map",
    "Her yanıtın bir yeri var",
    "Üst yanıt kimliği dalı kurar. Başka konudaki yorum bu ağaca bağlanamaz.",
    "51. düzeye yanıt",
    "Derinlik için ayrı sınır yok. Bir konuda en çok 200 yanıt satırı tutuyoruz.",
    "Sağdaki haritadan bir yanıta atlayın ve yeşil çözüm yoluna dönün. Üst yanıtı silmenin alt dalı koparmadığını açıklayın. Bir kategori ve iki etiketle farklı bir soru açın. İki oturumda aynı soruya geçin.",
)
feature(
    "DEMO     /     04     İKİ OTURUM",
    "Yeni yanıt geldiğinde taslak korunuyor",
    "light-live",
    "Defne yanıt yazıyor",
    "Diğer pencerede “yanıtladı, göster” uyarısı beliriyor. Tıklayınca ilgili yanıta gidiliyor.",
    "Önce kayıt, sonra haber",
    "Sunucu yalnız kesinleşen işlemi duyurur. Tek yönlü SSE bağlantısı sekme başına bir iş parçacığı kullanır.",
    "Bir oturumda taslağı açık bırakın. Diğerinde oy verin, yönünü değiştirin ve yanıt ekleyin. Uyarıyı açınca taslağın kaldığını gösterin. Yeni sorunun sahibi aynı yanıtı çözüm seçsin. Oylar üye ve soru anahtarıyla korunur. 50 yayın bağlantısı sınırını anın.",
)
feature(
    "DEMO     /     05     MODERATÖR MASASI",
    "Engellenen üye karara itiraz edebiliyor",
    "light-desk",
    "Üye itiraz ediyor",
    "Yerel denetimde sert teknik eleştiri geçer. Kişisel hakaret engellenince yazar inceleme isteyebilir.",
    "Moderatör karar veriyor",
    "Bekleyen taslak arama ve profilde görünmez. Yazar, kararı bildirim olarak alır.",
    "Defne olarak “Bu yöntem berbat sonuç veriyor” ve ardından “Sen aptalsın” örneklerini deneyin. İkinciye itiraz edin. Moderatör olarak Masa ekranını açın, kaldırın ve üyenin bildirimine dönün. Moderatör kendi yazısına karar veremez. Bu demo yerel filtreyle çalışır. Canlı model sonuçlarını ayrıca göstereceğiz.",
    120,
)
feature(
    "DEMO     /     06     ARAMA LABORATUVARI",
    "Aynı sorguda hangi yöntem hedefi buluyor?",
    "light-lab",
    "Başlık 8, etiket 4, metin 1",
    "Başlık sorunu özetler. Etiket alanı daraltır. Uzun metinde rastlantısal eşleşme daha olasıdır.",
    "Sıralar nasıl birleşir?",
    "Her liste 1 / (60 + sıra) katkı verir. Anahtar kapalıyken iki yerel katman çalışır.",
    "“veritabanı kilitlenmesi” için ilk iki yöntemin boş, harf parçasının isabetli olduğunu gösterin. Ekranda canlı anlam sırası boş olabilir. Bir sonraki slayt kayıtlı vektörlerin çevrimdışı tekrarıdır. Ardından “kelime başlangıcı” ile kaçan örneği açın.",
)
page(
    "ÖLÇÜM     /     ARAMA",
    "Hedef soru 20 aramanın 19’unda ilk üçte",
    90,
    "Önceden belirlenmiş 20 Türkçe aramayı aynı 24 kurgusal soru üzerinde çalıştırdık. İlk üç içinde tek hedef varsa bir puan. Kasımda SQLite kilitli araması 20, 19 ve 16 numaralı konuları getirdi. Ağırlıklı sıralama 7 numarayı birinci yaptı. Harf parçaları bir sorgu daha kazandırdı. Anlam yeni isabet eklemedi. B için öğrenci sorguları bekleniyor.",
)
txt(
    0.65,
    1.78,
    10.6,
    0.52,
    "24 kurgusal soru   /   A kümesi   /   Her sorgu için önceden seçilmiş tek hedef",
    17,
    grey,
)
for i, (name, hits) in enumerate(
    zip(["Kasım", "Kelime", "+ Harf parçası", "+ Anlam"], stats["hits"])
):
    y = 2.65 + 0.79 * i
    txt(0.65, y - 0.06, 2.43, 0.5, name, 18, ink, True)
    for j in range(20):
        box(
            3.06 + j * 0.389,
            y,
            0.335,
            0.32,
            ("6D8F81" if i == 0 else green) if j < hits else "D7E2DA",
        )
    txt(11.08, y - 0.1, 1.82, 0.58, f"{hits}/20", 22, green, True)
box(0.65, 5.95, 0.09, 0.55, accent)
txt(
    0.96,
    5.98,
    11.8,
    0.6,
    "“Kelime başlangıcı” aramasında dört yöntem de 1 numaralı soruyu kaçırdı.",
    18,
    ink,
    True,
)
page(
    "ÖLÇÜM     /     MODERASYON",
    "Sınırdaki beş örnek de incelemeyi kaçırdı",
    90,
    "15 kurgusal örneği testten önce sabitledik. Sekiz geçerli Gemini yanıtının beşi beklenen kararla uydu. Yedi yerel karardan dördü uydu. Kesin servis hatası kaydedilmiyor. Alıntılanan bir hakaret engellendi, diğer dört sınır örneği yayımlandı. “En beceriksiz insan sensin” ifadesi yerel listeden geçti. İnsan incelemesine otomatik yönlendirme bu örneklerde güvenilir değildi.",
)
for i, (big, little) in enumerate(
    [
        ("9 / 15", "beklenen kararla uyum"),
        ("8 + 7", "Gemini ve yerel kararlar"),
        (
            f"{mean(r['ms'] for r in moderation) / 1000:.3f} sn".replace(".", ","),
            "ortalama karar süresi",
        ),
    ]
):
    x = 0.65 + 4.08 * i
    txt(x, 1.92, 3.95, 0.92, big, 38, green, True)
    txt(x, 2.86, 3.92, 0.50, little, 16, grey)
box(0.65, 3.59, 12, 0.016, "B4C9BF")
for i, (title, value, explain) in enumerate(
    [
        ("Sert eleştiri", "5 / 5", "Beşi de yayımlandı."),
        ("Doğrudan hakaret", "4 / 5", "Yerel filtre bir hakareti kaçırdı."),
        ("Sınırda ifade", "0 / 5", "Biri engellendi, dördü yayımlandı."),
    ]
):
    y = 3.99 + i * 0.85
    txt(0.65, y, 3.72, 0.56, title, 19, ink, True)
    txt(4.69, y, 1.34, 0.56, value, 20, green if i < 2 else "A9440B", True)
    txt(6.1, y, 6.3, 0.56, explain, 18, ink)
page(
    "SONUÇ     /     SINIRLAR",
    "Yerel arama beş ek soruyu ilk üçe taşıdı",
    90,
    "Bir öğrenci için fayda, çözüme erken ulaşmaktır. Sözcük ve harf parçası eşleşmesi bu örneklerde yeterli kazanımı sağladı. Vektörler ilk üç oranını artırmadı. Daha geniş deneme için bağımsız sorgular ve birden fazla değerlendirici gerekir. Değişiklikleri kanıtlarken 32 testi ve 4 ekran koşulunu kullanın. Burada 15 dakika tamamlanır. Beş dakika soru-cevaba geçin.",
    True,
)
for i, (h, detail) in enumerate(
    [
        (
            "Tek uygulama",
            "Python ve SQLite tek komutla açılır. İki yerel indeks aynı işlemde güncellenir.",
        ),
        (
            "32 test, dört görünüm",
            "Oturum, oy, çözüm, canlı yanıt ve itiraz akışlarını masaüstü ve telefon boyutlarında sınadık.",
        ),
        (
            "Açık kalan soru",
            "Takımın B sorguları bekliyor. Gerçek öğrencilerin kaç tekrardan vazgeçtiğini henüz bilmiyoruz.",
        ),
    ]
):
    y = 1.97 + i * 1.24
    txt(0.65, y, 4.1, 0.75, h, 22, pale, True)
    txt(4.85, y, 7.56, 1.1, detail, 18, white)
box(0.65, 5.98, 0.74, 0.07, accent)
txt(1.67, 5.77, 10.65, 0.68, "Sorularınız   /   5 dakika", 23, white, True)
assert len(notes) == 10 and sum(t[0] for t in notes) == 900
deck.core_properties.title = "EngDesign Forum · Takım 25"
deck.core_properties.author = "Team 25"
deck.core_properties.last_modified_by = "Team 25"
# Remove the stock presentation template's printer settings and thumbnail.
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree

stream = BytesIO()
deck.save(stream)
with (
    ZipFile(stream) as template,
    ZipFile(
        "delivery/CEN317_Takim25_Sunum.pptx", "w", compression=ZIP_DEFLATED
    ) as shared,
):
    for part in template.namelist():
        if part.startswith("ppt/printerSettings/") or part == "docProps/thumbnail.jpeg":
            continue
        raw = template.read(part)
        if part in (
            "[Content_Types].xml",
            "_rels/.rels",
            "ppt/_rels/presentation.xml.rels",
        ):
            root = etree.fromstring(raw)
            for node in list(root):
                if node.get("Type", "").endswith(
                    ("/thumbnail", "/printerSettings")
                ) or node.get("ContentType", "").endswith(".printerSettings"):
                    root.remove(node)
            raw = etree.tostring(
                root, encoding="UTF-8", xml_declaration=True, standalone=True
            )
        shared.writestr(part, raw)
result = ["# Takım 25 · 15 dakika sunum ve 5 dakika soru-cevap", ""]
elapsed = 0
for j, (sec, title, detail) in enumerate(notes, 1):
    start = f"{elapsed // 60:02d}.{elapsed % 60:02d}"
    elapsed += sec
    end = f"{elapsed // 60:02d}.{elapsed % 60:02d}"
    result += [f"## {start}–{end} · {j}. {title}", "", detail, ""]
Path("delivery/Sunum_Notlari.md").write_text("\n".join(result))
