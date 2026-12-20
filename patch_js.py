import re

with open("app/static/app.js", "r") as f:
    js = f.read()

# Add Audio Siren toggle
dashboard_siren_html = """
    <div class="card stat-card">
      <div class="stat-value" id="siren-status">Siren: OFF</div>
      <div class="stat-label">Audio Siren</div>
      <button class="btn btn-primary" style="margin-top:10px" onclick="toggleSiren()">Toggle Siren</button>
    </div>
"""

dashboard_shrinkage_html = """
    <div class="card stat-card">
      <div class="stat-value"><span class="val">${s.produced_today || 0}</span></div>
      <div class="stat-label">Produced Today</div>
    </div>
    <div class="card stat-card">
      <div class="stat-value"><span class="val">${(s.produced_today || 0) - (s.out_today || 0)}</span></div>
      <div class="stat-label">Shrinkage / Stock Diff</div>
    </div>
"""

js = js.replace(
    """<div class="stat-label">Total Out Today</div>
    </div>""",
    """<div class="stat-label">Total Out Today</div>
    </div>""" + dashboard_shrinkage_html + dashboard_siren_html
)

# Add Siren logic and websocket
ws_logic = """
let audioCtx = null;
let sirenOscillator = null;
let sirenPlaying = false;
let sirenEnabled = false;

function toggleSiren() {
  sirenEnabled = !sirenEnabled;
  document.getElementById('siren-status').innerText = 'Siren: ' + (sirenEnabled ? 'ON' : 'OFF');
}

function playSiren() {
  if (!sirenEnabled) return;
  if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  if (sirenPlaying) return;
  sirenPlaying = true;
  
  sirenOscillator = audioCtx.createOscillator();
  const gainNode = audioCtx.createGain();
  sirenOscillator.connect(gainNode);
  gainNode.connect(audioCtx.destination);
  
  sirenOscillator.type = 'square';
  sirenOscillator.frequency.setValueAtTime(400, audioCtx.currentTime);
  sirenOscillator.frequency.linearRampToValueAtTime(800, audioCtx.currentTime + 0.5);
  
  sirenOscillator.start();
  setTimeout(() => {
    sirenOscillator.stop();
    sirenPlaying = false;
  }, 2000);
}

const ws = new WebSocket(`ws://${location.host}/ws/events`);
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  if (msg.event === 'alert_triggered') {
    if (msg.data.severity === 'high') {
      playSiren();
    }
  } else if (msg.event === 'count_update') {
    fetchStatus(); // re-fetch stats
  } else if (msg.event === 'plate_detected') {
    // maybe flash UI
  }
};
"""

js = js + ws_logic

with open("app/static/app.js", "w") as f:
    f.write(js)
