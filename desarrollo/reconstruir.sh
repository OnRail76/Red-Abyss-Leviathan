#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
python3 abyss_rc3/build_rc3.py --base base/RC2_BASE.tap --maps mapas --out abyss_rc3/RED_ABYSS_LEVIATHAN_RC3_MULTICARGA.tap
python3 abyss_rc4/build_rc4.py
python3 abyss_rc4_fix/centrar_intermisiones.py abyss_rc4/RED_ABYSS_LEVIATHAN_RC4_MULTICARGA.tap RED_ABYSS_LEVIATHAN_V1.0_RECONSTRUIDO.tap
cmp RED_ABYSS_LEVIATHAN_V1.0_RECONSTRUIDO.tap ../juego/RED_ABYSS_LEVIATHAN_V1.0.tap
echo 'Reconstrucción idéntica al TAP oficial.'
