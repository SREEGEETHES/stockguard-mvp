import sys
content = open("app/main.py").read()

content = content.replace(
    "from app.auth import router as auth_router, require_admin, get_current_role, log_audit",
    "from app.auth import router as auth_router, require_admin, get_current_role, log_audit\nfrom app.ws import router as ws_router"
)

content = content.replace(
    "app.include_router(auth_router)",
    "app.include_router(auth_router)\napp.include_router(ws_router)"
)

with open("app/main.py", "w") as f:
    f.write(content)
