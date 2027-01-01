#!/bin/sh
# Read-only checks on an already provisioned disposable Linux staging host.
set -eu
[ "$(uname -s)" = Linux ]
[ "$(id -u rtl-broker)" = 21001 ]
[ "$(id -u rtl-api)" = 21002 ]
[ "$(getent group rtl-pdf | cut -d: -f3)" = 21004 ]
[ "$(stat -c '%u:%g:%a' /run/rtl-pdf-broker)" = 21001:21004:750 ]
[ "$(stat -c '%u:%g:%a' /run/rtl-pdf-broker/broker.sock)" = 21001:21004:660 ]
[ "$(stat -c '%u:%a' /var/lib/rtl-broker)" = 21001:700 ]
[ "$(stat -c '%u:%a' /var/lib/rtl-api)" = 21002:700 ]
if runuser -u rtl-api -- test -r /var/run/docker.sock || runuser -u rtl-api -- test -w /var/run/docker.sock; then
    echo 'FAIL: API identity can access Docker socket' >&2; exit 1
fi
if runuser -u rtl-api -- test -r /var/lib/rtl-broker || runuser -u rtl-api -- test -w /var/lib/rtl-broker; then
    echo 'FAIL: API identity can access broker journal' >&2; exit 1
fi
systemctl is-active --quiet rtl-broker.service
systemctl is-active --quiet rtl-api.service
curl --fail --silent --show-error --noproxy '*' http://127.0.0.1:8000/api/health
printf '\nBasic checks passed; complete the manual negative and recovery tests in the staging guide.\n'
