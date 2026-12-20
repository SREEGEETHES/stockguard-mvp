import re

with open("app/static/app.js", "r") as f:
    js = f.read()

dashboard_siren_html = """
      <div class="card stat-card">
        <div class="stat-label">Audio Siren</div>
        <div class="stat-val" id="siren-status" style="font-size: 16px;">OFF</div>
        <div class="stat-cap" style="margin-top: 5px;"><button class="btn btn-primary" style="font-size: 10px; padding: 2px 6px;" onclick="toggleSiren()">Toggle</button></div>
      </div>
"""

dashboard_shrinkage_html = """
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
"""

# Insert after Alerts today card
target = """      <div class="card stat-card">
        <div class="stat-label">Alerts today</div>
        <div class="stat-val ${alertsVal > 0 ? 'amber' : ''}">${alertsVal}</div>
        <div class="stat-cap">${st.unreviewed_alerts || 0} unreviewed</div>
      </div>"""

js = js.replace(target, target + dashboard_shrinkage_html + dashboard_siren_html)

# Now we need to define st.produced_today and st.total_out in fetchStatus or calculate it in renderDashboard.
# Wait, let's calculate it inside renderDashboard!
calc_logic = """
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
"""

js = js.replace("const st = state.status || {};", calc_logic)

with open("app/static/app.js", "w") as f:
    f.write(js)
