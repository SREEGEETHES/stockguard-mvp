import secrets
from fastapi import APIRouter, Depends, HTTPException, Cookie, Response
from pydantic import BaseModel
from typing import Optional
from app.config import load_config
from app.db import SessionLocal, AuditLog
from app.clock import iso_now

router = APIRouter()

# In-memory sessions
sessions = {}

class LoginReq(BaseModel):
    username: str
    password: str

@router.post("/auth/login")
def login(req: LoginReq, response: Response):
    conf = load_config()
    roles = conf.get('roles', {'admin': 'admin123', 'guard': '0000'})
    
    role = None
    if req.username == 'admin' and req.password == roles.get('admin', 'admin123'):
        role = 'admin'
    elif req.username == 'guard' and req.password == roles.get('guard', '0000'):
        role = 'guard'
        
    if not role:
        raise HTTPException(status_code=401, detail="Invalid credentials")
        
    token = secrets.token_hex(16)
    sessions[token] = role
    response.set_cookie(key="session", value=token, httponly=True)
    
    log_audit(role, "login", req.username, "Successful login")
    return {"role": role}

@router.post("/auth/logout")
def logout(response: Response, session: Optional[str] = Cookie(None)):
    if session in sessions:
        del sessions[session]
    response.delete_cookie("session")
    return {"status": "ok"}

@router.get("/auth/me")
def get_me(session: Optional[str] = Cookie(None)):
    role = sessions.get(session) if session else None
    return {"role": role}

def get_current_role(session: Optional[str] = Cookie(None)):
    role = sessions.get(session)
    if not role:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return role

def require_admin(role: str = Depends(get_current_role)):
    if role != 'admin':
        raise HTTPException(status_code=403, detail="Admin access required")
    return role

def log_audit(role: str, action: str, target: str, details: str = ""):
    db = SessionLocal()
    al = AuditLog(ts=iso_now(), role=role, action=action, target=target, details=details)
    db.add(al)
    db.commit()
    db.close()
