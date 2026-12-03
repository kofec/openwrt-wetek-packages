#!/bin/sh
# Wrapper uruchomieniowy Enigma2 dla WeTek Play 1 (OpenWrt 25.12 + DRM/KMS).
# Wywolywany recznie lub z /etc/hdmi-launcher/enigma2.sh (po zwolnieniu DRM Master).

export LC_ALL="${LC_ALL:-C.UTF-8}"
export LANG="${LANG:-C.UTF-8}"
export PYTHONPATH="/usr/lib/enigma2/python"
# Leave ENIGMA_DRM_CARD unset by default so fbClass auto-detects:
# Meson6 (WeTek) picks /dev/dri/card1 ("meson"), RPi picks /dev/dri/card0 ("vc4").
[ -n "${ENIGMA_DRM_CARD:-}" ] && export ENIGMA_DRM_CARD
export ENIGMA_DEBUG_LVL="${ENIGMA_DEBUG_LVL:-3}"
# log na karcie (np. ENIGMA_LOG=/root/enigma2.log) przezywa restart boxa
LOG="${ENIGMA_LOG:-/tmp/enigma2.log}"

# /media/hdd: domyslne miejsce epg.dat (config.misc.epgcache_filename)
mkdir -p /etc/enigma2 /media/hdd

# Kody wyjscia OpenPLi:
#   0 = wyjscie do HDMI Launcher (wtyczka ExitToLauncher)
#   1 = shutdown / deep standby -> wracamy czysto (kod 0) do launchera, nie wylaczamy routera
#   3 = restart GUI Enigma2
#   6 = restart GUI Enigma2 w trybie debug
while true; do
	echo "[enigma2-wetek] $(date '+%F %T') enigma2 start" >> "$LOG"
	/usr/bin/enigma2 >> "$LOG" 2>&1
	rc=$?
	# 128+N = zabity sygnalem N (139 = SIGSEGV)
	echo "[enigma2-wetek] $(date '+%F %T') enigma2 exited rc=$rc" >> "$LOG"
	if [ "$rc" -eq 3 ] || [ "$rc" -eq 6 ]; then
		sleep 1
		continue
	fi
	if [ "$rc" -eq 0 ] || [ "$rc" -eq 1 ]; then
		exit 0
	fi
	exit "$rc"
done
