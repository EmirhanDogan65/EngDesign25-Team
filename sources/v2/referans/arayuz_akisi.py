"""Arayüzün baştan sona kullanıcı akışı. Kullanım: python3 arayuz_akisi.py http://127.0.0.1:8000/

Hazır arayüz bu adımlarla, API sözleşmesini taklit eden bir sunucuda denendi.
"# örnek" yazan satırlar o sunucunun verisine bağlıdır: gerçek demo verisine göre uyarla.
Canlı yanıt adımını iki ayrı tarayıcı oturumuyla yeniden yaz.
"""
import sys
from playwright.sync_api import sync_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/"
USER, PASSWORD = "moderator", "12345678"  # örnek
TOPIC = "#/konu/7"
results = []


def check(name, passed):
    results.append(bool(passed))
    print("GEÇTİ" if passed else "KALDI", name)


def login(page):
    page.click(".top >> text=Giriş yap")
    page.fill("#login-name", USER)
    page.fill("#login-password", PASSWORD)
    page.click(".dialog .primary")
    page.wait_for_selector(".me")


def main_box(page):
    return page.locator(".thread + .composer textarea")


def publish(page, text, box=".thread + .composer"):
    page.locator(f"{box} textarea").fill(text)
    page.locator(f"{box} [type=submit]").click()


def listing(page):
    page.goto(URL)
    page.wait_for_selector(".row")
    check("ilk sayfada 12 soru", page.locator(".row").count() == 12)
    page.click(".more")
    page.wait_for_timeout(300)
    check("daha fazla göster", page.locator(".row").count() == 24)  # örnek
    page.fill(".band input", "sqlite kilitlendi")
    page.wait_for_selector(".ask-option")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    page.wait_for_selector(".question h1")
    check("tek kutudan soruya", page.inner_text(".question h1") == "SQLite veri tabanı kilitli hatası")


def discussion(page):
    page.goto(URL + TOPIC)
    page.wait_for_selector(".comment")
    score = page.locator(".vote b")
    first = int(score.inner_text())
    page.click(".vote button >> nth=0")
    page.wait_for_timeout(300)
    voted = int(score.inner_text())
    page.click(".vote button >> nth=0")
    page.wait_for_timeout(300)
    check("oy ver, aynı düğmeyle geri al", (voted, int(score.inner_text())) == (first + 1, first))

    main_box(page).fill("yarım kalan yazı")
    count = page.locator(".comment").count()
    page.locator(".comment").nth(8).locator('.act:has-text("Yanıtla")').first.click()
    publish(page, "Dokuzuncu yanıta yanıt", ".slot .composer")
    page.wait_for_timeout(1200)
    check("derin yanıta yanıt", page.locator(".comment").count() == count + 1)
    check("sayfa yenilenince taslak durur", main_box(page).input_value() == "yarım kalan yazı")

    mine = page.locator(".comment", has_text="Dokuzuncu yanıta yanıt").last
    check("kendi yanıtını beğenemez", mine.locator('[aria-label="Yanıtı beğen"]').is_disabled())
    mine.locator('.act:has-text("Sil")').click()
    page.click(".dialog .danger")
    page.wait_for_timeout(500)
    check("yanıt sil", page.locator("text=Dokuzuncu yanıta yanıt").count() == 0)

    page.locator(".line").first.click()
    check("dal kapanır", page.locator(".comment.shut").count() == 1)
    page.click(".unfold:visible")
    check("dal açılır", page.locator(".comment.shut").count() == 0)
    page.click(".solution-foot .btn")
    page.wait_for_timeout(700)
    check("çözüme git", page.locator(".comment.flash.is-solution").count() == 1)

    publish(page, "beceriksiz")  # örnek
    page.wait_for_selector(".form-note.bad")
    page.click("text=Moderatör baksın")
    page.wait_for_selector(".form-note.wait")
    check("engellenen yazıya itiraz", True)


def asking(page):
    page.goto(URL + "#/sor")
    page.fill("#title", "veritabanı kilitlenmesi")
    page.wait_for_selector(".candidate")
    page.click("text=Bu sorunumu çözdü")
    page.wait_for_selector(".solved-it")
    check("soru yazarken çözümü buldu", True)
    page.fill("#title", "Yeni deneme sorusu")
    page.click(".pick >> nth=1")
    page.fill("#content", "Deneme\n```python\nprint('<b>merhaba</b>')\n```")
    page.fill("#tags", "deneme, python")
    page.click("text=Soruyu paylaş")
    page.wait_for_selector(".question h1")
    check("soru açıldı", page.inner_text(".question h1") == "Yeni deneme sorusu")
    check("yazıdaki etiket çalışmaz", page.locator(".question .rich b").count() == 0)
    check("kendi sorusuna oy veremez", page.locator(".vote button").first.is_disabled())
    publish(page, "Çözdüm")
    page.wait_for_selector(".comment")
    page.click("text=Çözüm bu")
    page.wait_for_selector(".solution")
    check("çözüm seç", True)
    page.locator('.question .act:has-text("Sil")').click()
    page.click(".dialog .danger")
    page.wait_for_selector(".row")
    check("soru sil", page.locator("text=Yeni deneme sorusu").count() == 0)


def other_pages(page):
    page.goto(URL + "#/masa")
    page.wait_for_selector(".case")
    check("kendi yazısına karar veremez", page.locator(".own").count() >= 1)
    waiting = page.locator(".case").count()
    page.click(".case .primary >> nth=0")
    page.wait_for_timeout(800)
    check("masada karar", page.locator(".case").count() == waiting - 1)
    page.goto(URL + "#/laboratuvar")
    page.wait_for_selector(".hit")
    check("laboratuvarda doğru soru yeşil", True)
    page.goto(URL + "#/uye/selin-oz")
    page.wait_for_selector(".harvest")
    check("üye sayfası", page.locator(".line-item").count() > 0)


def visitor(page):
    page.goto(URL + TOPIC)
    page.wait_for_selector(".comment")
    page.click(".me")
    page.click("text=Çıkış yap")
    page.wait_for_selector(".top >> text=Giriş yap")
    publish(page, "ziyaretçi yazısı")
    page.wait_for_selector(".dialog")
    page.fill("#login-name", USER)
    page.fill("#login-password", PASSWORD)
    page.click(".dialog .primary")
    page.wait_for_selector(".me")
    check("giriş yapınca yazı kaybolmaz", main_box(page).input_value() == "ziyaretçi yazısı")


def layouts(browser):
    for width in (320, 390, 761, 1024, 1366, 1920):
        for scheme in ("light", "dark"):
            page = browser.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme).new_page()
            wide = []
            for path in ("#/", TOPIC, "#/sor", "#/laboratuvar"):
                page.goto("about:blank")
                page.goto(URL + path)
                page.wait_for_timeout(400)
                if page.evaluate("document.documentElement.scrollWidth") > width:
                    wide.append(path)
            check(f"taşma yok: {width} px, {scheme}", not wide)
            page.close()


with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(URL)
    page.wait_for_selector(".row")
    if page.locator(".me").count() == 0:
        login(page)
    for step in (listing, discussion, asking, other_pages, visitor):
        step(page)
    layouts(browser)
    check("tarayıcıda hata yok", not errors)
    print(f"{sum(results)} / {len(results)}")
    sys.exit(0 if all(results) else 1)
