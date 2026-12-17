#!/bin/bash
# Re-download and verify the pinned LinuxCNC packages, including the documentation
# that is not kept in this repository.
#
#   commissioning/pc/files/fetch-linuxcnc-2.9.6.sh [target-directory]
#
# Downloads nothing over an existing file that already verifies. Installs nothing.
set -euo pipefail

base="https://www.linuxcnc.org/dists/bookworm/2.9-uspace/binary-amd64"
dir="${1:-.}"
mkdir -p "$dir"
cd "$dir"

# Digests published in the upstream Packages index, read 16 December 2026.
cat > SHA256SUMS.fetch <<'SUMS'
224773cb6fbbe2085507c0f724f42578da1d0b480c5f8a804357aac3479349ed  linuxcnc-uspace_2.9.6_amd64.deb
5a129bd5a587ca63d76ba20bd176bdda573614f3c42536022483d38a6c2873c0  linuxcnc-uspace-dev_2.9.6_amd64.deb
6ebdb496a918011e5aaf25715fa34b6f19dd5020b8d45fe33318c4291191e2e9  linuxcnc-doc-en_2.9.6_all.deb
SUMS

for fn in linuxcnc-uspace_2.9.6_amd64.deb linuxcnc-uspace-dev_2.9.6_amd64.deb linuxcnc-doc-en_2.9.6_all.deb; do
    if [ -f "$fn" ] && grep " $fn\$" SHA256SUMS.fetch | sha256sum -c --status - 2>/dev/null; then
        echo "have   $fn"
        continue
    fi
    echo "fetch  $fn"
    curl -fSL --retry 3 -o "$fn.part" "$base/$fn"
    mv "$fn.part" "$fn"
done

sha256sum -c SHA256SUMS.fetch
echo
echo "Verified against the digests published on 16 December 2026."
echo "To confirm the index itself still agrees:"
echo "  curl -s $base/Packages | grep -A20 '^Package: linuxcnc-uspace\$'"
