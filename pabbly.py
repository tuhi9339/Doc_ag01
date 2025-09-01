import requests

def send_whatsapp_template(name: str, phone: str, tracking_id: str, workflow_url: str, api_token: str = ""):
    if not workflow_url:
        return (False, "PABBLY_WORKFLOW_URL not set; skipped WhatsApp send.")
    headers = {"Content-Type": "application/json"}
    if api_token:
        headers["Authorization"] = f"Bearer {api_token}"
    payload = {"name": name, "phone": phone, "tracking_id": tracking_id}
    try:
        r = requests.post(workflow_url, json=payload, headers=headers, timeout=20)
        if r.status_code in (200, 201, 202):
            return (True, "WhatsApp template trigger sent.")
        return (False, f"Pabbly response {r.status_code}: {r.text[:300]}")
    except Exception as e:
        return (False, f"Error calling Pabbly: {e}")