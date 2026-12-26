#!/usr/bin/env python3
"""
Lockwave Help Desk - ticket simulator
Runs on the Proxmox host. Every few hours it picks a random Lockwave employee,
creates a realistic problem on DC01 (over WinRM, as the least-privilege svc-helpdesk
account), buzzes Yahya's phone through ntfy until he taps "On my way", shows the
ticket on the home lab dashboard, and checks Active Directory every 30 seconds
until the ticket is really fixed.
"""
import json, os, random, secrets, threading, time, urllib.request
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
import winrm

# ---------- settings ----------
NTFY_URL   = os.environ.get("NTFY_URL", "https://ntfy.sh/CHANGE-ME-private-topic")
DC_URL     = "http://10.10.10.10:5985/wsman"
SVC_USER   = "LOCKWAVE\\svc-helpdesk"
SVC_PASS   = open(os.environ.get("SVC_PASS_FILE", "/etc/lockwave/svc-helpdesk.pass")).read().strip()  # chmod 600, never in git
STATE      = "/var/lib/lockwave/tickets.json"
PORT       = 8088
HOST_IP    = os.environ.get("HOST_IP", "192.168.1.10")
SELF_URL   = f"http://{HOST_IP}:8088"
DC_CONSOLE = f"https://{HOST_IP}:8006/#v1:0:=qemu%2F101:4:8::::8::"
BASE_OU    = "OU=Employees,OU=Lockwave,DC=lockwave,DC=local"
WORK_HOURS = (10, 22)          # tickets only arrive 10 AM - 10 PM
GAP_MIN    = (90, 240)         # minutes between tickets
MAX_OPEN   = 2
BUZZ_EVERY = 120               # seconds between reminder buzzes until acknowledged
BUZZ_MAX   = 15
DASHBOARD_URL = os.environ.get("DASHBOARD_URL", "http://homarr.lan:7575/boards/homelab")

lock = threading.Lock()

# ---------- helpers ----------
def ps(script):
    s = winrm.Session(DC_URL, auth=(SVC_USER, SVC_PASS), transport="ntlm")
    r = s.run_ps("$ProgressPreference='SilentlyContinue'; Import-Module ActiveDirectory; " + script)
    return r.status_code, r.std_out.decode(errors="ignore").strip()

def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {"tickets": [], "next_at": None, "stats": {"solved": 0, "total_minutes": 0}}

def save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    json.dump(st, open(tmp, "w"), indent=2)
    os.replace(tmp, STATE)

def ntfy(title, body, priority="default", tags="", actions=None):
    headers = {"Title": title.encode("utf-8"), "Priority": priority, "Tags": tags}
    if actions:
        headers["Actions"] = actions
    req = urllib.request.Request(NTFY_URL, data=body.encode("utf-8"), headers=headers, method="POST")
    try:
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        print("ntfy failed:", e)

def employees():
    code, out = ps(f"Get-ADUser -Filter * -SearchBase '{BASE_OU}' -Properties Department,Title | "
                   "Where-Object {$_.SamAccountName -ne 'yqamar'} | "
                   "Select-Object SamAccountName,Name,Department,Title | ConvertTo-Json -Compress")
    data = json.loads(out)
    return data if isinstance(data, list) else [data]

NEW_HIRES = [("Jordan", "Smith", "Finance", "Financial Analyst"), ("Priya", "Patel", "Marketing", "Social Media Coordinator"),
             ("Marcus", "Reed", "Sales", "Sales Development Rep"), ("Layla", "Hassan", "HR", "HR Coordinator"),
             ("Ethan", "Brooks", "IT", "Junior Systems Admin"), ("Zara", "Ali", "Sales", "Account Manager")]

# ---------- ticket types: create the problem + how to check it is fixed ----------
def make_ticket(kind=None):
    kind = kind or random.choice(["lockout", "lockout", "disabled", "password", "access", "newhire"])
    u = random.choice(employees())
    sam, name, dept, title = u["SamAccountName"], u["Name"], u["Department"], u["Title"]
    t = {"id": random.randint(1001, 9999), "kind": kind, "user": sam, "name": name, "dept": dept,
         "created": time.time(), "acked": None, "closed": None, "buzzes": 0, "last_buzz": 0,
         "token": secrets.token_urlsafe(8), "priority": "High"}
    if kind == "lockout":
        ps("1..6 | ForEach-Object { try { $null = (New-Object DirectoryServices.DirectoryEntry("
           f"'LDAP://DC01.lockwave.local','LOCKWAVE\\{sam}','Wrong' + $_)).NativeObject }} catch {{}} }}")
        for _ in range(3):
            _, chk = ps(f"(Get-ADUser {sam} -Properties LockedOut).LockedOut")
            if chk.lower() == "true":
                break
            ps("1..6 | ForEach-Object { try { $null = (New-Object DirectoryServices.DirectoryEntry("
               f"'LDAP://DC01.lockwave.local','LOCKWAVE\\{sam}','Wrong' + $_)).NativeObject }} catch {{}} }}")
        t["subject"] = "Account locked out"
        t["body"] = f"{name} ({title}, {dept}): \"I typed my password wrong a few times and now it says my account is locked. I have a meeting soon!\""
    elif kind == "disabled":
        ps(f"Disable-ADAccount -Identity {sam}")
        t["subject"] = "Can't sign in after leave"
        t["body"] = f"{name} ({title}, {dept}): \"I'm back from leave today and it says my account has been disabled. Can you turn it back on?\""
    elif kind == "password":
        code, out = ps(f"(Get-ADUser {sam} -Properties pwdLastSet).pwdLastSet")
        t["pwd_before"] = out
        t["priority"] = "Medium"
        t["subject"] = "Forgot password"
        t["body"] = f"{name} ({title}, {dept}): \"I forgot my password after the holidays. Can you reset it so I can log in? (Make me change it when I sign in.)\""
    elif kind == "access":
        other = random.choice([d for d in ["IT", "Sales", "Marketing", "HR", "Finance"] if d != dept])
        t["group"] = f"{other}-Team"
        t["priority"] = "Medium"
        t["subject"] = f"Needs access to {other} files"
        t["body"] = f"{name} ({title}, {dept}): \"I'm helping the {other} team on a project this month. Can you give me access to the {other}-Team group?\" (Approved by their manager.)"
    elif kind == "newhire":
        first, last, ndept, ntitle = random.choice(NEW_HIRES)
        nsam = (first[0] + last).lower()
        code, exists = ps(f"[bool](Get-ADUser -Filter \"SamAccountName -eq '{nsam}'\")")
        if exists.strip().lower() == "true":
            return make_ticket("lockout")
        t.update({"user": nsam, "name": f"{first} {last}", "dept": ndept, "newtitle": ntitle, "priority": "Medium"})
        t["subject"] = "New hire starts tomorrow"
        t["body"] = (f"HR: \"{first} {last} starts tomorrow as {ntitle} in {ndept}. Please create their account "
                     f"(username {nsam}) in the {ndept} OU and add them to {ndept}-Team.\"")
    return t

def is_fixed(t):
    sam = t["user"]
    if t["kind"] == "lockout":
        _, out = ps(f"(Get-ADUser {sam} -Properties LockedOut).LockedOut")
        return out.lower() == "false"
    if t["kind"] == "disabled":
        _, out = ps(f"(Get-ADUser {sam}).Enabled")
        return out.lower() == "true"
    if t["kind"] == "password":
        _, out = ps(f"(Get-ADUser {sam} -Properties pwdLastSet).pwdLastSet")
        return out != t.get("pwd_before") and out != ""
    if t["kind"] == "access":
        _, out = ps(f"[bool](Get-ADGroupMember '{t['group']}' | Where-Object SamAccountName -eq '{sam}')")
        return out.lower() == "true"
    if t["kind"] == "newhire":
        _, out = ps(f"$u = Get-ADUser -Filter \"SamAccountName -eq '{sam}'\"; if ($u) {{ "
                    f"($u.DistinguishedName -like '*OU={t['dept']},*') -and "
                    f"[bool](Get-ADGroupMember '{t['dept']}-Team' | Where-Object SamAccountName -eq '{sam}') }} else {{ $false }}")
        return out.lower() == "true"
    return False

def buzz(t, first=False):
    ack = f"{SELF_URL}/ack/{t['id']}?t={t['token']}"
    actions = f"http, On my way, {ack}, method=POST, clear=true; view, Open dashboard, {DASHBOARD_URL}"
    prefix = "" if first else f"Reminder {t['buzzes']}: "
    ntfy(f"{prefix}Ticket #{t['id']} - {t['subject']}", t["body"] + "\n\nTap 'On my way' to stop the alerts.",
         priority="urgent", tags="rotating_light,ticket", actions=actions)

# ---------- main loop ----------
def schedule_next(st, now):
    nxt = now + timedelta(minutes=random.randint(*GAP_MIN))
    if nxt.hour >= WORK_HOURS[1] or nxt.hour < WORK_HOURS[0]:
        day = nxt if nxt.hour < WORK_HOURS[0] else nxt + timedelta(days=1)
        nxt = day.replace(hour=WORK_HOURS[0], minute=0, second=0) + timedelta(minutes=random.randint(0, 120))
    st["next_at"] = nxt.timestamp()

def open_ticket(kind=None):
    t = make_ticket(kind)
    with lock:
        st = load()
        st["tickets"].append(t)
        save(st)
    t["buzzes"] = 0
    buzz(t, first=True)
    with lock:
        st = load()
        for x in st["tickets"]:
            if x["id"] == t["id"]:
                x["last_buzz"] = time.time()
        save(st)
    print("opened", t["id"], t["kind"], t["user"])
    return t

def loop():
    while True:
        try:
            now = datetime.now()
            with lock:
                st = load()
                if not st.get("next_at"):
                    schedule_next(st, now); save(st)
                open_count = sum(1 for t in st["tickets"] if not t["closed"])
                due = time.time() >= st["next_at"] and open_count < MAX_OPEN
            if due:
                open_ticket()
                with lock:
                    st = load(); schedule_next(st, datetime.now()); save(st)
            # check + reminders
            with lock:
                st = load()
            for t in st["tickets"]:
                if t["closed"] or time.time() - t["created"] < 60:
                    continue
                if is_fixed(t):
                    mins = round((time.time() - t["created"]) / 60)
                    t["closed"] = time.time()
                    st["stats"]["solved"] += 1
                    st["stats"]["total_minutes"] += mins
                    ntfy(f"Ticket #{t['id']} closed", f"Nice work. {t['subject']} for {t['name']} is fixed.\nSolved in {mins} min.",
                         priority="default", tags="white_check_mark")
                    # send the kiosk monitor back to the dashboard (kiosk relaunches itself)
                    os.system("pkill -u kiosk chromium")
                elif not t["acked"] and t["buzzes"] < BUZZ_MAX and time.time() - t["last_buzz"] >= BUZZ_EVERY:
                    t["buzzes"] += 1
                    t["last_buzz"] = time.time()
                    buzz(t)
            with lock:
                fresh = load()
                byid = {t["id"]: t for t in st["tickets"]}
                for t in fresh["tickets"]:
                    if t["id"] in byid:
                        b = byid[t["id"]]
                        t["closed"] = b["closed"]; t["buzzes"] = b["buzzes"]; t["last_buzz"] = b["last_buzz"]
                        t["acked"] = t["acked"] or b["acked"]
                fresh["stats"] = st["stats"]
                fresh["tickets"] = fresh["tickets"][-50:]
                save(fresh)
        except Exception as e:
            print("loop error:", e)
        time.sleep(30)

# ---------- dashboard card ----------
CSS = """
html,body{margin:0;height:100%;background:transparent;color-scheme:dark;font-family:-apple-system,"Inter","Segoe UI",Roboto,sans-serif;color:#ededed;overflow:hidden}
.wrap{height:100%;display:flex;flex-direction:column;padding:18px 22px;box-sizing:border-box}
.head{display:flex;justify-content:space-between;align-items:center;font-size:12px;letter-spacing:4px;color:#8c8c8c;text-transform:uppercase}
.count{letter-spacing:1px}
.line{height:1px;background:#333;margin:12px 0}
a.t{display:block;text-decoration:none;color:inherit;padding:12px 14px;border-radius:12px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);margin-bottom:10px}
a.t:hover{background:rgba(255,255,255,.09)}
.row{display:flex;justify-content:space-between;align-items:center}
.id{font-size:12px;color:#8c8c8c;letter-spacing:1px}
.sub{font-size:19px;font-weight:600;margin:4px 0 2px}
.who{font-size:13px;color:#a8a8a8}
.badge{font-size:11px;letter-spacing:1px;padding:3px 8px;border-radius:20px;border:1px solid #555;color:#cfcfcf}
.new{border-color:#e5e5e5;color:#fff;animation:p 1.2s infinite}
@keyframes p{50%{opacity:.35}}
.clear{flex:1;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center}
.big{font-size:26px;font-weight:600}
.small{font-size:13px;color:#8c8c8c;margin-top:8px}
"""

def card_html():
    st = load()
    opn = [t for t in st["tickets"] if not t["closed"]]
    s = st["stats"]
    avg = f"{round(s['total_minutes']/s['solved'])} min avg" if s["solved"] else "no solves yet"
    items = ""
    for t in opn:
        age = round((time.time() - t["created"]) / 60)
        badge = '<span class="badge">ON IT</span>' if t["acked"] else '<span class="badge new">NEW</span>'
        items += (f'<a class="t" target="_top" href="{SELF_URL}/work/{t["id"]}?t={t["token"]}">'
                  f'<div class="row"><span class="id">#{t["id"]} &middot; {t["priority"].upper()} &middot; {age}m ago</span>{badge}</div>'
                  f'<div class="sub">{t["subject"]}</div><div class="who">{t["name"]} &middot; {t["dept"]}</div></a>')
    if not items:
        items = (f'<div class="clear"><div class="big">All clear</div>'
                 f'<div class="small">No open tickets &middot; {s["solved"]} solved &middot; {avg}</div></div>')
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="color-scheme" content="dark">'
            f'<meta http-equiv="refresh" content="20"><style>{CSS}</style></head><body><div class="wrap">'
            f'<div class="head"><span>Help Desk</span><span class="count">{len(opn)} open</span></div><div class="line"></div>'
            f'{items}</div></body></html>')

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="text/html; charset=utf-8", location=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if location:
            self.send_header("Location", location)
        self.end_headers()
        self.wfile.write(body.encode())

    def ack(self, tid, token):
        with lock:
            st = load()
            for t in st["tickets"]:
                if t["id"] == tid and t["token"] == token and not t["acked"]:
                    t["acked"] = time.time()
                    save(st)
                    return t
                if t["id"] == tid and t["token"] == token:
                    return t
        return None

    def route(self):
        u = urlparse(self.path)
        q = dict(p.split("=", 1) for p in u.query.split("&") if "=" in p)
        parts = u.path.strip("/").split("/")
        if u.path in ("/", "/card"):
            return self.send(200, card_html())
        if parts[0] in ("ack", "work") and len(parts) == 2 and parts[1].isdigit():
            t = self.ack(int(parts[1]), q.get("t", ""))
            if not t:
                return self.send(404, "Ticket not found")
            if parts[0] == "work":
                return self.send(200, f'<!DOCTYPE html><html><body style="background:#000;color:#aaa;font-family:sans-serif">Opening DC01...<script>location.replace("{DC_CONSOLE}")</script></body></html>')
            return self.send(200, f"On it: ticket #{t['id']}", "text/plain")
        if u.path == "/new" and self.client_address[0] in ("127.0.0.1", HOST_IP):
            t = open_ticket(q.get("kind"))
            return self.send(200, f"Opened #{t['id']} ({t['kind']}, {t['name']})", "text/plain")
        return self.send(404, "Not found", "text/plain")

    do_GET = route
    do_POST = route

if __name__ == "__main__":
    threading.Thread(target=loop, daemon=True).start()
    print(f"Lockwave Help Desk running on :{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
