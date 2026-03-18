#!/usr/bin/env python3
import ipaddress
import os
import smtplib
import socket
import ssl
import sys
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Iterable, List
from urllib.error import URLError
from urllib.request import Request, urlopen


DEFAULT_PUBLIC_IP_SOURCES = (
    "https://api.ipify.org",
    "https://checkip.amazonaws.com",
    "https://ifconfig.co/ip",
)


def fail(message: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    print(f"{timestamp} ERROR {message}", file=sys.stderr)
    raise SystemExit(1)


def log(message: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat()
    print(f"{timestamp} {message}")


def getenv_required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        fail(f"Required environment variable {name} is not set")
    return value


def getenv_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def getenv_list(name: str, default: Iterable[str]) -> List[str]:
    value = os.getenv(name, "")
    if not value.strip():
        return list(default)
    return [item.strip() for item in value.split(",") if item.strip()]


def current_public_ip(sources: List[str], timeout: int, ip_version: int) -> str:
    family_hint = "IPv6" if ip_version == 6 else "IPv4"

    for source in sources:
        try:
            request = Request(source, headers={"User-Agent": "xenos-phonehome/1.0"})
            with urlopen(request, timeout=timeout) as response:
                value = response.read().decode("utf-8").strip()

            address = ipaddress.ip_address(value)
            if address.version != ip_version:
                continue

            log(f"Detected {family_hint} public IP {value} from {source}")
            return value
        except (ValueError, URLError, TimeoutError):
            continue

    fail(f"Unable to determine current public {family_hint} address")


def read_previous_ip(state_file: Path) -> str:
    if not state_file.exists():
        return ""
    return state_file.read_text(encoding="utf-8").strip()


def write_current_ip(state_file: Path, current_ip: str) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(current_ip + "\n", encoding="utf-8")


def boot_id() -> str:
    path = Path("/proc/sys/kernel/random/boot_id")
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8").strip()


def build_message(
    *,
    host_id: str,
    current_ip: str,
    previous_ip: str,
    changed: bool,
    ssh_port: str,
    wireguard_port: str,
    subject_prefix: str,
    sender: str,
    recipients: List[str],
) -> EmailMessage:
    timestamp = datetime.now(timezone.utc).astimezone().isoformat()
    subject_state = "public IP changed" if changed else "public IP heartbeat"
    subject = f"{subject_prefix} {subject_state}: {current_ip}"

    body = "\n".join(
        [
            f"Host: {host_id}",
            f"Timestamp: {timestamp}",
            f"Current public IP: {current_ip}",
            f"Previous public IP: {previous_ip or '(none recorded)'}",
            f"SSH port: {ssh_port}",
            f"WireGuard port: {wireguard_port}",
            f"Boot ID: {boot_id() or '(unavailable)'}",
            "",
            "Suggested WireGuard endpoint on the client side:",
            f"Endpoint = {current_ip}:{wireguard_port}",
            "",
            "If SSH is only reachable through WireGuard, update the client peer endpoint first, then reconnect.",
        ]
    )

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message.set_content(body)
    return message


def send_email(message: EmailMessage) -> None:
    smtp_host = getenv_required("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = getenv_required("SMTP_USERNAME")
    smtp_password = getenv_required("SMTP_PASSWORD")
    timeout = int(os.getenv("SMTP_TIMEOUT", "20"))

    context = ssl.create_default_context()
    with smtplib.SMTP(smtp_host, smtp_port, timeout=timeout) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(smtp_username, smtp_password)
        server.send_message(message)


def main() -> None:
    smtp_username = getenv_required("SMTP_USERNAME")
    recipients = [value.strip() for value in getenv_required("EMAIL_TO").split(",") if value.strip()]
    sender = os.getenv("EMAIL_FROM", smtp_username).strip() or smtp_username
    host_id = os.getenv("HOST_ID", socket.getfqdn()).strip() or socket.gethostname()
    subject_prefix = os.getenv("SUBJECT_PREFIX", "[Xenos-PhoneHome]").strip()
    ssh_port = os.getenv("SSH_PORT", "22").strip()
    wireguard_port = os.getenv("WIREGUARD_PORT", "51820").strip()
    state_file = Path(os.getenv("STATE_FILE", "/var/lib/xenos-phonehome/last_public_ip"))
    notify_on_unchanged = getenv_bool("NOTIFY_ON_UNCHANGED", default=False)
    timeout = int(os.getenv("PUBLIC_IP_TIMEOUT", "10"))
    ip_version = int(os.getenv("IP_VERSION", "4"))
    sources = getenv_list("PUBLIC_IP_SOURCES", DEFAULT_PUBLIC_IP_SOURCES)

    if ip_version not in {4, 6}:
        fail("IP_VERSION must be 4 or 6")

    current_ip = current_public_ip(sources, timeout, ip_version)
    previous_ip = read_previous_ip(state_file)
    changed = current_ip != previous_ip

    if not changed and not notify_on_unchanged:
        log(f"Public IP unchanged at {current_ip}; skipping email")
        return

    message = build_message(
        host_id=host_id,
        current_ip=current_ip,
        previous_ip=previous_ip,
        changed=changed,
        ssh_port=ssh_port,
        wireguard_port=wireguard_port,
        subject_prefix=subject_prefix,
        sender=sender,
        recipients=recipients,
    )
    send_email(message)
    write_current_ip(state_file, current_ip)

    if changed:
        log(f"Sent public IP change email for {current_ip}")
    else:
        log(f"Sent public IP heartbeat email for {current_ip}")


if __name__ == "__main__":
    main()
