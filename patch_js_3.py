import re

with open("app/static/app.js", "r") as f:
    js = f.read()

# Replace New dispatch modal HTML
anpr_btn_html = """
      <div class="form-group" style="margin-top:10px;">
        <button type="button" class="btn btn-secondary" onclick="autoFillPlate()">Auto-Fill Plate</button>
      </div>
"""

js = js.replace("""<div class="form-group">
        <label>Truck number</label>
        <input type="text" id="start-truck" placeholder="KA 01 AB 1234">
      </div>""", """<div class="form-group">
        <label>Truck number</label>
        <input type="text" id="start-truck" placeholder="KA 01 AB 1234">
      </div>""" + anpr_btn_html)

anpr_logic = """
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
"""

js = js + anpr_logic

with open("app/static/app.js", "w") as f:
    f.write(js)
