#!/bin/bash
# Opens the Homarr dashboard full screen on the Proxmox host's own monitor (cage + Chromium kiosk).
# Started by a locked "kiosk" user that auto-logs in on tty1. Waits until the dashboard AND the
# help desk service are reachable, so the monitor never shows a half-loaded page after a reboot.
#
# --ignore-certificate-errors-spki-list trusts ONLY the Proxmox host's own self-signed certificate
# (by its public-key hash) so ticket links can open the DC01 console, without ignoring all warnings.

URL="http://DASHBOARD_HOST:7575/boards/homelab"
SPKI="REPLACE_WITH_PROXMOX_CERT_SPKI_HASH"   # openssl x509 -in /etc/pve/local/pve-ssl.pem -pubkey -noout | openssl pkey -pubin -outform der | openssl dgst -sha256 -binary | base64

until curl -s -o /dev/null "$URL" && curl -sf -o /dev/null http://HELPDESK_HOST:8088/card; do sleep 5; done
exec cage -d -- chromium --kiosk --user-data-dir=/home/kiosk/.kiosk-profile --ignore-certificate-errors-spki-list=$SPKI \
  --noerrdialogs --disable-infobars --no-first-run --disable-translate --disable-features=Translate \
  --password-store=basic --check-for-update-interval=31536000 "$URL"
