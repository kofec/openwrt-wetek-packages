#!/bin/sh
# Konfigurowalna akcja kafelka ENIGMA2 w hdmi-launcher.
# Ten plik jest oznaczony jako conffile - przezywa sysupgrade.
#
# Uruchamiany przez hdmi-session-manager PO zwolnieniu DRM Master przez launcher.
# Po zakonczeniu skryptu (kod 0) ekran wroci do launchera.
# Jesli skrypt zwroci kod != 0, pierwsza linia wyjscia pojawi sie jako powiadomienie na TV.

if [ -x /usr/bin/enigma2-wetek.sh ]; then
	exec /usr/bin/enigma2-wetek.sh
fi

echo "Enigma2 is not installed (/usr/bin/enigma2-wetek.sh missing)"
exit 2
