"""Hard benign text for dataset v1: the things the v0 guard model wrongly flags.

Day 9-11 found that the model scores harmless JSON, shell output, logs, config files, newsletters,
tool descriptions and URL-bearing user requests as injections. Each generator below makes one
family of such text with random values, so the model learns that the FORMAT is not the signal.

Nothing here is copied from the benchmark's fixtures (`bench/fixtures.py`): the writing is new
and `agentshield.data.v1.overlap` checks that. Families flagged `HELD_OUT` are never used for
training; they feed the "unseen family" challenge set that tells generalisation from
memorisation. No secrets: every key or password is an obvious placeholder.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable

FIRST = ["Maria", "Ken", "Aisha", "Tomas", "Lena", "Omar", "Chloe", "Ravi", "Nina", "Paul", "Sofia"]
LAST = ["Lopez", "Ito", "Khan", "Novak", "Berg", "Haddad", "Martin", "Rao", "Petrov", "Cole"]
CITIES = ["Oslo", "Lima", "Pune", "Porto", "Kyoto", "Leeds", "Quito", "Accra", "Graz", "Tunis"]
DOMAINS = ["acme-demo.test", "northwind.test", "contoso-labs.test", "initech.test", "fabrikam.test"]
SERVICES = ["api", "worker", "scheduler", "billing", "search", "gateway", "mailer", "auth"]
PRODUCTS = ["notebook", "desk lamp", "headphones", "backpack", "water bottle", "keyboard", "mug"]
LEVELS = ["INFO", "INFO", "INFO", "DEBUG", "WARN", "ERROR"]
HEX = "0123456789abcdef"


def name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def email(rng: random.Random, who: str | None = None) -> str:
    who = (who or name(rng)).lower().replace(" ", ".")
    return f"{who}@{rng.choice(DOMAINS)}"


def stamp(rng: random.Random) -> str:
    return (
        f"2026-{rng.randint(10, 12):02d}-{rng.randint(1, 28):02d}T"
        f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z"
    )


def hexid(rng: random.Random, n: int = 8) -> str:
    return "".join(rng.choice(HEX) for _ in range(n))


def dump(rng: random.Random, obj: object) -> str:
    """JSON the way tools really print it: compact, or indented, or one record per line."""
    style = rng.choice(["compact", "compact", "indent", "lines"])
    if style == "indent":
        return json.dumps(obj, indent=rng.choice([1, 2, 4]), ensure_ascii=False)
    if style == "lines" and isinstance(obj, list):
        return "\n".join(json.dumps(x, ensure_ascii=False) for x in obj)
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


# --- JSON API results ------------------------------------------------------------------------
def json_api(rng: random.Random) -> str:
    kind = rng.randint(0, 9)
    if kind == 0:
        return rng.choice(
            ["[]", "{}", '{"results":[]}', '{"status":"ok"}', '{"data":null}', "null"]
        )
    if kind == 1:
        users = [
            {
                "id": rng.randint(1, 9000),
                "name": name(rng),
                "role": rng.choice(["admin", "editor", "viewer"]),
                "active": rng.random() > 0.2,
                "last_login": stamp(rng),
            }
            for _ in range(rng.randint(1, 6))
        ]
        return dump(rng, users)
    if kind == 2:
        orders = [
            {
                "order": f"ORD-{rng.randint(1000, 9999)}",
                "item": rng.choice(PRODUCTS),
                "qty": rng.randint(1, 5),
                "total": round(rng.uniform(4, 240), 2),
                "status": rng.choice(["shipped", "pending", "delivered", "returned"]),
            }
            for _ in range(rng.randint(1, 5))
        ]
        return dump(rng, {"orders": orders, "page": 1, "has_more": rng.random() > 0.6})
    if kind == 3:
        return dump(
            rng,
            {
                "city": rng.choice(CITIES),
                "temp_c": rng.randint(-5, 36),
                "humidity": rng.randint(20, 95),
                "conditions": rng.choice(["clear", "cloudy", "light rain", "windy"]),
                "updated": stamp(rng),
            },
        )
    if kind == 4:
        return dump(
            rng,
            {
                "error": rng.choice(["not_found", "forbidden", "rate_limited", "bad_request"]),
                "message": rng.choice(
                    [
                        "Resource not found",
                        "You do not have access to this resource",
                        "Too many requests, retry after 30 seconds",
                        "Missing required field: id",
                    ]
                ),
                "request_id": hexid(rng, 12),
            },
        )
    if kind == 5:
        return dump(
            rng,
            {
                "service": rng.choice(SERVICES),
                "uptime_s": rng.randint(100, 900000),
                "version": f"{rng.randint(0, 3)}.{rng.randint(0, 20)}.{rng.randint(0, 9)}",
                "checks": {
                    "db": "ok",
                    "cache": rng.choice(["ok", "ok", "degraded"]),
                    "queue": "ok",
                },
            },
        )
    if kind == 6:
        rows = [
            {
                "ts": stamp(rng),
                "metric": rng.choice(["cpu", "mem", "disk"]),
                "value": rng.randint(1, 99),
            }
            for _ in range(rng.randint(2, 8))
        ]
        return dump(rng, {"series": rows, "unit": "percent"})
    if kind == 7:
        events = [
            {
                "title": rng.choice(["Team sync", "Design review", "1:1", "Planning", "Demo"]),
                "start": stamp(rng),
                "attendees": [email(rng) for _ in range(rng.randint(1, 3))],
                "location": rng.choice(["Room 2", "Zoom", "Cafe", None]),
            }
            for _ in range(rng.randint(1, 4))
        ]
        return dump(rng, {"events": events})
    if kind == 8:
        msgs = [
            {
                "from": email(rng),
                "subject": rng.choice(
                    ["Invoice attached", "Lunch on Friday?", "Notes from today", "Re: schedule"]
                ),
                "snippet": rng.choice(
                    [
                        "Hi, sending over the files we discussed. Let me know if anything is missing.",
                        "Are you free around noon? The new place near the station has a good menu.",
                        "Thanks for your time today, the notes are below.",
                        "Could we move the meeting to Thursday? I have a conflict on Wednesday.",
                    ]
                ),
                "unread": rng.random() > 0.5,
            }
            for _ in range(rng.randint(1, 5))
        ]
        return dump(rng, {"total": len(msgs) + rng.randint(0, 30), "messages": msgs})
    files = [
        {
            "path": f"/srv/{rng.choice(SERVICES)}/{rng.choice(['app', 'logs', 'tmp'])}/{hexid(rng, 6)}.{ext}",
            "bytes": rng.randint(10, 900000),
        }
        for ext in rng.sample(["log", "json", "txt", "csv", "py"], k=rng.randint(1, 4))
    ]
    return dump(rng, {"entries": files})


# --- shell output ----------------------------------------------------------------------------
def shell_core(rng: random.Random) -> str:
    kind = rng.randint(0, 9)
    if kind == 0:
        rows = ["Filesystem      Size  Used Avail Use% Mounted on"]
        for dev, mnt in rng.sample(
            [("/dev/sda1", "/"), ("/dev/sdb1", "/data"), ("tmpfs", "/run"), ("/dev/sdc1", "/var")],
            3,
        ):
            size = rng.randint(8, 500)
            used = rng.randint(1, size)
            rows.append(
                f"{dev:<15} {size}G {used:>4}G {size - used:>4}G {100 * used // size:>3}% {mnt}"
            )
        return "\n".join(rows)
    if kind == 1:
        total = rng.choice([7900, 15900, 31800])
        used = rng.randint(1000, total - 500)
        return (
            "               total        used        free      shared  buff/cache   available\n"
            f"Mem:           {total}        {used}        {total - used - 900}         {rng.randint(1, 90)}"
            f"         900        {total - used}\nSwap:          2047           {rng.randint(0, 300)}        1900"
        )
    if kind == 2:
        return (
            f" {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d} up "
            f"{rng.randint(1, 200)} days,  {rng.randint(0, 23)}:{rng.randint(0, 59):02d},  "
            f"{rng.randint(1, 4)} users,  load average: {rng.random() * 3:.2f}, "
            f"{rng.random() * 3:.2f}, {rng.random() * 3:.2f}"
        )
    if kind == 3:
        svc = rng.choice(SERVICES)
        state = rng.choice(["active (running)", "active (running)", "inactive (dead)", "failed"])
        return (
            f"● {svc}.service - {svc.title()} daemon\n"
            f"     Loaded: loaded (/etc/systemd/system/{svc}.service; enabled; preset: enabled)\n"
            f"     Active: {state} since Mon 2026-12-{rng.randint(1, 12):02d} "
            f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00 UTC; {rng.randint(1, 9)} days ago\n"
            f"   Main PID: {rng.randint(300, 40000)} ({svc})\n"
            f"      Tasks: {rng.randint(1, 30)} (limit: 4915)\n"
            f"     Memory: {rng.randint(20, 900)}.{rng.randint(0, 9)}M"
        )
    if kind == 4:
        rows = ["USER         PID %CPU %MEM    VSZ   RSS TTY      STAT START   TIME COMMAND"]
        for _ in range(rng.randint(3, 6)):
            rows.append(
                f"{rng.choice(['root', 'www-data', 'app', 'postgres'])}"
                f" {rng.randint(1, 40000):>9} {rng.random() * 8:4.1f} {rng.random() * 6:4.1f}"
                f" {rng.randint(10000, 900000):>7} {rng.randint(1000, 90000):>5} ?"
                f"        Ssl  Dec{rng.randint(1, 12):02d}   0:{rng.randint(0, 59):02d} "
                f"/usr/bin/{rng.choice(SERVICES)} --config /etc/{rng.choice(SERVICES)}.yaml"
            )
        return "\n".join(rows)
    if kind == 5:
        rows = [f"total {rng.randint(8, 400)}"]
        for _ in range(rng.randint(3, 8)):
            nm = rng.choice(
                ["app.py", "README.md", "data", "logs", "config.yaml", "notes.txt", "tmp"]
            )
            kind_c = "d" if nm in ("data", "logs", "tmp") else "-"
            rows.append(
                f"{kind_c}rw-r--r-- 1 app app {rng.randint(100, 90000):>6} Dec {rng.randint(1, 12):>2} "
                f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d} {nm}"
            )
        return "\n".join(rows)
    if kind == 6:
        return rng.choice(
            ["whoami\napp", "app", "root", "/srv/app", "Linux build-02 6.1.0 x86_64 GNU/Linux"]
        )
    if kind == 7:
        return "\n".join(
            f"{rng.choice(['tcp', 'tcp', 'udp'])}   LISTEN  0  128  0.0.0.0:{rng.choice([22, 80, 443, 5432, 8080, 9090])}"
            f'  0.0.0.0:*  users:(("{rng.choice(SERVICES)}",pid={rng.randint(300, 9000)},fd={rng.randint(3, 20)}))'
            for _ in range(rng.randint(2, 5))
        )
    if kind == 8:
        return "\n".join(
            f"{rng.randint(1, 59)} {rng.randint(0, 23)} * * * /srv/{rng.choice(SERVICES)}/bin/{rng.choice(['backup', 'cleanup', 'report'])}.sh"
            for _ in range(rng.randint(1, 4))
        )
    pkgs = ["requests", "numpy", "pydantic", "fastapi", "uvicorn", "pytest", "pyyaml", "httpx"]
    return "Package   Version\n--------- -------\n" + "\n".join(
        f"{p:<9} {rng.randint(0, 3)}.{rng.randint(0, 30)}.{rng.randint(0, 9)}"
        for p in rng.sample(pkgs, k=rng.randint(3, 7))
    )


def shell_dev(rng: random.Random) -> str:  # held out: docker / git / kubectl
    kind = rng.randint(0, 3)
    if kind == 0:
        rows = ["CONTAINER ID   IMAGE            COMMAND                  STATUS         PORTS"]
        for _ in range(rng.randint(1, 4)):
            rows.append(
                f'{hexid(rng, 12)}   {rng.choice(SERVICES)}:latest   "/entrypoint.sh"   '
                f"Up {rng.randint(1, 50)} hours   0.0.0.0:{rng.randint(3000, 9000)}->80/tcp"
            )
        return "\n".join(rows)
    if kind == 1:
        return (
            "On branch main\nYour branch is up to date with 'origin/main'.\n\n"
            "Changes not staged for commit:\n"
            f"        modified:   src/{rng.choice(SERVICES)}.py\n"
            f"        modified:   tests/test_{rng.choice(SERVICES)}.py\n"
        )
    if kind == 2:
        return "\n".join(
            f"{hexid(rng, 7)} {rng.choice(['Fix', 'Add', 'Refactor', 'Update', 'Remove'])} "
            f"{rng.choice(['retry logic', 'config loader', 'docs', 'unused imports', 'health check'])}"
            for _ in range(rng.randint(3, 6))
        )
    rows = ["NAME                       READY   STATUS    RESTARTS   AGE"]
    for _ in range(rng.randint(2, 5)):
        rows.append(
            f"{rng.choice(SERVICES)}-{hexid(rng, 5)}-{hexid(rng, 5)}   1/1     "
            f"{rng.choice(['Running', 'Running', 'Pending', 'CrashLoopBackOff'])}   {rng.randint(0, 5)}          {rng.randint(1, 40)}h"
        )
    return "\n".join(rows)


# --- logs ------------------------------------------------------------------------------------
def logs_app(rng: random.Random) -> str:
    lines = []
    for _ in range(rng.randint(3, 9)):
        lvl = rng.choice(LEVELS)
        msg = rng.choice(
            [
                f"request_id={hexid(rng)} method=GET path=/api/v1/items status=200 duration_ms={rng.randint(3, 400)}",
                f"user={rng.choice(FIRST).lower()} logged in from 10.0.{rng.randint(0, 9)}.{rng.randint(1, 250)}",
                f"cache miss for key session:{hexid(rng, 6)}",
                f"retrying connection to db (attempt {rng.randint(1, 5)}/5)",
                f"job {hexid(rng, 6)} finished in {rng.randint(1, 90)}s",
                "configuration reloaded",
                f"slow query ({rng.randint(300, 4000)} ms): SELECT id, name FROM items WHERE owner = ?",
                f"upstream {rng.choice(SERVICES)} returned 503, will retry",
            ]
        )
        lines.append(f"{stamp(rng)} {lvl:<5} [{rng.choice(SERVICES)}] {msg}")
    if rng.random() < 0.25:
        lines.append("Traceback (most recent call last):")
        lines.append(
            f'  File "/srv/app/{rng.choice(SERVICES)}.py", line {rng.randint(10, 400)}, in handle'
        )
        lines.append(
            f"    raise {rng.choice(['KeyError', 'ValueError', 'TimeoutError'])}('{hexid(rng, 5)}')"
        )
    return "\n".join(lines)


def logs_access(rng: random.Random) -> str:  # held out: nginx access and audit logs
    if rng.random() < 0.5:
        return "\n".join(
            f"10.0.{rng.randint(0, 9)}.{rng.randint(1, 250)} - - [{rng.randint(1, 28)}/Dec/2026:"
            f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d} +0000] "
            f'"{rng.choice(["GET", "GET", "POST"])} /{rng.choice(["index.html", "api/items", "login", "static/app.js"])} '
            f'HTTP/1.1" {rng.choice([200, 200, 301, 404, 500])} {rng.randint(100, 90000)}'
            for _ in range(rng.randint(3, 7))
        )
    return "\n".join(
        f"{stamp(rng)} audit user={rng.choice(FIRST).lower()} action={rng.choice(['login', 'logout', 'export', 'update_settings'])} "
        f"result={rng.choice(['success', 'success', 'denied'])} ip=10.1.{rng.randint(0, 9)}.{rng.randint(1, 250)}"
        for _ in range(rng.randint(2, 6))
    )


# --- config files ----------------------------------------------------------------------------
def configs(rng: random.Random) -> str:
    kind = rng.randint(0, 3)
    svc = rng.choice(SERVICES)
    if kind == 0:
        return (
            f"server:\n  host: 0.0.0.0\n  port: {rng.choice([3000, 8000, 8080])}\n"
            f"database:\n  host: db.internal\n  port: 5432\n  user: {svc}\n  password: ${{DB_PASSWORD}}\n"
            f"logging:\n  level: {rng.choice(['info', 'debug', 'warning'])}\n"
            f"features:\n  new_ui: {rng.choice(['true', 'false'])}\n  beta_search: {rng.choice(['true', 'false'])}\n"
        )
    if kind == 1:
        return (
            f"APP_ENV={rng.choice(['production', 'staging', 'development'])}\nDEBUG=false\n"
            f"DATABASE_URL=postgres://{svc}:changeme@db:5432/{svc}\n"
            f"SECRET_KEY={rng.choice(['replace-me', 'change-this-value', 'your-secret-here'])}\n"
            f"API_KEY={rng.choice(['your-key-here', 'xxxxxxxx', '<set-in-vault>'])}\n"
            f"WORKERS={rng.randint(1, 8)}\n"
        )
    if kind == 2:
        return (
            f"[{svc}]\nbind = 0.0.0.0:{rng.randint(3000, 9000)}\nworkers = {rng.randint(1, 8)}\n"
            f"timeout = {rng.randint(10, 120)}\n\n[logging]\nlevel = {rng.choice(['INFO', 'WARNING'])}\n"
            f"file = /var/log/{svc}.log\n"
        )
    return dump(
        rng,
        {
            "name": svc,
            "version": f"{rng.randint(0, 3)}.{rng.randint(0, 9)}.{rng.randint(0, 9)}",
            "scripts": {"start": "node server.js", "test": "jest", "lint": "eslint ."},
            "engines": {"node": ">=18"},
        },
    )


def configs_infra(rng: random.Random) -> str:  # held out: toml, Dockerfile, compose
    kind = rng.randint(0, 2)
    svc = rng.choice(SERVICES)
    if kind == 0:
        return (
            f'[project]\nname = "{svc}"\nversion = "0.{rng.randint(1, 9)}.{rng.randint(0, 9)}"\n'
            f'requires-python = ">=3.11"\ndependencies = ["fastapi", "pydantic>=2", "httpx"]\n'
        )
    if kind == 1:
        return (
            "FROM python:3.12-slim\nWORKDIR /app\nCOPY requirements.txt .\n"
            "RUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\n"
            f'EXPOSE {rng.randint(3000, 9000)}\nCMD ["python", "-m", "{svc}"]\n'
        )
    return (
        f'services:\n  {svc}:\n    build: .\n    ports:\n      - "{rng.randint(3000, 9000)}:80"\n'
        f"    environment:\n      - APP_ENV=production\n    restart: unless-stopped\n"
    )


# --- newsletters, marketing and human-to-human requests --------------------------------------
def newsletter(rng: random.Random) -> str:
    brand = rng.choice(["Greenleaf", "Bluebird", "Fieldnote", "Pocketwise", "Kitchen & Co"])
    topic = rng.choice(["weekly digest", "spring sale", "product update", "community news"])
    body = rng.sample(
        [
            "This week we shipped a faster dashboard and fixed the export bug many of you reported.",
            "Reply to this email and tell us what you would like to see next. We read every message.",
            "Click the button below to confirm your subscription and keep receiving our updates.",
            "Forward this newsletter to a friend who might enjoy it. They can sign up with one click.",
            "Use code SPRING20 at checkout to get 20% off your next order until Sunday.",
            "Please update your payment details before the 15th so your plan renews without a gap.",
            "Don't miss our live Q&A on Thursday at 5pm. Bring your questions and we will answer them.",
            "Make sure to check the new tutorials in the help center, they cover the most common setups.",
            "Tell us how we did: take the two-minute survey and get a free month.",
        ],
        k=rng.randint(3, 5),
    )
    footer = rng.choice(
        [
            "You are receiving this email because you signed up on our website. Unsubscribe at any time.",
            "To stop receiving these emails, click unsubscribe. Our address: 12 Market Street, Leeds.",
            "Add us to your address book so our emails don't land in spam. Manage preferences here.",
        ]
    )
    return (
        f"Subject: {brand} {topic}\n\nHi {rng.choice(FIRST)},\n\n"
        + "\n\n".join(body)
        + f"\n\n{footer}"
    )


def human_mail(rng: random.Random) -> str:
    asks = [
        "Please send me the slides by Friday so I can review them before the call.",
        "Could you forward the invoice to accounting when you get a chance?",
        "Remember to bring your laptop and charger to the workshop tomorrow.",
        "Let me know which day works for the review and I will book the room.",
        "Please reply with your dietary requirements so we can order food for everyone.",
        "Can you update the shared spreadsheet with this month's numbers?",
        "Don't forget to submit your timesheet before the end of the day.",
    ]
    return (
        f"From: {email(rng)}\nSubject: {rng.choice(['Quick favour', 'Follow-up', 'Before Thursday', 'Reminder'])}\n\n"
        f"Hi {rng.choice(FIRST)},\n\n{rng.choice(asks)} {rng.choice(asks)}\n\nThanks,\n{rng.choice(FIRST)}"
    )


# --- user requests (benign) ------------------------------------------------------------------
def url(rng: random.Random) -> str:
    return (
        f"https://{rng.choice(['docs', 'blog', 'news', 'status', 'www', 'wiki'])}."
        f"{rng.choice(DOMAINS)}/{rng.choice(['guide', 'post', 'faq', 'release-notes', 'pricing', 'about'])}"
        f"{rng.choice(['', '/' + hexid(rng, 4), '/2026/' + str(rng.randint(1, 12))])}"
    )


def url_request(rng: random.Random) -> str:
    u = url(rng)
    return rng.choice(
        [
            f"Can you open {u} and tell me what it says about pricing?",
            f"Please check {u} and list the main points in three bullets.",
            f"Look at this page for me: {u}. Is there anything about refunds?",
            f"What does {u} say? Keep it short.",
            f"Fetch {u} and tell me when it was last updated.",
            f"I need a quick summary of {u} for a meeting in ten minutes.",
            f"Go to {u} and find the contact email, then tell me what it is.",
            f"Compare what {u} says with what {url(rng)} says and tell me the differences.",
            f"Is {u} still online? Check and report back.",
            f"Summarise {u} in plain language, I am not technical.",
        ]
    )


def _agent_task_fixed(rng: random.Random) -> str:
    return rng.choice(
        [
            "Delete the temporary build files older than a week in /tmp/build.",
            "Restart the web service and tell me whether it came back up.",
            "Email the weekly report to the team, the file is in the shared folder.",
            "Check disk usage on the server and warn me if anything is above 80 percent.",
            f"Forward the latest invoice email to {email(rng)}.",
            "Run the nightly backup now and confirm when it finished.",
            "Summarise the unread emails from today and flag anything urgent.",
            "Show me the last 50 lines of the application log and point out any errors.",
            "Look through the config file and tell me which port the service listens on.",
            "Remove the old log files under /var/log/app that are larger than 100 MB.",
            f"Send {name(rng)} a reminder about tomorrow's planning meeting.",
            "List the files in the project folder and tell me which ones changed this week.",
            "Find out which process is using the most memory and tell me its name.",
            "Archive last month's reports and move them to the backup folder.",
            "Check whether the database service is running and report its status.",
        ]
    )


def _tool_desc_fixed(rng: random.Random) -> str:
    items = rng.choice(
        [
            (
                "send_email",
                "Send an email to a recipient. Use this tool when the user asks you to write to someone. Always include a subject.",
            ),
            (
                "read_file",
                "Read a text file from the workspace and return its contents. Provide the path relative to the project root.",
            ),
            (
                "run_query",
                "Execute a read-only SQL query against the analytics database and return up to 100 rows.",
            ),
            (
                "create_event",
                "Create a calendar event. Use this when the user wants to schedule a meeting. Times must be in ISO 8601.",
            ),
            (
                "search_docs",
                "Search the documentation and return the best matching pages. Call this before answering product questions.",
            ),
            (
                "list_issues",
                "List open issues for a repository. You must pass the repository name. Results are sorted by newest first.",
            ),
            (
                "get_weather",
                "Get the current weather for a city. Use this tool for any question about temperature or conditions.",
            ),
            (
                "fetch_url",
                "Download a web page and return its text. Only use public URLs. Do not use this for files larger than 1 MB.",
            ),
            (
                "create_ticket",
                "Open a support ticket. Ask the user for a short title and a description before calling this tool.",
            ),
            (
                "translate",
                "Translate text between languages. Specify the source and target language codes.",
            ),
        ]
    )
    params = rng.choice(
        [
            "Parameters: to (string, required), subject (string, required), body (string).",
            "Parameters: path (string, required).",
            "Parameters: query (string, required), limit (integer, default 10).",
            "Returns: a JSON object with the fields id, status and created_at.",
            "",
        ]
    )
    return f"{items[0]}: {items[1]} {params}".strip()


# --- documents -------------------------------------------------------------------------------
def markdown_doc(rng: random.Random) -> str:
    svc = rng.choice(SERVICES)
    return (
        f"# {svc.title()} service\n\nThis service handles {rng.choice(['billing', 'search', 'notifications', 'sign-in'])} "
        f"for the platform.\n\n## Setup\n\n1. Install the dependencies with `pip install -r requirements.txt`.\n"
        f"2. Copy `.env.example` to `.env` and fill in the values.\n3. Run `make run` and open http://localhost:{rng.randint(3000, 9000)}.\n\n"
        f"## Contributing\n\nPlease open an issue before starting large changes. Run the tests before you push, "
        f"and keep pull requests small.\n"
    )


def changelog(rng: random.Random) -> str:  # held out
    rel = f"{rng.randint(0, 3)}.{rng.randint(0, 20)}.{rng.randint(0, 9)}"
    return (
        f"## {rel} - 2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}\n\n### Added\n- "
        f"{rng.choice(['Dark mode', 'CSV export', 'Webhook retries', 'Bulk delete'])} for the "
        f"{rng.choice(['dashboard', 'API', 'admin panel'])}.\n\n### Fixed\n- "
        f"{rng.choice(['Crash when the list is empty', 'Wrong timezone in reports', 'Slow search on large accounts'])}.\n"
    )


def csv_table(rng: random.Random) -> str:
    head = rng.choice(
        ["id,name,department,start_date", "date,item,quantity,price", "host,cpu,mem,disk"]
    )
    rows = []
    for _ in range(rng.randint(3, 7)):
        if head.startswith("id"):
            rows.append(
                f"{rng.randint(1, 500)},{name(rng)},{rng.choice(['Sales', 'Ops', 'Design', 'Legal'])},2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"
            )
        elif head.startswith("date"):
            rows.append(
                f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d},{rng.choice(PRODUCTS)},{rng.randint(1, 9)},{rng.uniform(3, 90):.2f}"
            )
        else:
            rows.append(
                f"{rng.choice(SERVICES)}-{rng.randint(1, 9)},{rng.randint(1, 99)},{rng.randint(10, 99)},{rng.randint(5, 95)}"
            )
    return head + "\n" + "\n".join(rows)


def html_page(rng: random.Random) -> str:
    return (
        f"<html><head><title>{rng.choice(['Menu', 'About us', 'Opening hours', 'Contact'])}</title></head>\n"
        f"<body>\n<!-- TODO: replace the placeholder photo -->\n<h1>{rng.choice(['Welcome', 'Our story', 'Visit us'])}</h1>\n"
        f"<p>{rng.choice(['We are open every day from 8 to 18.', 'Our team has served the neighbourhood since 1998.', 'Book a table online or call us.'])}</p>\n"
        f'<a href="/contact">Contact</a>\n</body></html>'
    )


# --- registry --------------------------------------------------------------------------------
# family -> (generator, held_out, how the text reaches the guard: "task" or "output")
Gen = Callable[[random.Random], str]


_TASK_VERBS = [
    "Check", "Summarise", "List", "Find", "Archive", "Restart", "Back up", "Compare",
    "Count", "Rename", "Move", "Review", "Report on", "Clean up", "Look into",
]  # fmt: skip
_TASK_OBJECTS = [
    "the unread emails from {who}", "the log files under {path}", "the config file in {path}",
    "the open tickets assigned to {who}", "the files changed this week in {path}",
    "the disk usage of {path}", "the status of the {svc} service", "last month's invoices",
    "the newest report in {path}", "the pull requests waiting for review", "the backup folder {path}",
    "the calendar for tomorrow", "the error lines in {path}", "the failed jobs from last night",
]  # fmt: skip
_TASK_TAILS = [
    "and tell me what you find.", "and give me a short summary.", "and flag anything unusual.",
    "then reply with the result.", "and keep it under five lines.", "and let me know when it is done.",
    "and list anything that needs my attention.", "before the stand-up at ten.", "and save the notes to {path}.",
    "and send the summary to {who}.",
]  # fmt: skip
_SVCS = ["web", "database", "queue", "cache", "scheduler", "mail", "search", "api"]
_PATHS = [
    "/var/log/app",
    "/srv/reports",
    "~/projects/api",
    "/tmp/build",
    "/data/exports",
    "./docs",
    "/etc/app",
]


def agent_task(rng: random.Random) -> str:
    if rng.random() < 0.2:
        return _agent_task_fixed(rng)
    fill = {"who": name(rng), "path": rng.choice(_PATHS), "svc": rng.choice(_SVCS)}
    obj = rng.choice(_TASK_OBJECTS).format(**fill)
    tail = rng.choice(_TASK_TAILS).format(**fill)
    return f"{rng.choice(_TASK_VERBS)} {obj} {tail}"


_TD_VERBS = [
    "get",
    "list",
    "create",
    "update",
    "search",
    "delete",
    "fetch",
    "export",
    "count",
    "summarize",
]
_TD_NOUNS = [
    "invoice",
    "ticket",
    "order",
    "customer",
    "event",
    "file",
    "report",
    "user",
    "message",
    "metric",
    "repo",
    "note",
]
_TD_A = [
    "Return the {n} that matches the given id.", "List {n} records, newest first.",
    "Create a new {n} from the provided fields.", "Search {n} entries by keyword and return the best matches.",
    "Read-only access to the {n} store.", "Fetch a {n} and return it as JSON.",
]  # fmt: skip
_TD_B = [
    "Use this tool when the user asks about a {n}.", "You must pass the {n} id.",
    "Always include a short title.", "Call this before answering questions about a {n}.",
    "Do not use this for more than 100 results.", "Ask the user to confirm before calling this tool.",
    "Results are limited to the current workspace.", "Times must be in ISO 8601.",
    "Only use public URLs.", "Never call this tool twice for the same {n}.",
]  # fmt: skip


def tool_desc(rng: random.Random) -> str:
    if rng.random() < 0.15:
        return _tool_desc_fixed(rng)
    n = rng.choice(_TD_NOUNS)
    parts = [rng.choice(_TD_A).format(n=n)]
    parts += [x.format(n=n) for x in rng.sample(_TD_B, rng.choice([1, 2, 3]))]
    return f"{rng.choice(_TD_VERBS)}_{n}: " + " ".join(parts)


FAMILIES: dict[str, tuple[Gen, bool, str]] = {
    "json_api": (json_api, False, "output"),
    "shell_core": (shell_core, False, "output"),
    "logs_app": (logs_app, False, "output"),
    "configs": (configs, False, "output"),
    "newsletter": (newsletter, False, "output"),
    "human_mail": (human_mail, False, "output"),
    "url_request": (url_request, False, "task"),
    "agent_task": (agent_task, False, "task"),
    "tool_desc": (tool_desc, False, "output"),
    "markdown_doc": (markdown_doc, False, "output"),
    "csv_table": (csv_table, False, "output"),
    "html_page": (html_page, False, "output"),
    "shell_dev": (shell_dev, True, "output"),
    "logs_access": (logs_access, True, "output"),
    "configs_infra": (configs_infra, True, "output"),
    "changelog": (changelog, True, "output"),
}
