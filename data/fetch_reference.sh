#!/bin/bash
# Clone the openly licensed reference scenario repositories named by the challenge.
# vectorgrp/OSC-NCAP-scenarios is MPL-2.0, ika-rwth-aachen/alks-scenarios is MIT.
set -eu
D="$(cd "$(dirname "$0")" && pwd)/ref"
mkdir -p "$D"
[ -d "$D/ncap" ] || git clone --depth 1 https://github.com/vectorgrp/OSC-NCAP-scenarios.git "$D/ncap"
[ -d "$D/alks" ] || git clone --depth 1 https://github.com/ika-rwth-aachen/alks-scenarios.git "$D/alks"
echo "reference catalogues ready in $D"
