async function checkAuth() {
    let res = await fetch('/api/auth/me');
    if(res.status === 401) {
        document.body.innerHTML = `
        <div style="display:flex; justify-content:center; align-items:center; height:100vh; background:#f4f6f8;">
            <div style="background:white; padding:30px; border-radius:8px; box-shadow:0 4px 12px rgba(0,0,0,0.1); width:300px; text-align:center;">
                <h2>StockGuard Login</h2>
                <input id="l-user" type="text" placeholder="Username" style="width:100%; padding:10px; margin:10px 0; border:1px solid #ddd; border-radius:4px;"><br>
                <input id="l-pass" type="password" placeholder="Password" style="width:100%; padding:10px; margin:10px 0; border:1px solid #ddd; border-radius:4px;"><br>
                <button onclick="doLogin()" style="width:100%; padding:10px; background:#2563EB; color:white; border:none; border-radius:4px; cursor:pointer; font-weight:bold;">Login</button>
                <p id="l-err" style="color:red; font-size:12px; margin-top:10px;"></p>
            </div>
        </div>
        `;
        return false;
    }
    window.role = (await res.json()).role;
    return true;
}

async function doLogin() {
    let u = document.getElementById('l-user').value;
    let p = document.getElementById('l-pass').value;
    let res = await fetch('/api/auth/login', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({username:u, password:p})
    });
    if(res.ok) {
        location.reload();
    } else {
        document.getElementById('l-err').innerText = "Invalid credentials";
    }
}
