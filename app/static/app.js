const app = document.getElementById('content');
let currentRoute = '#/dashboard';
let state = { 
  status: null, summary: null, dispatches: [], alerts: [], settings: null,
  selectedCam: null,
  amberTimers: {},
  prevOut: {}
};

async function fetchAPI(url, options={}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let msg = res.statusText;
    try { const data = await res.json(); msg = data.detail || msg; } catch(e){}
    showToast(msg, 'error');
    throw new Error(msg);
  }
  return res.json();
}

function showToast(msg, type='success') {
  const c = document.getElementById('toast-container');
  const t = document.createElement('div');
  t.className = `toast ${type}`;
  t.textContent = msg;
  c.appendChild(t);
  setTimeout(() => t.remove(), 4000);
}

function closeModal() {
  document.getElementById('modal-container').innerHTML = '';
}

// ---------------- UI Components ----------------

function renderDashboard() {
  const s = state.summary || {};
  
  const st = state.status || {};
  st.total_out = 0;
  st.produced_today = 0;
  if(st.cameras) {
     for(let k in st.cameras) {
        st.total_out += (st.cameras[k].out_today || 0);
        if(state.settings && state.settings.cameras) {
           let c = state.settings.cameras.find(x => x.id === k);
           if(c && c.camera_role === 'production_line') {
              st.produced_today += (st.cameras[k].out_today || 0);
              st.total_out -= (st.cameras[k].out_today || 0); // exclude production from total out
           }
        }
     }
  }

  
  const mismatchVal = s.mismatch_today || 0;
  let mismatchClass = mismatchVal === 0 ? 'green' : 'red';
  let mismatchStr = mismatchVal > 0 ? `+${mismatchVal}` : mismatchVal;

  const alertsVal = s.alerts_today || 0;
  
  const camsObj = st.cameras || {};
  const camKeys = Object.keys(camsObj);
  if (camKeys.length > 0 && !state.selectedCam) {
    state.selectedCam = camKeys[0];
  }
  const activeCam = state.selectedCam || 'cam_1';
  
  const camSt = camsObj[activeCam] || {};
  const openDisp = (st.open_dispatches && st.open_dispatches[activeCam]) ? st.open_dispatches[activeCam] : null;

  let isAmber = state.amberTimers[activeCam] || false;
  let openDispHTML = `<div class="cam-seg-text ${isAmber ? 'amber' : 'muted'}" ${isAmber ? 'style="color:#D97706"' : ''}>No open dispatch</div>`;
  if (openDisp) {
    openDispHTML = `<div class="cam-seg-text">${openDisp.truck_no}</div><div class="cam-seg-label">Invoice: ${openDisp.invoice_qty}</div>`;
  }

  let alertsHTML = '';
  if (state.alerts && state.alerts.length > 0) {
    alertsHTML = state.alerts.slice(0, 6).map(a => {
      let icon = a.type.includes('after') || a.type.includes('unplanned') ? 'red' : 'amber';
      return `
      <div class="alert-row ${!a.reviewed ? 'unreviewed' : ''}">
        <div class="alert-icon ${icon}">!</div>
        <div class="alert-content">
          <div class="alert-title">${a.message}</div>
          <div class="alert-time">${new Date(a.ts).toLocaleTimeString()} - ${a.camera_id || 'cam_1'}</div>
        </div>
        ${a.clip_file ? `<button class="play-btn" onclick="playClip('${a.clip_file}')">Play clip</button>` : ''}
      </div>`;
    }).join('');
  } else {
    alertsHTML = `<div class="empty-state">No alerts yet</div>`;
  }
  
  const dispHTML = state.dispatches.slice(0, 5).map(d => {
    let diffStr = d.diff === 0 ? '0' : (d.diff > 0 ? `+${d.diff}` : d.diff);
    let diffCls = d.diff === 0 ? 'diff-green' : 'diff-red';
    if (d.status === 'open') { diffStr = '-'; diffCls = ''; }
    
    let badge = '';
    if (d.status === 'open') badge = `<span class="badge open"><span class="pulse-dot-sm"></span>Open</span>`;
    else if (d.result === 'matched') badge = `<span class="badge matched">Matched</span>`;
    else if (d.result === 'short') badge = `<span class="badge short">Short</span>`;
    else badge = `<span class="badge excess">Excess</span>`;
    
    const camNet = (d.status === 'open' && st.open_dispatches && st.open_dispatches[d.camera_id]) ? st.open_dispatches[d.camera_id].net_count : d.net_count;
    
    return `<tr>
      <td>${new Date(d.started_at).toLocaleTimeString()}</td>
      <td>${d.truck_no}</td>
      <td>${d.camera_id || 'cam_1'}</td>
      <td>${d.invoice_qty}</td>
      <td>${camNet}</td>
      <td class="${diffCls}">${diffStr}</td>
      <td>${badge}</td>
    </tr>`;
  }).join('');
  
  let camTabs = camKeys.map(k => {
    return `<div class="tab ${k === activeCam ? 'active' : ''}" onclick="state.selectedCam='${k}'; renderDashboard()">${k} <span class="dot ${camsObj[k].camera === 'online' ? 'online' : 'offline'}" style="margin-left:4px;display:inline-block"></span></div>`;
  }).join('');

  app.innerHTML = `
    <div class="row">
      <div class="card stat-card">
        <div class="stat-label">Cartons dispatched today</div>
        <div class="stat-val">${s.dispatched_today || 0}</div>
        <div class="stat-cap">OUT minus IN on closed dispatches</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Invoice quantity today</div>
        <div class="stat-val">${s.invoice_today || 0}</div>
        <div class="stat-cap">From closed dispatches</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Mismatch today</div>
        <div class="stat-val ${mismatchClass}">${mismatchStr}</div>
        <div class="stat-cap">Camera minus invoice</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Alerts today</div>
        <div class="stat-val ${alertsVal > 0 ? 'amber' : ''}">${alertsVal}</div>
        <div class="stat-cap">${st.unreviewed_alerts || 0} unreviewed</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Production Line</div>
        <div class="stat-val">${st.produced_today || 0}</div>
        <div class="stat-cap">Produced Today</div>
      </div>
      <div class="card stat-card">
        <div class="stat-label">Shrinkage / Stock Diff</div>
        <div class="stat-val ${((st.produced_today || 0) - (st.total_out || 0)) < 0 ? 'red' : ''}">${(st.produced_today || 0) - (st.total_out || 0)}</div>
        <div class="stat-cap">Produced - Total Dispatched</div>
      </div>

      <div class="card stat-card">
        <div class="stat-label">Audio Siren</div>
        <div class="stat-val" id="siren-status" style="font-size: 16px;">OFF</div>
        <div class="stat-cap" style="margin-top: 5px;"><button class="btn btn-primary" style="font-size: 10px; padding: 2px 6px;" onclick="toggleSiren()">Toggle</button></div>
      </div>

    </div>
    <div class="row">
      <div class="card live-cam-card">
        <div class="card-header">
          <div class="tabs" style="margin:0">${camTabs}</div>
          <div class="cam-info"><div class="pulse-dot"></div><span class="live-text">LIVE</span> ${camSt.fps || 0} fps</div>
        </div>
        <div class="video-area">
          ${camSt.camera === 'online' ? `<img src="/api/stream/${activeCam}" onerror="this.style.display='none'">` : `<div class="video-offline">Camera offline - retrying</div>`}
        </div>
        <div class="cam-counter">
          <div class="cam-seg"><div class="cam-seg-label">OUT</div><div class="cam-seg-val" id="dash-out">${camSt.out_today || 0}</div></div>
          <div class="cam-seg"><div class="cam-seg-label">IN</div><div class="cam-seg-val" id="dash-in">${camSt.in_today || 0}</div></div>
          <div class="cam-seg"><div class="cam-seg-label">Open dispatch</div>${openDispHTML}</div>
        </div>
      </div>
      <div class="card recent-alerts-card">
        <div class="card-header">
          <div class="card-title">Recent alerts</div>
          <div class="view-all" onclick="window.location.hash='#/alerts'">View all</div>
        </div>
        <div>${alertsHTML}</div>
      </div>
    </div>
    <div class="row">
      <div class="card table-card">
        <div class="card-header"><div class="card-title">Today's dispatches</div></div>
        <table class="table">
          <thead><tr><th>Time</th><th>Truck</th><th>Bay</th><th>Invoice qty</th><th>Camera count</th><th>Difference</th><th>Status</th></tr></thead>
          <tbody>${dispHTML}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderDispatches() {
  
  const st = state.status || {};
  st.total_out = 0;
  st.produced_today = 0;
  if(st.cameras) {
     for(let k in st.cameras) {
        st.total_out += (st.cameras[k].out_today || 0);
        if(state.settings && state.settings.cameras) {
           let c = state.settings.cameras.find(x => x.id === k);
           if(c && c.camera_role === 'production_line') {
              st.produced_today += (st.cameras[k].out_today || 0);
              st.total_out -= (st.cameras[k].out_today || 0); // exclude production from total out
           }
        }
     }
  }

  const dispHTML = state.dispatches.map(d => {
    let diffStr = d.diff === 0 ? '0' : (d.diff > 0 ? `+${d.diff}` : d.diff);
    let diffCls = d.diff === 0 ? 'diff-green' : 'diff-red';
    if (d.status === 'open') { diffStr = '-'; diffCls = ''; }
    
    let badge = '';
    if (d.status === 'open') badge = `<span class="badge open"><span class="pulse-dot-sm"></span>Open</span>`;
    else if (d.result === 'matched') badge = `<span class="badge matched">Matched</span>`;
    else if (d.result === 'short') badge = `<span class="badge short">Short</span>`;
    else badge = `<span class="badge excess">Excess</span>`;
    
    let action = '';
    if (d.status === 'open') {
        action = `<button class="btn btn-secondary" onclick="closeDispatchModal(${d.id})">Close dispatch</button>`;
    } else {
        const hasClips = state.alerts.some(a => a.dispatch_id === d.id && a.clip_file);
        if (hasClips) {
            action = `<a href="#/alerts" onclick="state.alertTab='Mismatch'; renderAlerts()" style="color:#2563EB; font-weight:500;">View clips</a>`;
        }
    }
    
    let cameraCount = (d.status === 'open' && st.open_dispatches && st.open_dispatches[d.camera_id]) ? st.open_dispatches[d.camera_id].net_count : d.net_count;
    
    return `<tr>
      <td>${new Date(d.started_at).toLocaleTimeString()}</td>
      <td>${d.truck_no}</td>
      <td>${d.camera_id || 'cam_1'}</td>
      <td>${d.invoice_qty}</td>
      <td>${cameraCount}</td>
      <td class="${diffCls}">${diffStr}</td>
      <td>${badge}</td>
      <td>${action}</td>
    </tr>`;
  }).join('');

  app.innerHTML = `
    <div class="page-top">
      <div class="page-top-text">${state.dispatches.length} dispatches today</div>
      <div>
        ${window.role === 'admin' ? '<a href="/api/dispatches/export?format=csv" class="btn btn-secondary" style="text-decoration:none; margin-right:10px;">Download CSV Report</a>' : ''}
        <button class="btn btn-primary" onclick="newDispatchModal()">+ New dispatch</button>
      </div>
    </div>
    <div class="card table-card">
      <table class="table">
        <thead><tr><th>Time</th><th>Truck</th><th>Bay</th><th>Invoice qty</th><th>Camera count</th><th>Difference</th><th>Status</th><th>Actions</th></tr></thead>
        <tbody>${dispHTML || '<tr><td colspan="8" style="text-align:center;color:#64748B;">No dispatches</td></tr>'}</tbody>
      </table>
    </div>
  `;
}

// Global modal handlers
window.newDispatchModal = () => {
  const camsObj = state.status?.cameras || {};
  let camOpts = Object.keys(camsObj).map(k => `<option value="${k}">${k}</option>`).join('');
  document.getElementById('modal-container').innerHTML = `
    <div class="modal-overlay">
      <div class="modal">
        <h2 class="modal-title">Start dispatch</h2>
        <div class="form-group"><label class="form-label">Camera / Bay</label><select id="nd-cam" class="input">${camOpts}</select></div>
        <div class="form-group"><label class="form-label">Truck number</label><input type="text" id="nd-truck" class="input" placeholder="KA01AB1234" oninput="this.value=this.value.toUpperCase()"><div id="nd-truck-err" style="color:#DC2626;font-size:12px;margin-top:4px"></div></div>
        <div class="form-group"><label class="form-label">Invoice quantity</label><input type="number" id="nd-qty" class="input" placeholder="400"><div id="nd-qty-err" style="color:#DC2626;font-size:12px;margin-top:4px"></div></div>
        <div class="modal-footer">
          <button class="btn btn-secondary" style="width:100px;height:40px" onclick="closeModal()">Cancel</button>
          <button class="btn btn-primary" style="width:120px;height:40px" onclick="startDispatch()">Start loading</button>
        </div>
      </div>
    </div>`;
};

window.startDispatch = async () => {
  const t = document.getElementById('nd-truck').value;
  const q = parseInt(document.getElementById('nd-qty').value);
  const cam = document.getElementById('nd-cam').value;
  document.getElementById('nd-truck-err').textContent = '';
  document.getElementById('nd-qty-err').textContent = '';
  let valid = true;
  if (!t || t.trim() === '') { document.getElementById('nd-truck-err').textContent = 'Required'; valid = false; }
  if (isNaN(q) || q < 1 || q > 100000) { document.getElementById('nd-qty-err').textContent = 'Must be 1 to 100000'; valid = false; }
  if (!valid) return;
  try {
    await fetchAPI('/api/dispatches', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({truck_no: t, invoice_qty: q, camera_id: cam})});
    closeModal();
    fetchTables();
  } catch(e){}
};

window.closeDispatchModal = (id) => {
  const d = state.dispatches.find(x => x.id === id);
  
  const st = state.status || {};
  st.total_out = 0;
  st.produced_today = 0;
  if(st.cameras) {
     for(let k in st.cameras) {
        st.total_out += (st.cameras[k].out_today || 0);
        if(state.settings && state.settings.cameras) {
           let c = state.settings.cameras.find(x => x.id === k);
           if(c && c.camera_role === 'production_line') {
              st.produced_today += (st.cameras[k].out_today || 0);
              st.total_out -= (st.cameras[k].out_today || 0); // exclude production from total out
           }
        }
     }
  }

  const camNet = (st.open_dispatches && st.open_dispatches[d.camera_id]) ? st.open_dispatches[d.camera_id].net_count : 0;
  const diff = camNet - d.invoice_qty;
  let resStr = diff === 0 ? 'Matched' : (diff > 0 ? `Excess +${diff}` : `Short ${diff}`);
  let resCol = diff === 0 ? '#16A34A' : '#DC2626';
  
  document.getElementById('modal-container').innerHTML = `
    <div class="modal-overlay">
      <div class="modal">
        <h2 class="modal-title">Close dispatch for ${d.truck_no}</h2>
        <div style="background:#F8FAFC; border-radius:12px; padding:16px;">
          <div>Invoice ${d.invoice_qty}</div>
          <div>Camera counted ${camNet}</div>
          <div style="font-size:20px; font-weight:700; color:${resCol}; margin-top:8px">${resStr}</div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-secondary" style="width:100px;height:40px" onclick="closeModal()">Cancel</button>
          <button class="btn btn-primary" style="width:140px;height:40px" onclick="doCloseDispatch(${id})">Close dispatch</button>
        </div>
      </div>
    </div>`;
};

window.doCloseDispatch = async (id) => {
  try {
    await fetchAPI(`/api/dispatches/${id}/close`, { method: 'POST' });
    closeModal();
    fetchTables();
  } catch(e){}
};

window.playClip = (file) => {
  document.getElementById('modal-container').innerHTML = `
    <div class="modal-overlay" onclick="closeModal()">
      <div class="modal" style="width:800px; padding:0; overflow:hidden; background:black; position:relative" onclick="event.stopPropagation()">
        <div style="position:absolute; top:16px; right:16px; color:white; font-size:24px; cursor:pointer; z-index:10" onclick="closeModal()">✕</div>
        <video src="/clips/${file}" controls autoplay style="width:100%; display:block; aspect-ratio: 16/9;"></video>
      </div>
    </div>`;
};

window.reviewAlert = async (id, label) => {
  try {
    await fetchAPI(`/api/alerts/${id}/review`, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({label})});
    fetchTables();
  } catch(e){}
};

function renderAlerts() {
  const tabs = ['All', 'Unreviewed', 'After-hours', 'Mismatch', 'Unplanned'];
  const activeTab = state.alertTab || 'All';
  const filterCam = state.alertCam || 'All';
  
  const tabsHTML = tabs.map(t => `<div class="tab ${t === activeTab ? 'active' : ''}" onclick="state.alertTab='${t}'; renderAlerts()">${t}</div>`).join('');
  
  const camsObj = state.status?.cameras || {};
  let camFilterHTML = `<select class="input" style="width:150px; height:32px; margin-left:auto" onchange="state.alertCam=this.value; renderAlerts()">
    <option value="All">All Cameras</option>
    ${Object.keys(camsObj).map(k => `<option value="${k}" ${k===filterCam?'selected':''}>${k}</option>`).join('')}
  </select>`;
  
  let filtered = state.alerts;
  if (filterCam !== 'All') filtered = filtered.filter(a => a.camera_id === filterCam);
  if (activeTab === 'Unreviewed') filtered = filtered.filter(a => !a.reviewed);
  else if (activeTab === 'After-hours') filtered = filtered.filter(a => a.type === 'after_hours');
  else if (activeTab === 'Mismatch') filtered = filtered.filter(a => a.type === 'mismatch');
  else if (activeTab === 'Unplanned') filtered = filtered.filter(a => a.type === 'unplanned_movement');

  const listHTML = filtered.map(a => {
    let icon = a.type.includes('after') || a.type.includes('unplanned') ? 'red' : 'amber';
    return `
    <div class="alert-card">
      <div class="alert-thumb" onclick="${a.clip_file ? `playClip('${a.clip_file}')` : ''}">
        ${a.thumb_file ? `<img src="/clips/${a.thumb_file}">` : '<div style="background:#E2E8F0;width:100%;height:100%;border-radius:8px"></div>'}
        ${a.clip_file ? `<div class="alert-thumb-play">▶</div>` : ''}
      </div>
      <div class="alert-card-center">
        <div><span class="badge ${a.severity==='high'?'excess':'short'}">${a.type.replace('_', ' ')}</span> <span class="badge" style="background:#F1F5F9; color:#475569">${a.camera_id || 'cam_1'}</span></div>
        <div class="alert-title">${a.message}</div>
        <div class="alert-time">${new Date(a.ts).toLocaleTimeString()}</div>
      </div>
      <div class="alert-card-right">
        ${!a.reviewed ? `
          <button class="btn btn-secondary" onclick="reviewAlert(${a.id}, 'real')">Real</button>
          <button class="btn btn-secondary" onclick="reviewAlert(${a.id}, 'false_alarm')">False alarm</button>
        ` : `<div style="font-size:12px;color:#64748B">Reviewed - ${a.review_label.replace('_', ' ')}</div>`}
      </div>
    </div>`;
  }).join('');

  app.innerHTML = `
    <div style="display:flex; align-items:center; margin-bottom:16px;">
      <div class="tabs" style="margin-bottom:0">${tabsHTML}</div>
      ${camFilterHTML}
    </div>
    <div>${listHTML || '<div class="empty-state">No alerts</div>'}</div>
  `;
}

window.saveSettings = async () => {
  const camId = document.getElementById('set-cam-select').value;
  const s = state.settings;
  const targetCam = s.cameras.find(c => c.id === camId);
  if (targetCam) {
    targetCam.source = document.getElementById('set-cam-src').value;
    targetCam.enabled = document.getElementById('set-cam-en').checked;
    targetCam.out_side = document.getElementById('set-out-side').textContent;
    targetCam.counting_line = {
      x1: parseInt(document.getElementById('set-lx1').value),
      y1: parseInt(document.getElementById('set-ly1').value),
      x2: parseInt(document.getElementById('set-lx2').value),
      y2: parseInt(document.getElementById('set-ly2').value)
    };
    try {
        let rz = document.getElementById('set-rz').value;
        targetCam.restricted_zone = rz ? JSON.parse(rz) : [];
        let zw = document.getElementById('set-zw').value;
        targetCam.zone_warehouse = zw ? JSON.parse(zw) : null;
        let zt = document.getElementById('set-zt').value;
        targetCam.zone_truck = zt ? JSON.parse(zt) : null;
    } catch(e) {
        showToast('Invalid JSON for zones', 'error');
        return;
    }
  }

  const payload = {
    after_hours: {
      start: document.getElementById('set-ah-start').value,
      end: document.getElementById('set-ah-end').value
    },
    confidence: parseFloat(document.getElementById('set-conf').value),
    telegram: {
      bot_token: document.getElementById('set-tg-bot').value,
      chat_id: document.getElementById('set-tg-chat').value
    },
    demo_clock: {
      enabled: document.getElementById('set-demo-en').checked,
      time: document.getElementById('set-demo-time').value
    },
    mismatch_tolerance: parseInt(document.getElementById('set-tol').value),
    cameras: s.cameras
  };
  try {
    await fetchAPI('/api/settings', { method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
    showToast('Settings saved');
    fetchTables();
  } catch(e){}
};

window.testTelegram = async () => {
  try {
    const res = await fetchAPI('/api/telegram/test', {method: 'POST'});
    if (res.error) showToast(res.error, 'error');
    else showToast('Test sent');
  } catch(e){}
};

window.changeSettingsCam = (camId) => {
  state.settingsSelectedCam = camId;
  renderSettings();
};

function renderSettings() {
  const s = state.settings || {};
  const ah = s.after_hours || {start: '21:00', end: '06:00'};
  const tg = s.telegram || {bot_token: '', chat_id: ''};
  const dc = s.demo_clock || {enabled: false, time: '22:30'};

  const cams = s.cameras || [];
  if (!state.settingsSelectedCam && cams.length > 0) state.settingsSelectedCam = cams[0].id;
  const activeCamId = state.settingsSelectedCam || 'cam_1';
  const cam = cams.find(c => c.id === activeCamId) || { id: activeCamId, source: '', enabled: true, counting_line: {x1: 120, y1: 420, x2: 1160, y2: 420}, out_side: 'positive' };
  const cl = cam.counting_line;

  const missingTg = !tg.bot_token || !tg.chat_id;

  const camOpts = cams.map(c => `<option value="${c.id}" ${c.id === activeCamId ? 'selected' : ''}>${c.id} - ${c.name}</option>`).join('');

  app.innerHTML = `
    <div class="settings-grid">
      <div class="settings-col">
        <div class="settings-card">
          <div class="settings-card-title">Camera Configuration</div>
          <select id="set-cam-select" class="input" style="margin-bottom:12px" onchange="changeSettingsCam(this.value)">${camOpts}</select>
          <div class="form-group"><label class="form-label">Source RTSP/Video</label><input class="input" type="text" id="set-cam-src" value="${cam.source}"></div>
          <div class="form-group"><label style="display:flex;align-items:center;gap:8px"><input type="checkbox" id="set-cam-en" ${cam.enabled ? 'checked' : ''}> Enabled</label></div>
          
          <div class="settings-card-title" style="margin-top:16px">Counting line</div>
          <div style="position:relative; width:100%; aspect-ratio:16/9; background:black; margin-bottom:12px; border-radius:8px; overflow:hidden">
            <img src="/api/snapshot/${activeCamId}" style="width:100%; height:100%; object-fit:contain; pointer-events:none; position:absolute">
            <svg id="set-svg-line" viewBox="0 0 1280 720" style="position:absolute; width:100%; height:100%; pointer-events:none">
              <line id="set-line-overlay" x1="${cl.x1}" y1="${cl.y1}" x2="${cl.x2}" y2="${cl.y2}" stroke="#16A34A" stroke-width="4" />
            </svg>
          </div>
          <div class="row" style="margin:0">
            <div class="form-group" style="flex:1"><label class="form-label">x1</label><input class="input" type="number" id="set-lx1" value="${cl.x1}" oninput="updateLinePreview()"></div>
            <div class="form-group" style="flex:1"><label class="form-label">y1</label><input class="input" type="number" id="set-ly1" value="${cl.y1}" oninput="updateLinePreview()"></div>
            <div class="form-group" style="flex:1"><label class="form-label">x2</label><input class="input" type="number" id="set-lx2" value="${cl.x2}" oninput="updateLinePreview()"></div>
            <div class="form-group" style="flex:1"><label class="form-label">y2</label><input class="input" type="number" id="set-ly2" value="${cl.y2}" oninput="updateLinePreview()"></div>
          </div>
          <div style="margin-top:12px;">
             <button class="btn btn-secondary" onclick="swapLineDirection()">Swap direction</button>
             <span style="font-size:12px; color:#64748B; margin-left:8px;">Current OUT side: <span id="set-out-side">${cam.out_side || 'positive'}</span></span>
          </div>
          <div class="form-group" style="margin-top:12px"><label class="form-label">Warehouse Zone (JSON [[x,y],...])</label><input class="input" type="text" id="set-zw" value="${cam.zone_warehouse ? JSON.stringify(cam.zone_warehouse) : ''}"></div>
          <div class="form-group"><label class="form-label">Truck Zone (JSON [[x,y],...])</label><input class="input" type="text" id="set-zt" value="${cam.zone_truck ? JSON.stringify(cam.zone_truck) : ''}"></div>
          <div class="form-group"><label class="form-label">Restricted Zone (JSON [[x,y],...])</label><input class="input" type="text" id="set-rz" value="${JSON.stringify(cam.restricted_zone || [])}"></div>
          <button class="btn btn-secondary" style="width:100%; margin-top:8px" onclick="resetTamperRef('${activeCamId}')">Reset Tamper Reference</button>
        </div>
      </div>
      <div class="settings-col">
        <div class="settings-card">
          <div class="settings-card-title">After-hours window</div>
          <div class="row" style="margin:0"><div class="form-group" style="flex:1"><label class="form-label">Start</label><input class="input" type="time" id="set-ah-start" value="${ah.start}"></div><div class="form-group" style="flex:1"><label class="form-label">End</label><input class="input" type="time" id="set-ah-end" value="${ah.end}"></div></div>
        </div>
        <div class="settings-card">
          <div class="settings-card-title">Detection</div>
          <div class="form-group"><label class="form-label">Confidence</label><input class="input" type="number" step="0.05" min="0.2" max="0.8" id="set-conf" value="${s.confidence || 0.4}"></div>
        </div>
        <div class="settings-card">
          <div class="settings-card-title">Telegram</div>
          ${missingTg ? '<div style="background:#FEF3C7; color:#92400E; padding:8px 12px; border-radius:4px; font-size:13px; margin-bottom:12px;">Telegram token and chat ID are missing.</div>' : ''}
          <div class="form-group"><label class="form-label">Bot token</label><input class="input" type="password" id="set-tg-bot" value="${tg.bot_token}"></div>
          <div class="form-group"><label class="form-label">Chat ID</label><input class="input" type="text" id="set-tg-chat" value="${tg.chat_id}"></div>
          <button class="btn btn-secondary" onclick="testTelegram()">Send test message</button>
        </div>
        <div class="settings-card">
          <div class="settings-card-title">Demo clock</div>
          <div class="form-group"><label style="display:flex;align-items:center;gap:8px"><input type="checkbox" id="set-demo-en" ${dc.enabled ? 'checked' : ''}> Simulate time</label></div>
          <div class="form-group"><label class="form-label">Time</label><input class="input" type="time" id="set-demo-time" value="${dc.time}"></div>
          <div style="font-size:12px;color:#64748B">Use this to demo the after-hours alert during the day</div>
        </div>
        <div class="settings-card">
          <div class="settings-card-title">Reconciliation</div>
          <div class="form-group"><label class="form-label">Mismatch tolerance</label><input class="input" type="number" id="set-tol" value="${s.mismatch_tolerance || 0}"></div>
        </div>
        <div class="settings-card">
          <div class="settings-card-title">System & Logs</div>
          <button class="btn btn-secondary" onclick="viewAuditLogs()">View Audit Logs</button>
          <button class="btn btn-secondary" style="margin-top:10px" onclick="doLogout()">Logout</button>
        </div>
      </div>
    </div>
    <button class="btn btn-primary fixed-save-btn" onclick="saveSettings()">Save settings</button>
  `;
}

window.resetTamperRef = async function(camId) {
    try {
        await fetchAPI(`/api/cameras/${camId}/reset-reference`, { method: 'POST' });
        showToast("Tamper reference reset");
    } catch(e) {}
};

window.viewAuditLogs = async function() {
    try {
        let logs = await fetchAPI('/api/audit-logs');
        let rows = logs.map(l => `<tr><td>${l.ts}</td><td>${l.role}</td><td>${l.action}</td><td>${l.target}</td><td>${l.details}</td></tr>`).join('');
        document.getElementById('modal-container').innerHTML = `
        <div class="modal-overlay" onclick="closeModal()">
            <div class="modal-content" style="max-width:800px; width:100%" onclick="event.stopPropagation()">
                <div class="modal-title">Audit Logs</div>
                <div style="max-height:400px; overflow:auto;">
                    <table class="table" style="font-size:13px;">
                        <thead><tr><th>Time</th><th>Role</th><th>Action</th><th>Target</th><th>Details</th></tr></thead>
                        <tbody>${rows}</tbody>
                    </table>
                </div>
                <div style="margin-top:20px;text-align:right">
                    <button class="btn btn-secondary" onclick="closeModal()">Close</button>
                </div>
            </div>
        </div>`;
    } catch(e) {}
};

window.doLogout = async function() {
    await fetch('/api/auth/logout', {method:'POST'});
    location.reload();
};

window.updateLinePreview = function() {
  const x1 = document.getElementById('set-lx1').value;
  const y1 = document.getElementById('set-ly1').value;
  const x2 = document.getElementById('set-lx2').value;
  const y2 = document.getElementById('set-ly2').value;
  const line = document.getElementById('set-line-overlay');
  if (line) {
    line.setAttribute('x1', x1);
    line.setAttribute('y1', y1);
    line.setAttribute('x2', x2);
    line.setAttribute('y2', y2);
  }
};

window.swapLineDirection = function() {
  const el = document.getElementById('set-out-side');
  if (el) {
    const newVal = el.textContent === 'positive' ? 'negative' : 'positive';
    el.textContent = newVal;
  }
};

function updateShell() {
  document.querySelectorAll('.nav a').forEach(a => a.classList.remove('active'));
  document.getElementById(`nav-${currentRoute.substring(2)}`)?.classList.add('active');
  document.getElementById('page-title').textContent = currentRoute.substring(2).charAt(0).toUpperCase() + currentRoute.substring(3);
  
  if (window.role === 'guard') {
      const na = document.getElementById('nav-alerts'); if(na) na.parentElement.style.display = 'none';
      const ns = document.getElementById('nav-settings'); if(ns) ns.parentElement.style.display = 'none';
  }
  
  if (state.status) {
    document.getElementById('top-clock').textContent = state.status.now.split('T')[1];
    
    if (state.status.demo_clock_active) {
      document.getElementById('demo-pill').style.display = 'flex';
      const timeStr = state.status.now.split('T')[1].substring(0, 5);
      document.getElementById('demo-pill').textContent = 'Demo clock ' + timeStr;
    } else {
      document.getElementById('demo-pill').style.display = 'none';
    }
    
    const sp = document.getElementById('shift-pill');
    if (state.status.after_hours_active) {
      sp.className = 'pill after-hours-on';
      sp.textContent = 'After-hours monitoring ON';
    } else {
      sp.className = 'pill after-hours-off';
      sp.textContent = 'Shift hours';
    }
    
    // Overall camera status for sidebar
    const camsObj = state.status.cameras || {};
    const anyOnline = Object.values(camsObj).some(c => c.camera === 'online');
    const anyRtsp = Object.values(camsObj).some(c => c.source === 'rtsp');
    const cd = document.getElementById('cam-dot');
    const ct = document.getElementById('cam-text');
    if (anyOnline) {
      cd.className = 'dot online';
      ct.textContent = 'System online';
    } else {
      cd.className = 'dot offline';
      ct.textContent = 'System offline';
    }
    document.getElementById('cam-mode').textContent = anyRtsp ? 'Live RTSP mode' : 'Demo video mode';
    
    const ub = document.getElementById('unreviewed-badge');
    if (state.status.unreviewed_alerts > 0) {
      ub.style.display = 'flex';
      ub.textContent = state.status.unreviewed_alerts;
    } else {
      ub.style.display = 'none';
    }
  }
}

function render() {
  updateShell();
  if (currentRoute === '#/dashboard') renderDashboard();
  else if (currentRoute === '#/dispatches') renderDispatches();
  else if (currentRoute === '#/alerts') renderAlerts();
  else if (currentRoute === '#/settings') renderSettings();
}

async function fetchStatus() {
  try {
    const st = await fetchAPI('/api/status');
    const camsObj = st.cameras || {};
    for (const camId in camsObj) {
        const out_curr = camsObj[camId].out_today || 0;
        const out_prev = state.prevOut[camId] || 0;
        const open_d = (st.open_dispatches && st.open_dispatches[camId]) ? st.open_dispatches[camId] : null;
        if (out_curr > out_prev && !open_d) {
            state.amberTimers[camId] = true;
            setTimeout(() => { state.amberTimers[camId] = false; render(); }, 3000);
        }
        state.prevOut[camId] = out_curr;
    }
    state.status = st;
    render();
  } catch(e) {}
}

async function fetchTables() {
  try {
    if (currentRoute === '#/dashboard') state.summary = await fetchAPI('/api/summary/today');
    if (['#/dashboard', '#/dispatches'].includes(currentRoute)) state.dispatches = await fetchAPI('/api/dispatches');
    if (['#/dashboard', '#/alerts'].includes(currentRoute)) state.alerts = await fetchAPI('/api/alerts');
    if (currentRoute === '#/settings' && !state.settings) state.settings = await fetchAPI('/api/settings');
    render();
  } catch(e) {}
}

window.addEventListener('hashchange', () => {
  currentRoute = window.location.hash || '#/dashboard';
  state.settings = null;
  fetchTables();
});
window.location.hash = window.location.hash || '#/dashboard';

// Polling intervals
setInterval(fetchStatus, 1000);
setInterval(fetchTables, 3000);
fetchTables();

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

window.autoFillPlate = async function() {
  const cam = document.getElementById('start-cam').value;
  try {
    const res = await fetch(`/api/cameras/${cam}/detected-plate`);
    const data = await res.json();
    if (data.plate) {
      document.getElementById('start-truck').value = data.plate;
      showToast('Plate auto-filled: ' + data.plate);
    } else {
      showToast('No plate detected recently', 'error');
    }
  } catch (e) {
    showToast('Failed to fetch plate', 'error');
  }
};
