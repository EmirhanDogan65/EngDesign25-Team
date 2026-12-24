"""Capture complete keyless UI flows against an isolated local server."""

import argparse
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checks.browser_launch import launch
from checks.verify import server


def login(page, username):
    page.get_by_text("Giriş yap", exact=True).first.click()
    page.fill("#login-name", username)
    page.fill("#login-password", "Forum25!demo")
    page.locator(".dialog .primary").click()
    expect(page.locator(".me")).to_be_visible()
    print(f"GEÇTİ • {username} oturumu")


def capture_mode(port, out, width, height, theme):
    mobile = width < 600
    prefix = "mobile" if mobile else "desktop"
    url = f"http://127.0.0.1:{port}/"
    with sync_playwright() as p:
        browser = launch(p)
        context = browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
            color_scheme=theme,
            locale="tr-TR",
        )
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(7000)
        page.goto(url)
        page.evaluate("theme => localStorage.setItem('theme', theme)", theme)
        page.reload()
        page.wait_for_timeout(250)

        def no_horizontal_overflow():
            assert page.evaluate(
                "document.documentElement.scrollWidth <= innerWidth"
            ), f"Yatay taşma: {width}x{height} {theme}"

        def shot(name, *, top=True):
            if top:
                page.evaluate("window.scrollTo(0, 0)")
            expect(page.locator(".toast")).to_have_count(0, timeout=10000)
            page.wait_for_timeout(180)
            no_horizontal_overflow()
            page.screenshot(
                path=str(out / f"{prefix}-{theme}-{name}.png"), animations="disabled"
            )
            print(f"GEÇTİ • {prefix}-{theme}-{name} çekimi, yatay taşma yok")

        shot("home")
        page.fill(".band input", "veritabanı kilitlenmesi")
        expect(page.locator(".ask-option").first).to_have_attribute("href", "#/konu/7")
        shot("suggest")
        page.locator(".ask-option").first.click()
        expect(page.locator(".question h1")).to_contain_text("SQLite")
        expect(page.locator(".solution").first).to_be_visible()
        shot("solution")

        fold = page.locator(".map-fold")
        if mobile and fold.count():
            fold.evaluate(
                "node => { node.open = true; node.scrollIntoView({block: 'center'}) }"
            )
            map_view = fold.locator(".map")
        else:
            page.evaluate(
                "document.querySelector('.thread').scrollIntoView(); window.scrollBy(0, -110)"
            )
            map_view = page.locator(".map-card .map")
        expect(map_view).to_be_in_viewport()
        expect(map_view).to_be_visible()
        shot("map", top=False)

        login(page, "muhittin")
        page.goto(url + "#/konu/7")
        page.wait_for_selector(".question h1")
        page.locator('[aria-label="Beğen"]').first.click()
        expect(page.locator('[aria-label="Beğen"]').first).to_have_attribute(
            "aria-pressed", "true"
        )
        print("GEÇTİ • oy verme")

        # A separate browser context has independent cookies, as two real browsers do.
        student_context = browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=1,
            color_scheme=theme,
            locale="tr-TR",
        )
        student = student_context.new_page()
        student.set_default_timeout(7000)
        student.goto(url)
        login(student, "defne")
        student.goto(url + "#/konu/7")
        student.wait_for_selector(".question h1")
        expect(page.locator(".watching")).to_contain_text("2 kişi")
        # A realistic reply; earlier captures left a test label in the desk log.
        student.locator(".thread + .composer textarea").fill(
            "Kilit hatası geçti, teşekkürler."
        )
        student.locator(".thread + .composer [type=submit]").click()
        expect(page.locator(".new-pill")).to_contain_text("Defne")
        shot("live")
        print("GEÇTİ • ikinci tarayıcıdan canlı yanıt bildirimi")

        student.locator(".thread + .composer textarea").fill("Sen aptalsın")
        student.locator(".thread + .composer [type=submit]").click()
        expect(student.locator(".form-note.bad")).to_be_visible()
        student.get_by_text("Moderatör baksın", exact=True).click()
        expect(student.locator(".form-note.wait")).to_be_visible()
        print("GEÇTİ • üye engellenen yanıtına itiraz etti")
        page.goto(url + "#/masa")
        page.wait_for_selector(".desk")
        expect(page.locator(".case")).to_contain_text("Yazarı itiraz etti")
        shot("desk")
        print("GEÇTİ • masada açık itiraz görüntülendi")
        page.locator(".case").get_by_text("Kaldır", exact=True).click()
        expect(page.locator(".case")).to_have_count(0)
        print("GEÇTİ • moderatör itirazı kaldırma kararı verdi")
        student.close()
        student_context.close()

        page.goto(url + "#/laboratuvar")
        page.wait_for_selector(".board")
        expect(page.locator(".method")).to_have_count(4)
        shot("lab")
        print("GEÇTİ • laboratuvar dört yöntemi gösterdi")

        page.goto(url + "#/sor")
        page.fill("#title", "Kod bloğu güvenli metin denemesi")
        page.locator('input[name="category"]').first.check()
        page.fill(
            "#content",
            "Kilitleme örneği.\n\n```python\nprint('<script>güvenli</script>')\n```",
        )
        page.fill("#tags", "sqlite, python")
        page.locator("#tags").press("Enter")
        shot("ask")
        page.get_by_text("Soruyu paylaş", exact=True).click()
        expect(page.locator(".question h1")).to_contain_text(
            "Kod bloğu güvenli metin denemesi"
        )
        expect(page.locator(".question script")).to_have_count(0)
        reply = page.locator(".thread + .composer textarea")
        reply.fill("Çözüm adımlarını ekledim.")
        page.locator(".thread + .composer [type=submit]").click()
        expect(page.locator(".comment").last).to_contain_text(
            "Çözüm adımlarını ekledim."
        )
        print("GEÇTİ • yeni soruya yanıt yazıldı")
        page.locator(".comment").last.get_by_text("Çözüm bu", exact=True).click()
        expect(page.locator(".solution")).to_be_visible()
        print("GEÇTİ • yanıt çözüme işaretlendi ve .solution görünür")
        if errors:
            raise AssertionError(f"Tarayıcı JS hatası: {errors}")
        no_horizontal_overflow()
        print(f"GEÇTİ • tüm akışta JS hatası yok ({prefix}-{theme})")
        browser.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="evidence/v2/screens")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for width, height, theme in (
        (1366, 900, "light"),
        (1366, 900, "dark"),
        (390, 844, "light"),
        (390, 844, "dark"),
    ):
        with server(wide_demo=True) as port:
            capture_mode(port, out, width, height, theme)
            print(f"HAZIR • {width}x{height} {theme}")


if __name__ == "__main__":
    main()
