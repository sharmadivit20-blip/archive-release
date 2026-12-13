"""Exercise the real workbench in Chromium, optionally recording a video."""
import argparse
import os
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


def check(base_url, video=None, screenshot=None):
    with sync_playwright() as playwright:
        executable = os.environ.get("CHROMIUM_EXECUTABLE")
        browser = playwright.chromium.launch(executable_path=executable)
        options = {"viewport": {"width": 1280, "height": 960}}
        if video:
            options.update(record_video_dir=video, record_video_size={"width":1280,"height":960})
        context = browser.new_context(**options)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base_url)
        if video:
            page.wait_for_timeout(1500)
        for preset, outcome in (("complete", "Approved"), ("held", "Rejected")):
            page.get_by_role("button", name=f"Load {preset} sample").click()
            if video:
                page.wait_for_timeout(1900)
            page.get_by_role("button", name="Save case").click()
            page.get_by_role("button", name="Extract evidence").click()
            if video:
                page.wait_for_timeout(1400)
            page.get_by_role("button", name="Review evidence").click()
            evidence = page.get_by_text("Distribution rights ·", exact=False)
            evidence.click()
            if video:
                page.wait_for_timeout(3000)
            if screenshot and preset == "complete":
                page.screenshot(path=screenshot, full_page=True)
            if preset == "held":
                expect(page.get_by_role("button", name="Approve case")).to_have_count(0)
            if preset == "complete":
                for criterion in ("Participant consent", "Distribution rights", "Master verification"):
                    page.get_by_role("checkbox", name=criterion).check()
            page.get_by_label("Decision note").fill("Reviewed source statements against release criteria.")
            page.get_by_role("button", name=("Approve case" if outcome == "Approved" else "Reject case")).click()
            expect(page.get_by_text("Decision recorded.")).to_be_visible()
            if video:
                page.wait_for_timeout(2500)
            page.get_by_role("button", name="New case").click()
        page.reload()
        expect(page.get_by_role("button", name="Spring recital · master export · Approved").first).to_be_visible()
        page.set_viewport_size({"width":390,"height":844})
        assert page.locator("body").evaluate("node => node.scrollWidth <= window.innerWidth")
        if errors:
            raise AssertionError(errors)
        recording = page.video
        context.close()
        if recording:
            path = Path(recording.path())
            path.rename(Path(video) / "Archive_Release_Demo.webm")
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--video")
    parser.add_argument("--screenshot")
    args = parser.parse_args()
    check(args.url, args.video, args.screenshot)
