#!/bin/bash
# Re-download and verify the pinned LinuxCNC packages, including the documentation
# that is not kept in this repository.
#
#   commissioning/pc/files/fetch-linuxcnc-2.9.10.sh [target-directory]
#
# Downloads nothing over an existing file that already verifies. Installs nothing.
set -euo pipefail

base="https://www.linuxcnc.org/dists/trixie/2.9-uspace/binary-amd64"
dir="${1:-.}"
mkdir -p "$dir"
cd "$dir"

# Digests published in the signed upstream trixie Packages index, read
# 17 December 2026 (release file signed by 0CE3E44425B11F871BBCC6F5E43B5A8E78CC2927).
cat > SHA256SUMS.fetch <<'SUMS'
8c71102765ca0df4d4e7b0a342848195f51f2d713e434500ff09c1a324f9d771  linuxcnc-uspace_2.9.10_amd64.deb
21185f7ce02bf59dfe6ace4b064f6787d41b184f902444c2d96aa89f010af50d  linuxcnc-uspace-dev_2.9.10_amd64.deb
d34c81bcafa1588bcb53c94e74f9d9bf00c7121b17c33f420a8707fc73f6f2ad  linuxcnc-doc-en_2.9.10_all.deb
SUMS

for fn in linuxcnc-uspace_2.9.10_amd64.deb linuxcnc-uspace-dev_2.9.10_amd64.deb linuxcnc-doc-en_2.9.10_all.deb; do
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
echo "Verified against the digests published on 17 December 2026."
echo "To confirm the index itself still agrees:"
echo "  curl -s $base/Packages | grep -A20 '^Package: linuxcnc-uspace\$'"
