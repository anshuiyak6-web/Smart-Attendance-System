const $ = id => document.getElementById(id);
const video = $("video"), status = $("status"), form = $("form");
let stream, timer;
const wait = ms => new Promise(r => setTimeout(r, ms));

function frame() {
  const c = document.createElement("canvas");
  c.width = video.videoWidth; c.height = video.videoHeight;
  c.getContext("2d").drawImage(video, 0, 0);
  return c.toDataURL("image/jpeg", 0.85);
}
async function post(url, body) {
  const r = await fetch(url, { method: "POST", body: JSON.stringify(body), headers: {
    "Content-Type": "application/json", "X-CSRF-Token": document.querySelector("meta[name=csrf]").content } });
  return (await r.json()).message;
}
async function loop() {
  try { status.textContent = await post("/api/recognize", { frame: frame(), session: $("session").value }); }
  catch { status.textContent = "Recognition failed. Check the terminal."; }
  if (stream) timer = setTimeout(loop, 2000);
}
function stop() {
  clearTimeout(timer);
  if (stream) stream.getTracks().forEach(t => t.stop());
  stream = null; status.textContent = "Camera is off.";
}
$("start").onclick = async () => {
  if (stream) return;
  try { stream = await navigator.mediaDevices.getUserMedia({ video: true }); }
  catch { status.textContent = "Camera blocked. Allow access in the browser."; return; }
  video.srcObject = stream; await video.play(); status.textContent = "Camera on.";
  if (!form) loop();
};
$("stop").onclick = stop;
if (form) form.onsubmit = async e => {
  e.preventDefault();
  if (!stream) { status.textContent = "Start the camera first."; return; }
  const data = Object.fromEntries(new FormData(form)), frames = [];
  for (let i = 0; i < 5; i++) { status.textContent = `Capturing ${i + 1} of 5. Turn your head slightly.`; frames.push(frame()); await wait(700); }
  status.textContent = "Processing…";
  try { status.textContent = await post("/api/register", { ...data, frames }); }
  catch { status.textContent = "Registration failed. Check the terminal."; }
};
