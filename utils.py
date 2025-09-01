import re, random, string, os
from datetime import datetime

def normalize_phone(phone: str, for_chatflow: bool = True) -> str:
    digits = re.sub(r"\D+", "", phone or "")
    if digits.startswith("0") and len(digits) in (11,12):
        digits = digits.lstrip("0")
    if for_chatflow and (len(digits) == 10):
        digits = "91" + digits
    return digits

def gen_tracking_id() -> str:
    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    rand = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
    return f"TRK{stamp}{rand}"

def allowed_file(filename: str, allowed):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed

def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)