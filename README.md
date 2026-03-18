# Xenos Phone-Home

This bundle sends the host's current public IP through Gmail SMTP after boot and on a recurring timer, so you can recover the latest WAN address without relying on DNS.

## Files

- `xenos-phonehome.py`: detects the current public IP and sends an email when it changes.
- `xenos-phonehome.env.example`: Gmail SMTP configuration template.
- `xenos-phonehome.service`: one-shot `systemd` unit.
- `xenos-phonehome.timer`: runs at boot and every two minutes after that.
- `install.sh`: installs the script and units on the host.

## Install

1. Create the host config by running `sudo bash ./install.sh`.
2. Edit `/etc/default/xenos-phonehome`.
3. Set `SMTP_PASSWORD` to the Google app password for the Gmail account.
4. Start the service once with `sudo systemctl start xenos-phonehome.service`.
5. Check status with `systemctl status xenos-phonehome.timer` and `journalctl -u xenos-phonehome.service`.

If you want a non-interactive install, the installer also accepts `XENOS_SMTP_USERNAME`, `XENOS_SMTP_PASSWORD`, `XENOS_EMAIL_FROM`, and `XENOS_EMAIL_TO` environment variables.

## What the email contains

- Hostname
- Current public IP
- Previous public IP
- SSH port
- WireGuard port
- A ready-to-use client endpoint line

## Notes

- The timer is `Persistent=true`, so a missed run while the host is down will trigger shortly after boot.
- By default the script only sends when the public IP changes. Set `NOTIFY_ON_UNCHANGED=true` if you also want heartbeat emails.
- The default installer assumes the Gmail account used for SMTP auth is also the `From` address.
