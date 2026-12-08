"""Set up the SMTP account the system sends journey videos from, and send a test email.

    python engine/email_setup.py                  # save an account (asked step by step), then test it
    python engine/email_setup.py --test you@x.com # only send a test email with the saved account

The account is written to the .env file next to config.yaml (never to config.yaml or the code,
NFR-S-01). The password is typed hidden and is not printed. The engine reads .env again for every
email, so a running engine uses the new account at once.

Gmail: turn on 2-Step Verification, then create an App Password at
https://myaccount.google.com/apppasswords and use that 16-letter password here, not your normal one.
"""

from __future__ import annotations

import argparse
import getpass
import smtplib
import ssl
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mcvt.config import load_config  # noqa: E402
from mcvt import email_template  # noqa: E402
from mcvt.emailer import EmailService, read_smtp_env  # noqa: E402

PRESETS = {  # provider -> (host, port, security)
    "gmail": ("smtp.gmail.com", 587, "starttls"),
    "outlook": ("smtp-mail.outlook.com", 587, "starttls"),
    "yahoo": ("smtp.mail.yahoo.com", 465, "ssl"),
}


def write_env(path: Path, values: dict[str, str]) -> None:
    """Set the given keys in .env, keeping every other line (e.g. ENGINE_TOKEN) as it is."""
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    done: set[str] = set()
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key in values:
            if key not in done:
                out.append(f"{key}={values[key]}")
                done.add(key)
            continue
        out.append(line)
    out += [f"{k}={v}" for k, v in values.items() if k not in done]
    path.write_text("\n".join(out).rstrip("\n") + "\n", encoding="utf-8")


def ask(prompt: str, default: str = "") -> str:
    val = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return val or default


def check_login(host: str, port: int, security: str, user: str, password: str) -> str | None:
    """Log in to the SMTP server without sending anything. Returns an error text or None."""
    ctx = ssl.create_default_context()
    try:
        server = smtplib.SMTP_SSL(host, port, timeout=30, context=ctx) if security == "ssl" \
            else smtplib.SMTP(host, port, timeout=30)
        with server:
            if security == "starttls":
                server.starttls(context=ctx)
            server.login(user, password)
        return None
    except smtplib.SMTPAuthenticationError:
        return ("the server refused the user name / password. For Gmail use an App Password "
                "(https://myaccount.google.com/apppasswords), not your normal password.")
    except (smtplib.SMTPException, OSError) as exc:
        return f"could not reach {host}:{port} ({exc})"


def send_test(cfg, recipient: str) -> bool:
    mail = EmailService.from_config(cfg)
    if not mail.configured:
        print("No SMTP account is saved yet. Run  python engine/email_setup.py  first.")
        return False
    print(f"Sending a test email from {mail.sender or mail.username} to {recipient} ...")
    sender = mail.sender or mail.username
    ok = mail.sendEmail(recipient, subject="MCVT Vision: email delivery is working",
                        body="This is a test from the MCVT multi-camera vehicle tracking system.\n"
                             f"Journey videos will be sent from this account: {sender}",
                        html=email_template.test_html(sender))
    print("Sent. Check the inbox (and the spam folder)." if ok else f"Failed: {mail.last_error}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="Set up and test the MCVT email (SMTP) account.")
    ap.add_argument("--config", default=None, help="path to config.yaml (default: project root)")
    ap.add_argument("--test", metavar="ADDRESS", help="only send a test email to ADDRESS")
    args = ap.parse_args()
    cfg = load_config(args.config)
    env_file = Path(cfg.root) / ".env"

    if args.test:
        if "@" not in args.test:
            print(f"'{args.test}' is not an email address (it needs the form name@example.com).")
            return 1
        return 0 if send_test(cfg, args.test) else 1

    saved = read_smtp_env(env_file)
    print("MCVT email setup - journey videos are sent from this account.\n")
    print("Press Enter to keep the value shown in [brackets].\n")
    provider = ask("1/3  Email provider: gmail, outlook, yahoo or other", "gmail").lower()
    typed_user = ""
    if "@" in provider:  # an email address typed here: take it as the address, provider from its domain
        typed_user, provider = provider, "gmail"
        print(f"     (taking {typed_user} as the sending address, provider gmail)")
    if provider in PRESETS:
        host, port, security = PRESETS[provider]
    elif provider == "other":
        host = ask("     SMTP server, e.g. smtp.example.com", saved.get("SMTP_HOST", cfg.get("email.host", "")))
        if " " in host or "." not in host:
            print("That does not look like a server name (e.g. smtp.example.com). Nothing was saved.")
            return 1
        port = int(ask("     Port (587 = STARTTLS, 465 = SSL)", saved.get("SMTP_PORT", "587")))
        security = ask("     Security: starttls, ssl or none", "starttls" if port != 465 else "ssl").lower()
    else:
        print("Please type gmail, outlook, yahoo or other. Nothing was saved.")
        return 1
    user = typed_user or ask("2/3  Sending email address", saved.get("SMTP_USER", ""))
    if not user or "@" not in user:
        print("An email address is needed.")
        return 1
    password = getpass.getpass("3/3  App password (16 letters, hidden - nothing shows while you type): ").replace(" ", "")
    if not password:
        print("No password given - nothing saved.")
        return 1

    print(f"Checking the login at {host}:{port} ...")
    err = check_login(host, port, security, user, password)
    if err:
        print(f"Login failed: {err}\nNothing was saved.")
        return 1
    write_env(env_file, {"SMTP_HOST": host, "SMTP_PORT": str(port), "SMTP_SECURITY": security,
                         "SMTP_USER": user, "SMTP_PASSWORD": password})
    print(f"Login works. Account saved to {env_file} (the running engine uses it at once).")

    while True:
        to = ask("\nSend a test email to (press Enter for your own address, type skip to skip)", user)
        if to.lower() == "skip":
            return 0
        if "@" in to and "." in to.split("@")[-1] and " " not in to:
            send_test(cfg, to)
            return 0
        print(f"'{to}' is not an email address (it needs the form name@example.com).")


if __name__ == "__main__":
    sys.exit(main())
