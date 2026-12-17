"use strict";
const byId = (id) => document.getElementById(id);
const state = byId("state"), start = byId("start"), stop = byId("stop");
const consent = byId("consent"), video = byId("preview"), answer = byId("answer");
let enabled = false, current = null;
function sync() {
  start.disabled = !enabled || !consent.checked || !!current;
  consent.disabled = !enabled || !!current;
  stop.disabled = !current;
}
function finish(run, message = "Disconnected") {
  if (!run || current !== run) return;
  current = null;
  run.abort.abort();
  clearTimeout(run.limit);
  clearTimeout(run.connect);
  clearInterval(run.timer);
  run.tracks.forEach((t) => t.stop());
  run.pc?.close();
  video.srcObject = null;
  video.hidden = true;
  answer.textContent = "";
  consent.checked = false;
  state.textContent = message;
  sync();
}
function attach(run, stream) {
  for (const track of stream.getTracks()) {
    if (run !== current) track.stop();
    else {
      run.tracks.push(track);
      track.onended = () => finish(run);
    }
  }
  return run === current;
}
function share(run, channel) {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  let last = "";
  function sample() {
    if (current !== run || channel.readyState !== "open" || channel.bufferedAmount || video.readyState < 2) return;
    try {
      const scale = Math.min(1, 960 / video.videoWidth, 720 / video.videoHeight);
      canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
      canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const max = Math.min(240000, run.pc.sctp?.maxMessageSize || 64000);
      let image;
      for (const quality of [0.7, 0.45, 0.2]) {
        image = canvas.toDataURL("image/jpeg", quality);
        if (image.length + 512 < max) break;
      }
      if (image.length + 512 >= max) throw new Error();
      if (image === last) return;
      channel.send(JSON.stringify({ type: "conversation.item.create", item: {
        type: "message", role: "user", content: [{ type: "input_image", image_url: image }],
      }}));
      last = image;
    } catch { finish(run, "Screen sharing failed. Try a smaller window."); }
  }
  run.timer = setInterval(sample, 1000);
  sample();
}
start.onclick = async () => {
  if (start.disabled) return;
  const run = { tracks: [], abort: new AbortController() };
  current = run;
  sync();
  state.textContent = "Choose a screen, then allow microphone access";
  run.limit = setTimeout(() => finish(run, "Session ended"), 300000);
  try {
    const display = await navigator.mediaDevices.getDisplayMedia({video:true, audio:false});
    if (!attach(run, display)) return;
    video.srcObject = display;
    video.hidden = false;
    await video.play();
    if (current !== run) return;
    const mic = await navigator.mediaDevices.getUserMedia({audio:true, video:false});
    if (!attach(run, mic)) return;
    state.textContent = "Connecting…";
    run.connect = setTimeout(() => finish(run, "Connection timed out"), 30000);
    const pc = run.pc = new RTCPeerConnection();
    pc.onconnectionstatechange = () => {
      if (["closed", "disconnected", "failed"].includes(pc.connectionState)) finish(run);
    };
    pc.addTrack(mic.getAudioTracks()[0], mic);
    const dc = pc.createDataChannel("oai-events");
    dc.onclose = dc.onerror = () => finish(run);
    dc.onopen = () => {
      if (current !== run) return;
      clearTimeout(run.connect);
      state.textContent = "Live · microphone and screen shared";
      share(run, dc);
    };
    dc.onmessage = (event) => {
      if (current !== run) return;
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "error") finish(run, "Realtime error. Session closed.");
        if (msg.type === "response.created") answer.textContent = "";
        if (msg.type === "response.output_text.delta") answer.textContent += msg.delta;
      } catch { finish(run, "Invalid reply"); }
    };
    await pc.setLocalDescription(await pc.createOffer());
    const response = await fetch("/api/live", {
      method:"POST", headers:{"Content-Type":"application/sdp", "X-VYOM":"1"},
      body:pc.localDescription.sdp, signal:run.abort.signal,
    });
    if (!response.ok) throw new Error();
    await pc.setRemoteDescription({type:"answer", sdp:await response.text()});
  } catch { finish(run, "Could not start. Check permissions and API access."); }
};
stop.onclick = () => finish(current);
window.addEventListener("pagehide", () => finish(current));
window.addEventListener("keydown", (e) => { if (e.key === "Escape") finish(current); });
consent.onchange = sync;
sync();
fetch("/api/live").then((r) => r.json()).then((config) => {
  enabled = config.enabled && !!navigator.mediaDevices?.getDisplayMedia && !!window.RTCPeerConnection;
  state.textContent = enabled ? "Ready" : "Use a supported desktop browser and configure VYOM_REALTIME_KEY and operator access.";
  sync();
}).catch(() => { state.textContent = "Live guidance unavailable"; });
