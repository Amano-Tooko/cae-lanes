"""Check the response catalog on a local mirror of the Pages URL. No live requests."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

SITE = "https://amano-tooko.github.io/cae-lanes/"
FLAGS = ["column"] * 4 + ["explicit", "impact", "duct", "muffler", "sbh"]
OUT = Path("build/guide")
OUT.mkdir(parents=True, exist_ok=True)


def check(browser, lang, width):
    page = browser.new_page(viewport={"width": width, "height": 850})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def serve(route):
        url = route.request.url
        if url.startswith(SITE):
            name = urlsplit(url).path[len("/cae-lanes/"):] or "index.html"
            assert Path(name).name == name
            return route.fulfill(path=Path("viewer_demo") / name)
        if url != "https://api.github.com/repos/Amano-Tooko/cae-lanes":
            errors.append(url)
        route.abort()

    page.route("**/*", serve)
    page.goto(SITE + "?guide=responses&lang=" + lang)
    page.wait_for_selector("body[data-ready=beam4]")
    buttons = page.locator("#studyOptions button")
    assert buttons.count() == 9 and page.locator("#capabilities").is_visible()
    assert page.locator("#capabilities a").get_attribute("href").endswith(
        "/responses.en.md" if lang == "en" else "/responses.md")
    assert ("converged" if lang == "en" else "未严格收敛") in page.inner_text("#studyInfo")
    for i, flag in enumerate(FLAGS):
        buttons.nth(i).click()
        assert buttons.nth(i).get_attribute("aria-pressed") == "true"
        cmd = page.inner_text("#studyInfo pre")
        assert cmd.startswith("cae-lanes-response --" + flag + " ")
        assert ("--dynamics" in cmd) == (i < 4)
        assert page.evaluate("""[document.documentElement, $('modal'), $('studyInfo'),
            ...$('studyOptions').children].every(e=>e.scrollWidth<=e.clientWidth+1)"""), (lang, width, i)
    page.screenshot(path=OUT / f"{lang}-{width}.png")
    page.keyboard.press("Escape")
    page.click("#responseGuide")
    page.click("#close")
    page.click("#plateEntry")
    page.wait_for_selector("body[data-ready=plate6]")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            for width in (1536, 390, 320):
                for lang in ("zh", "en"):
                    check(browser, lang, width)
        finally:
            browser.close()
    print("GUIDE_OK 9 studies x 2 languages x 3 widths")
