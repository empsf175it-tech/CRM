"""End-to-end live HTTP smoke verification for Meridian CRM."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

BASE = "http://127.0.0.1:8021"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def fetch(path, method="GET", data=None, token=None):
    headers = {}
    body = None
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    with opener.open(req, timeout=15) as resp:
        return resp.status, resp.read()


def main():
    manage_py = os.path.join(ROOT, "backend", "manage.py")
    logf = tempfile.TemporaryFile(mode="w+")
    proc = subprocess.Popen(
        [sys.executable, "-u", manage_py, "runserver", "127.0.0.1:8021", "--noreload"],
        stdout=logf,
        stderr=subprocess.STDOUT,
    )
    try:
        # Wait up to 20s for ASGI/Daphne server to bind and respond
        ready = False
        last_err = None
        for _ in range(40):
            if proc.poll() is not None:
                logf.seek(0)
                print("SERVER EXITED EARLY:\n", logf.read())
                sys.exit(1)
            try:
                code, _ = fetch("/")
                if code == 200:
                    ready = True
                    break
            except Exception as exc:
                last_err = exc
                time.sleep(0.5)
        if not ready:
            logf.seek(0)
            print("FAIL: Server did not respond in time. Last error:", repr(last_err), "\n", logf.read())
            sys.exit(1)

        # 1. Verify frontend pages & static assets
        for path in [
            "/", "/login.html", "/register.html", "/dashboard.html",
            "/assets/css/meridian.css", "/assets/js/app.js",
            "/api/docs/", "/api/schema/",
        ]:
            code, content = fetch(path)
            assert code == 200 and len(content) > 50, f"Failed {path}: {code}"
            print(f"OK {code} {path} ({len(content)} bytes)")

        # 2. Authenticate with seeded Super Admin
        code, raw = fetch(
            "/api/auth/login/",
            method="POST",
            data={"email": "admin@meridian.io", "password": "Meridian@2026!"},
        )
        assert code == 200
        auth_data = json.loads(raw.decode("utf-8"))
        token = auth_data["tokens"]["access"]
        print(f"OK LOGIN as {auth_data['user']['email']} ({auth_data['user']['company_name']})")

        # 3. Verify all core CRM REST API endpoints return live seeded data
        endpoints = [
            "/api/auth/me/",
            "/api/dashboard/?period=month",
            "/api/leads/",
            "/api/customers/",
            "/api/contacts/",
            "/api/deals/kanban/",
            "/api/deals/forecast/",
            "/api/tasks/",
            "/api/activities/",
            "/api/calendar/events/",
            "/api/calendar/meetings/",
            "/api/communications/templates/",
            "/api/communications/chat-rooms/",
            "/api/marketing/campaigns/",
            "/api/tickets/",
            "/api/tickets/kb/",
            "/api/invoices/",
            "/api/payments/",
            "/api/documents/",
            "/api/employees/performance/",
            "/api/reports/generate/?type=sales",
            "/api/automations/",
            "/api/ai/intelligence/",
            "/api/notifications/",
            "/api/search/?q=Helios",
            "/api/settings/custom-fields/",
            "/api/settings/custom-modules/",
            "/api/settings/audit-logs/",
        ]
        for ep in endpoints:
            code, body = fetch(ep, token=token)
            assert code == 200, f"Endpoint failed: {ep} ({code})"
            parsed = json.loads(body.decode("utf-8"))
            summary = list(parsed.keys())[:4] if isinstance(parsed, dict) else f"list({len(parsed)})"
            print(f"OK 200 {ep} -> {summary}")

        print("\nALL 37 LIVE END-TO-END CHECKS PASSED!")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
