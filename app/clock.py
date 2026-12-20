from datetime import datetime, timedelta
from app.config import load_config
import time

_demo_start_real = None
_demo_start_sim = None

def reset_clock():
    global _demo_start_real, _demo_start_sim
    _demo_start_real = None
    _demo_start_sim = None

def now():
    global _demo_start_real, _demo_start_sim
    conf = load_config()
    demo = conf.get('demo_clock', {})
    if demo.get('enabled'):
        if _demo_start_real is None:
            _demo_start_real = time.time()
            time_str = demo.get('time', '22:30')
            h, m = map(int, time_str.split(':'))
            today = datetime.now()
            _demo_start_sim = today.replace(hour=h, minute=m, second=0, microsecond=0)
        
        elapsed = time.time() - _demo_start_real
        return _demo_start_sim + timedelta(seconds=elapsed)
    else:
        _demo_start_real = None
        _demo_start_sim = None
        return datetime.now()

def iso_now():
    return now().isoformat(timespec='seconds')
