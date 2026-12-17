"""Run local media fixtures. No microphone, desktop capture or paid requests."""

import os
import shutil

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=shutil.which("chromium"),
        chromium_sandbox=os.getenv("VYOM_TEST_UNSANDBOXED") != "1",
    )
    page = b.new_page(viewport={"width": 375, "height": 850})
    page.route(
        "**/api/live",
        lambda route: (
            route.fulfill(json={"enabled": True})
            if route.request.method == "GET"
            else route.fulfill(body="v=0")
        ),
    )
    page.add_init_script("""
    window.sent = [];
    window.tracks = [];
    const canvas = document.createElement("canvas");
    canvas.width = 300;
    canvas.height = 150;
    const ctx = canvas.getContext('2d');
    setInterval(() => ctx.fillRect(0, 0, 300, 150), 50);
    navigator.mediaDevices.getDisplayMedia = async () => {
      const stream = canvas.captureStream(10);
      tracks.push(...stream.getTracks());
      return stream;
    };
    navigator.mediaDevices.getUserMedia = async () => {
      const stream = new AudioContext().createMediaStreamDestination().stream;
      tracks.push(...stream.getTracks());
      return stream;
    };
    window.RTCPeerConnection = class {
      addTrack(track) { if (track.kind !== "audio") throw Error(); }
      createDataChannel() {
        return this.channel = {readyState:"open", send: msg => { sent.push(JSON.parse(msg)); document.body.dataset.frame = "sent"; }};
      }
      async createOffer() { return {sdp:"v=0"}; }
      async setLocalDescription(offer) { this.localDescription = offer; }
      async setRemoteDescription() {
        this.channel.onopen();
        this.channel.onmessage({data:JSON.stringify({type:"response.output_text.delta",delta:"Demo reply"})});
      }
      close() { window.closedPeer = true; }
    };
    """)
    url = os.getenv("VYOM_TEST_URL", "http://127.0.0.1:8765")
    page.goto(url + "/live.html")
    page.get_by_text("Ready", exact=True).wait_for(timeout=5000)
    assert page.locator("#start").is_disabled()
    assert page.evaluate("tracks.length === 0")
    page.check("#consent")
    page.click("#start")
    page.locator("body[data-frame=sent]").wait_for(timeout=5000)
    assert page.evaluate(
        "sent[0].item.content[0].image_url.startsWith('data:image/jpeg')"
    )
    assert page.inner_text("#answer") == "Demo reply"
    page.keyboard.press("Escape")
    assert page.evaluate(
        "closedPeer && tracks.length === 2 && tracks.every(t => t.readyState === 'ended')"
    )
    assert not page.is_checked("#consent")
    assert page.evaluate("document.documentElement.scrollWidth <= 375")
    b.close()
