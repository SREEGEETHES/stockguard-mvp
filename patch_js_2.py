import re

with open("app/static/app.js", "r") as f:
    js = f.read()

# Add Canvas to settings HTML
settings_replacement = """
    </div>
    <div class="card">
      <div class="card-header">Calibration Tool (${activeCamId})</div>
      <div style="margin-bottom: 10px;">
        <button class="btn btn-secondary" onclick="reloadSnapshot()">Reload Snapshot</button>
        <button class="btn btn-secondary" onclick="resetTamperRef()">Reset Tamper Reference</button>
      </div>
      <div style="position:relative; width:960px; height:540px;">
        <img id="calib-img" src="/api/snapshot/${activeCamId}?ts=${Date.now()}" style="position:absolute;top:0;left:0;width:960px;height:540px;" crossorigin="anonymous"/>
        <canvas id="calib-canvas" width="960" height="540" style="position:absolute;top:0;left:0;cursor:crosshair;"></canvas>
      </div>
      <p style="font-size:12px;color:#aaa">Select mode to draw (click 4 points per zone). Green: Truck, Blue: Warehouse.</p>
      <div style="margin-top:10px;">
        <button class="btn btn-secondary" onclick="setDrawMode('zone_truck')">Draw Truck Zone</button>
        <button class="btn btn-secondary" onclick="setDrawMode('zone_warehouse')">Draw Warehouse Zone</button>
        <button class="btn btn-primary" onclick="saveCalibration()">Save Calibration</button>
      </div>
    </div>
    
    <div class="card">
      <div class="card-header">Camera Advanced Settings</div>
      <div class="form-group">
        <label>Camera Role</label>
        <select id="cam-role">
            <option value="loading_bay" ${cam.camera_role === 'loading_bay' || !cam.camera_role ? 'selected' : ''}>Loading Bay</option>
            <option value="production_line" ${cam.camera_role === 'production_line' ? 'selected' : ''}>Production Line</option>
        </select>
      </div>
      <div class="form-group">
        <label>ANPR Enabled</label>
        <input type="checkbox" id="cam-anpr" ${cam.anpr_enabled ? 'checked' : ''} />
      </div>
    </div>
    
    <div class="card">
      <div class="card-header">ERP Webhooks & Maintenance</div>
      <div class="form-group">
        <label>Webhook URL</label>
        <input type="text" id="webhook-url" value="${s.webhook_url || ''}" />
      </div>
      <div class="form-group">
        <label>Webhook Secret</label>
        <input type="password" id="webhook-secret" value="${s.webhook_secret || ''}" />
      </div>
      <div class="form-group">
        <label>Daily Report Time (HH:MM)</label>
        <input type="text" id="daily-report-time" value="${s.daily_report_time || '21:00'}" />
      </div>
      <div class="form-group">
        <label>Heartbeat URL</label>
        <input type="text" id="heartbeat-url" value="${s.heartbeat_url || ''}" />
      </div>
    </div>
"""

# Find where to inject in renderSettings
js = js.replace("""<div class="card-header">Camera Counting Logic (${activeCamId})</div>""", settings_replacement + """\n<div class="card-header">Camera Counting Logic (${activeCamId})</div>""")


# Canvas drawing logic
canvas_logic = """
let drawMode = null;
let currentZone = [];
let drawnZones = { zone_truck: [], zone_warehouse: [] };

window.setDrawMode = function(mode) {
  drawMode = mode;
  currentZone = [];
  showToast('Click 4 points to draw ' + mode);
};

window.reloadSnapshot = function() {
  document.getElementById('calib-img').src = `/api/snapshot/${state.settingsSelectedCam}?ts=${Date.now()}`;
};

window.resetTamperRef = async function() {
  const res = await fetch(`/api/cameras/${state.settingsSelectedCam}/reset-tamper`, {method: 'POST', headers:{'Authorization': `Bearer ${localStorage.getItem('token')}`}});
  if(res.ok) showToast('Tamper reference reset');
};

function initCanvas() {
  const canvas = document.getElementById('calib-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  
  // load existing
  const cam = state.settings.cameras.find(c => c.id === state.settingsSelectedCam);
  if (cam) {
    drawnZones.zone_truck = cam.zone_truck || [];
    drawnZones.zone_warehouse = cam.zone_warehouse || [];
  }
  
  function render() {
    ctx.clearRect(0,0,960,540);
    
    // draw truck (green)
    if (drawnZones.zone_truck.length > 0) {
      ctx.fillStyle = 'rgba(0, 255, 0, 0.3)';
      ctx.beginPath();
      ctx.moveTo(drawnZones.zone_truck[0][0], drawnZones.zone_truck[0][1]);
      for (let p of drawnZones.zone_truck) ctx.lineTo(p[0], p[1]);
      ctx.closePath();
      ctx.fill();
    }
    // draw warehouse (blue)
    if (drawnZones.zone_warehouse.length > 0) {
      ctx.fillStyle = 'rgba(0, 0, 255, 0.3)';
      ctx.beginPath();
      ctx.moveTo(drawnZones.zone_warehouse[0][0], drawnZones.zone_warehouse[0][1]);
      for (let p of drawnZones.zone_warehouse) ctx.lineTo(p[0], p[1]);
      ctx.closePath();
      ctx.fill();
    }
    // current
    if (currentZone.length > 0) {
      ctx.fillStyle = drawMode === 'zone_truck' ? 'rgba(0,255,0,0.5)' : 'rgba(0,0,255,0.5)';
      for (let p of currentZone) {
        ctx.fillRect(p[0]-3, p[1]-3, 6, 6);
      }
    }
  }
  
  canvas.onmousedown = function(e) {
    if (!drawMode) return;
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    currentZone.push([x, y]);
    if (currentZone.length === 4) {
      drawnZones[drawMode] = currentZone;
      drawMode = null;
      currentZone = [];
    }
    render();
  };
  
  render();
}

window.saveCalibration = function() {
  const camRole = document.getElementById('cam-role').value;
  const anprEnabled = document.getElementById('cam-anpr').checked;
  
  const cams = state.settings.cameras.map(c => {
    if (c.id === state.settingsSelectedCam) {
      c.zone_truck = drawnZones.zone_truck;
      c.zone_warehouse = drawnZones.zone_warehouse;
      c.camera_role = camRole;
      c.anpr_enabled = anprEnabled;
    }
    return c;
  });
  
  state.settings.cameras = cams;
  state.settings.webhook_url = document.getElementById('webhook-url').value;
  state.settings.webhook_secret = document.getElementById('webhook-secret').value;
  state.settings.daily_report_time = document.getElementById('daily-report-time').value;
  state.settings.heartbeat_url = document.getElementById('heartbeat-url').value;
  
  saveSettingsAPI();
};

const originalSaveSettings = window.saveSettings;
window.saveSettings = function() {
  if (document.getElementById('webhook-url')) {
    state.settings.webhook_url = document.getElementById('webhook-url').value;
    state.settings.webhook_secret = document.getElementById('webhook-secret').value;
    state.settings.daily_report_time = document.getElementById('daily-report-time').value;
    state.settings.heartbeat_url = document.getElementById('heartbeat-url').value;
  }
  originalSaveSettings();
};

async function saveSettingsAPI() {
  await fetch('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${localStorage.getItem('token')}` },
    body: JSON.stringify(state.settings)
  });
  showToast('Settings saved');
}

const originalRenderSettings = renderSettings;
window.renderSettings = function() {
  originalRenderSettings();
  initCanvas();
};
"""

js = js + canvas_logic

with open("app/static/app.js", "w") as f:
    f.write(js)
