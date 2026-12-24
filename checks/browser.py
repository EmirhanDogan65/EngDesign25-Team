"""Paketin referans/arayuz_akisi.py akışının gerçek sunucu için uyarlanmış hali."""

from playwright.sync_api import expect, sync_playwright

from checks.verify import DEMO_PASSWORD, Client, deep_chain


def run(port):
    url = f"http://127.0.0.1:{port}/"
    author = Client(port)
    author.login("defne")
    post_id, leaf = deep_chain(author)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="tr-TR")
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(4500)
        loc = page.locator
        page.goto(url)
        expect(loc(".row")).to_have_count(12)
        page.click(".more")
        expect(loc(".row")).to_have_count(24)
        page.click(".top >> text=Giriş yap")
        page.fill("#login-name", "muhittin")
        page.fill("#login-password", DEMO_PASSWORD)
        page.click(".dialog .primary")
        page.wait_for_selector(".me")
        page.fill(".band input", "SQLite kilitli")
        expect(loc(".ask-option").first).to_have_attribute("href", "#/konu/7")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(loc(".question h1")).to_have_text("SQLite veri tabanı kilitli hatası")
        expect(loc(".solution").first).to_be_visible()
        print("GEÇTİ • sayfalama, oturum, tek kutu, çözüm")
        page.goto(url + f"#/konu/{post_id}")
        expect(loc(".comment")).to_have_count(51)
        last = loc(f'[data-comment="{leaf}"]')
        expect(last).to_be_visible()
        expect(last).to_contain_text("Derinlik 50 için yanıt")
        expect(loc(".question .rich")).to_contain_text("<script>örnek</script>")
        expect(loc(".question script")).to_have_count(0)
        # Level 50 is the last level: one more reply is refused with a visible message.
        last.get_by_text("Yanıtla", exact=True).click()
        loc(".slot .composer textarea").fill("Derinlik 51 için tarayıcı yanıtı")
        loc(".slot .composer [type=submit]").click()
        expect(loc(".slot .composer .form-note")).to_contain_text("en fazla 50 düzey")
        expect(loc(".comment")).to_have_count(51)
        print("GEÇTİ • derinlik 50 görünür, 51. düzey arayüzde reddedilir, metin güvenliği")
        parent = next(
            c["parent_id"]
            for c in author.get(f"posts/{post_id}")["comments"]
            if c["id"] == leaf
        )
        author.call("DELETE", f"comments/{parent}")
        page.reload()
        expect(loc(f'[data-comment="{parent}"]')).to_contain_text("Bu yanıt silindi.")
        expect(loc(".comment")).to_have_count(51)
        expect(last).to_contain_text("Derinlik 50 için yanıt")
        print("GEÇTİ • derin bir üst yanıt silindiğinde alt yanıt hâlâ görünüyor")
        page.goto(url + "#/sor")
        page.fill("#title", "Yeni deneme sorusu")
        page.click(".pick >> nth=1")
        page.fill(
            "#content",
            "Bu yöntem berbat sonuç veriyor\n\n```python\nprint('<b>merhaba</b>')\n```",
        )
        page.fill("#tags", "ölçüm, python")
        page.click("text=Soruyu paylaş")
        expect(loc(".question h1")).to_have_text("Yeni deneme sorusu")
        expect(loc(".question .rich b")).to_have_count(0)
        expect(loc(".vote button").first).to_be_disabled()
        composer = loc(".thread + .composer")
        composer.locator("textarea").fill("Sen aptalsın")
        composer.locator("[type=submit]").click()
        expect(composer.locator(".form-note.bad")).to_be_visible()
        expect(loc(".comment")).to_have_count(0)
        composer.locator("textarea").fill("Çözdüm")
        composer.locator("[type=submit]").click()
        expect(loc(".comment")).to_have_count(1)
        page.click("text=Çözüm bu")
        expect(loc(".solution").first).to_be_visible()
        page.goto(url + "#/uye/muhittin")
        expect(loc(".harvest")).to_be_visible()
        assert not errors, errors
        print("GEÇTİ • soru açma, eleştiri, hakaret engeli, çözüm seçme ve profil")
        browser.close()


def live_flow(port):
    """Bağımsız iki Chrome örneğiyle çalışır. Akışta sayfa yenileme yoktur."""
    origin = f"http://127.0.0.1:{port}/"
    errors = []

    def enter(browser, name):
        page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="tr-TR")
        page.set_default_timeout(6000)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(origin)
        page.click(".top >> text=Giriş yap")
        page.fill("#login-name", name)
        page.fill("#login-password", DEMO_PASSWORD)
        page.click(".dialog .primary")
        page.wait_for_selector(".me")
        page.goto(origin + "#/konu/7")
        page.wait_for_selector(".question h1")
        return page

    def send(page, text):
        box = page.locator(".thread + .composer")
        box.locator("textarea").fill(text)
        box.locator("[type=submit]").click()

    with sync_playwright() as p:
        first = p.chromium.launch(channel="chrome")
        second = p.chromium.launch(channel="chrome")
        moderator = enter(first, "muhittin")
        student = enter(second, "defne")
        expect(moderator.locator(".watching")).to_contain_text("2 kişi")
        moderator.evaluate("window._tur2Test = 25")
        editor = moderator.locator(".thread + .composer textarea")
        editor.fill("Üzerinde çalıştığım taslak")
        reply = "Bağlantıyı kapatınca kilit kalktı."
        send(student, reply)
        expect(moderator.locator(".new-pill")).to_contain_text("Defne")
        moderator.locator(".new-pill").click()
        expect(moderator.locator(".comment").last).to_contain_text(reply)
        expect(editor).to_have_value("Üzerinde çalıştığım taslak")
        assert moderator.evaluate("window._tur2Test") == 25
        print("GEÇTİ • iki Chrome, katılımcılar, canlı yanıt ve korunan taslak")
        send(student, "Sen aptalsın")
        student.get_by_text("Moderatör baksın", exact=True).click()
        expect(student.locator(".form-note.wait")).to_be_visible()
        expect(moderator.locator('.top-nav [href="#/masa"]')).to_contain_text("1")
        moderator.goto(origin + "#/masa")
        case = moderator.locator(".case").filter(has_text="Sen aptalsın")
        expect(case).to_have_count(1)
        case.get_by_text("Kaldır", exact=True).click()
        expect(case).to_have_count(0)
        expect(student.locator("#notices .notice.new")).to_have_count(1)
        expect(student.locator(".thread")).not_to_contain_text("Sen aptalsın")
        student.goto(origin + "#/masa")
        expect(student.locator("main")).to_contain_text("yalnızca moderatörler")
        print("GEÇTİ • itiraz, masa, karar bildirimi ve üye yetki sınırı")
        student.goto(origin + "#/sor")
        student.fill("#title", "hava durumu")
        expect(student.locator(".similar .hint")).to_contain_text(
            "Buna benzeyen soru yok"
        )
        student.fill("#title", "veritabanı kilitlenmesi")
        expect(student.locator(".candidate").first).to_contain_text(
            "SQLite veri tabanı kilitli hatası"
        )
        student.get_by_text("Bu sorunumu çözdü", exact=True).first.click()
        expect(student.locator(".solved-it")).to_be_visible()
        student.goto(origin + "#/laboratuvar")
        expect(student.locator(".board .method")).to_have_count(4)
        expect(student.locator(".method.off")).to_have_count(1)
        expect(student.locator(".method").nth(2).locator(".hit")).to_have_count(1)
        expect(student.locator(".prevented b")).to_have_text("1")
        expect(student.locator(".bar-sets")).to_contain_text("bekliyor")
        print("GEÇTİ • öneri, ilgisiz sorgu, önlenen tekrar ve laboratuvar")
        assert not errors, errors
        first.close()
        second.close()
