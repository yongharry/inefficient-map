"""Run against a local Streamlit server: python -m tests.edge_route_animation URL OUTDIR."""
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check(page, mode, output):
    walking = mode == "walking"
    if walking:
        page.get_by_text("🚶 보행", exact=True).click()
    locations = (("출발지", "공릉역 (노원구)"), ("목적지", "돌곶이역 (성북구)")) if walking else (
        ("출발역", "강남"), ("도착역", "이대"))
    for label, value in locations:
        field = page.get_by_role("combobox", name=label, exact=True)
        field.click(timeout=120000)
        field.fill(value)
        page.get_by_role("option", name=value, exact=True).click()
    frame = page.frame_locator('iframe[title$=".station_selector"]').frame_locator("iframe")
    root = frame.locator(".leaflet-container[data-route-selection]")
    page.get_by_role("button", name="경로 찾기", exact=True).click()
    expect(root).to_have_attribute("data-rail-drawing", "complete", timeout=120000)
    page.wait_for_timeout(250)
    initial = root.evaluate("() => window.inkSamples")
    print(mode, "initial SVG lengths", initial, flush=True)
    validate(initial)
    replay = page.get_by_role("button", name="다시 보기")
    replay.click()
    expect(root).to_have_attribute("data-rail-drawing", "running")
    for name, delay in (("start", 0), ("1s", 800), ("3s", 2150)):
        page.wait_for_timeout(delay)
        page.screenshot(path=output / f"{mode}-{name}.png")
    expect(root).to_have_attribute("data-rail-drawing", "complete")
    samples = root.evaluate("() => window.inkSamples")
    print(mode, "replay SVG lengths", samples, flush=True)
    validate(samples)
    # Inspect painted paths, including an exposed section of the comparison route.
    selected = int(root.get_attribute("data-route-selection"))
    assert selected == 1
    expect(page.get_by_role("radio", name="풍경 우선 경로", exact=True)).to_be_checked()
    other = 1 - selected
    point = root.evaluate("""(el, index) => {
        const map = Object.values(window).find(value => value instanceof L.Map);
        const pane = map.getPane('routeInk' + index);
        if (!pane.querySelector('path[stroke-opacity="0.5"]')) return;
        for (const path of el.querySelectorAll('.route-hit-' + index)) {
            const p = path.getPointAtLength(path.getTotalLength()/2).matrixTransform(path.getScreenCTM());
            if (document.elementFromPoint(p.x,p.y) === path) return [p.x,p.y];
        }
    }""", other)
    assert point, "No visible comparison segment"
    box = page.frame_locator('iframe[title$=".station_selector"]').locator("iframe").bounding_box()
    page.mouse.move(box["x"] + point[0], box["y"] + point[1])
    expect(root).to_have_attribute("data-route-focus", str(other))
    page.mouse.move(2, 2)
    expect(root).to_have_attribute("data-route-focus", str(selected))
    token = root.get_attribute("data-route-animation-started")
    frame.locator(".leaflet-control-zoom-in").click()
    page.get_by_text(("최단경로", "풍경 우선 경로")[other], exact=True).filter(
        visible=True).evaluate_all("""elements => elements.find(el => el.closest('label')).click()""")
    expect(root).to_have_attribute("data-route-selection", str(other))
    expect(page.get_by_role("radio", name="최단경로", exact=True)).to_be_checked()
    expect(root).to_have_attribute("data-route-animation-started", token)
    expect(root).to_have_attribute("data-rail-drawing", "complete")
    replay.click()
    expect(root).to_have_attribute("data-rail-drawing", "running")
    replay.click()
    expect(root).to_have_attribute("data-route-replay", "3")
    page.get_by_text("경로 애니메이션", exact=True).click()
    expect(root).to_have_attribute("data-rail-drawing", "complete")
    expect(replay).to_be_disabled()


def validate(samples):
    assert samples and len(samples) >= 3, samples
    for route in range(2):
        early, middle, end = [sample[route + 1] for sample in samples[:3]]
        assert early < middle < end and end > 0, samples
        assert early < end * .18 and .12 < middle / end < .65, samples
    assert 2850 < samples[2][0] < 3600, samples


# Sample actual projected SVG lengths in both ink panes, excluding hits and outlines.
PROBE = """
window.addEventListener('message', ({data}) => {
    if (data?.type !== 'map-route-controls' || !data.controls.animate) return;
    const key = data.controls.replay;
    if (window.probeKey === key) return;
    window.probeKey = key;
    const samples = window.inkSamples = [];
    const start = performance.now();
    function sample(t) {
        if (window.probeKey !== key) return;
        const elapsed = t - start;
        if (elapsed >= [0, 1000, 3070][samples.length]) {
            const lengths = [0,1].map(i => {
                const map = Object.values(window).find(value => value instanceof L.Map);
                const pane = map.getPane('routeInk'+i);
                const lengths = [...pane.querySelectorAll('.walk-solid,.rail-track,.rail-link')]
                    .map(line => line.getTotalLength());
                return lengths.reduce((sum, length) => sum + length, 0);
            });
            samples.push([Math.round(elapsed), ...lengths.map(Math.round)]);
        }
        if (samples.length < 3) requestAnimationFrame(sample);
    }
    requestAnimationFrame(sample);
});
"""

if __name__ == "__main__":
    url, directory = sys.argv[1:3]
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        for mode in ("walking", "rail"):
            page = browser.new_page(viewport={"width": 1440, "height": 900},
                                    reduced_motion=sys.argv[3] if len(sys.argv) > 3 else None)
            page.on("pageerror", lambda error: print(error, flush=True))
            page.add_init_script(PROBE)
            page.goto(url)
            print("Edge reduced motion:", page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches"), flush=True)
            check(page, mode, output)
            page.close()
