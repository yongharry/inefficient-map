from pathlib import Path
from playwright.sync_api import sync_playwright
import sys

def main(url):
    docs = Path(__file__).resolve().parents[1] / "docs"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width":1440,"height":1000})
        page.set_default_timeout(30000)
        page.goto(url)
        page.get_by_text("20점",exact=True).wait_for()
        page.screenshot(path=docs/"subway-ui.png")
        page.get_by_text("🚶 보행",exact=True).click()
        page.get_by_text("보행 경로 지도",exact=True).wait_for(timeout=120000)
        frame = page.frame_locator("iframe").last
        control = frame.locator(".leaflet-control-layers")
        control.hover()
        toggle = frame.get_by_text("경관 기여 구간",exact=True)
        toggle.click()
        toggle.click()
        page.locator("iframe").last.screenshot(path=docs/"walking-scenery.png")
        frame.locator("path[stroke-dasharray]").first.dispatch_event("click")
        frame.locator(".leaflet-popup-content").get_by_text("OSM 보행 구간",exact=False).first.wait_for()
        page.locator("iframe").last.screenshot(path=docs/"segment-popup.png")
        page.get_by_text("지도 클릭",exact=True).click()
        for step,msg in enumerate(("지도에서 도착지를 클릭하세요.","두 지점을 선택했습니다.")):
            el=page.frame_locator('iframe[title*="st_folium"]').locator(".leaflet-container")
            el.wait_for()
            size=el.bounding_box()
            el.click(position={"x":int(size["width"]/2)+step*32,"y":175},force=True)
            page.get_by_text(msg,exact=True).wait_for()
        page.screenshot(path=docs/"picker.png")
        page.get_by_text("마지막 지점 다시 선택",exact=True).click()
        page.get_by_text("지도에서 도착지를 클릭하세요.",exact=True).wait_for()
        page.get_by_text("선택 초기화",exact=True).click()
        page.get_by_text("지도에서 출발지를 클릭하세요.",exact=True).wait_for()
        page.get_by_text("🚇+🚶 복합 이동",exact=True).click()
        page.get_by_text("전체 예상시간",exact=True).first.wait_for()
        page.screenshot(path=docs/"mixed-ui.png")
        browser.close()

if __name__ == "__main__":
    main(sys.argv[1])
