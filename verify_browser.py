"""Optional loopback-only Playwright check with synthetic audio and no provider access."""
import os
import socket
import tempfile
import threading
import time
from unittest.mock import patch

import uvicorn
from playwright.sync_api import sync_playwright, expect


def check(browser, url, width, height):
    mobile = width < 600
    page = browser.new_page(viewport=dict(width=width, height=height),
                            is_mobile=mobile, has_touch=mobile, permissions=["microphone"])
    page.set_default_timeout(6000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda dialog: dialog.accept())

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors

    page.goto(url)
    expect(page.locator("#quick")).to_be_enabled()
    if mobile:
        page.tap("#notes")
    name = "Networks " + "x"*60 + ".txt"
    page.set_input_files("#pdf", [
        dict(name="Other.txt", mimeType="text/plain", buffer=b"Other notes. "*12),
        dict(name=name, mimeType="text/plain", buffer=b"x"*3500 + b"Each SYN consumes one sequence number. "*4)
    ])
    page.locator("#ranges input").last.fill("2")
    fits()
    page.click("#start")
    page.click("#play")
    page.click("#record")
    expect(page.locator("#recLabel")).to_have_text("Stop")
    page.wait_for_timeout(1000)
    fits()
    page.click("#record")
    expect(page.locator("#answer")).to_have_value("TCP confirms receipt")
    page.click("#grade")
    expect(page.locator("#answer")).to_have_value("")
    expect(page.locator("#first")).not_to_contain_text("SYN")
    fits()
    page.fill("#answer", "TCP confirms receipt")
    page.click("#grade")
    expect(page.locator("#second")).to_contain_text(name+" · Section 2")
    fits()
    page.get_by_text("View report", exact=False).click()
    page.click(".row summary")
    expect(page.locator(".row")).to_contain_text(name+" · Section 2")
    fits()
    page.click("#reset")
    expect(page.locator("#quick")).to_be_visible()
    page.close()
    print(f"{width}x{height} OK")


def run():
    os.environ.update(PYTHON_DOTENV_DISABLED="1", SARVAM_API_KEY="dummy", PUBLIC_DEMO="1",
                      REQUIRE_INVITE="0")
    import main
    from test_public_demo import recording

    quiz = dict(questions=[dict(question="Why send the final ACK?", source_id=2,
                                concepts=["ACK", "SYN"])])
    grade = dict(correct=3, complete=1, clear=2, terms=1, missing="Explain the connection.",
                 probe="What was received?", hint="Think of SYN plus one.",
                 english="The ACK confirms receipt of the SYN.")
    with (tempfile.TemporaryDirectory() as tmp, socket.socket() as sock,
          patch.object(main, "DB", os.path.join(tmp, "browser.db")),
          patch("sarvam.call", side_effect=AssertionError("Provider calls disabled")),
          patch("sarvam.ask", side_effect=[quiz, grade]*2) as ask,
          patch("sarvam.listen", return_value="TCP confirms receipt") as listen,
          patch("sarvam.speak", return_value=recording()) as speak, sync_playwright() as pw):
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(main.app, log_level="error"))
        worker = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            browser = pw.chromium.launch(channel="chrome", args=["--use-fake-device-for-media-stream"])
            for width, height in [(360, 800), (1440, 900)]:
                check(browser, url, width, height)
            browser.close()
            assert (ask.call_count, listen.call_count, speak.call_count) == (4, 2, 2)
        finally:
            server.should_exit = True
            worker.join(5)


if __name__ == "__main__":
    run()
