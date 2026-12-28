#!/bin/bash
# Add the short link to an existing, protected NetworkManager booth hotspot.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
[[ $EUID != 0 && $# == 1 && $1 =~ ^[a-zA-Z0-9_.-]+$ ]] || {
    echo 'Run as the classroom user with one Wi-Fi device name.' >&2; exit 1;
}
dev=$1
profile=$(nmcli -g GENERAL.CON-UUID device show "$dev")
[[ $profile =~ ^[a-fA-F0-9-]{36}$ ]]
[[ $(nmcli -g 802-11-wireless.mode connection show uuid "$profile") == ap ]]
[[ $(nmcli -g ipv4.method connection show uuid "$profile") == shared ]]
[[ $(nmcli -g ipv4.addresses connection show uuid "$profile") == 10.42.0.1/24 ]]
systemctl is-active --quiet bett-booth.service
unit=$(systemctl --user show bett-hotspot.service -p FragmentPath --value)
[[ -f "$unit" && -w "$unit" ]]
line=$(grep '^ExecStart=' "$unit")
[[ $line == *"deploy/intranet.py $dev 10.42.0.0/24" || $line == *"deploy/intranet.py $dev 10.42.0.0/24 --hotspot" ]]
tmp=$(mktemp -d)
trap 'rm -f "$tmp/access.nft" "$tmp/check"; rmdir "$tmp"' EXIT
sed "s/@DEVICE@/$dev/g" access.nft.in > "$tmp/access.nft"
sed "s/@DEVICE@/$dev/g;s/@PROFILE@/$profile/g" check.in > "$tmp/check"
sudo -v
sudo nft --check -f "$tmp/access.nft"
sudo nft list table inet bett_booth >/dev/null
sudo test -r /etc/bett-booth.nft
if [[ $line != *" --hotspot" ]]; then
    sed -i '/^ExecStart=/s/$/ --hotspot/' "$unit"
    systemctl --user daemon-reload
    systemctl --user restart bett-hotspot.service
fi
sudo install -o root -g root -m 600 "$tmp/access.nft" /etc/bett-access.nft
sudo install -o root -g root -m 755 "$tmp/check" /usr/local/sbin/bett-access-check
sudo install -o root -g root -m 644 bett-access.service bett-access.timer /etc/systemd/system/
sudo install -d /etc/systemd/system/bett-booth.service.d
sudo install -o root -g root -m 644 bett-retry.conf /etc/systemd/system/bett-booth.service.d/20-retry.conf
sudo systemd-analyze verify /etc/systemd/system/bett-access.{service,timer}
sudo systemctl daemon-reload
sudo nft -f /etc/bett-access.nft
sudo systemctl enable --now bett-access.timer
sudo systemctl start bett-access.service
curl --noproxy '*' --retry 4 --retry-connrefused --retry-delay 1 -fsSL --max-time 8 -o /dev/null -w 'Student page %{url_effective} HTTP %{http_code}\n' http://10.42.0.1/
