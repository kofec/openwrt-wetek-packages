# hdmi-launcher (OpenWrt 25.12 / WeTek Play 1)

Lekki ekran startowy HDMI dla OpenWrt napisany w C bezposrednio na stosie
**DRM/KMS (dumb buffer `ARGB8888`) + Cairo + FreeType + libpng + evdev + HDMI-CEC (`/dev/cec0`) + libjson-c**:

- zero dodatkowych bibliotek graficznych ponad to, co juz jest w `diffconfig_WeTekPlay_2512`
  (bez SDL2, X11, Wayland i bez uruchamiania GPU Mali-400 na postoju),
- autodetekcja wyjscia HDMI (`meson` na `/dev/dri/card1`, omija `card0 = lima`),
- wymuszenie `DRM_FORMAT_ARGB8888` wymaganego przez OSD1 na Meson6,
- natywna obsluga pilota TV przez `/dev/cec0` (`<linux/cec.h>`, `Active Source` dla Sony BRAVIA,
  klawisze Lewo/Prawo/Gora/Dol/OK/Back/1-6) oraz klawiatury/pilota IR przez `/dev/input/event*`,
- gorna belka z `ubus` (`WAN`/`LAN`), temperatura `soc-thermal` z ostrzezeniem kolorami
  (`>= 75 C` pomaranczowy, `>= 90 C` czerwony), `loadavg`, `RAM` i zegarem,
- 3 kafelki:
  - **KODI** (uruchamiany jak w `kodi.init` + czekanie na zwolnienie DRM przez `kodi-gbm`),
  - **ENIGMA2** (konfigurowalny skrypt `/etc/hdmi-launcher/enigma2.sh`, w `conffiles`),
  - **STATYSTYKI** (modal z 6 wykresami PNG z `hdmi-gen-rrd.sh`: `Siec`, `Temp`, `CPU`, `MHz`,
    `RAM`, `Load` przelaczane Lewo/Prawo lub 1-6, oraz 3 zakresy `2h`/`24h`/`7 dni` Gora/Dol;
    zgodny z `rrdtool1` 1.0.50: `--imgformat PNG`, kolory 6-cyfrowe `#RRGGBB`).

## 1. Wgranie pakietu do drzewa OpenWrt 25.12 na `serveropenwrt`

```powershell
scp -r D:\git\MojeRepo\openwrt\wetek-play\package-hdmi-launcher kofec@192.168.1.47:~/openwrt_2512/package/hdmi-launcher
```

## 2. Wybor pakietow w `diffconfig_WeTekPlay_2512` / `.config`

Wszystkie wpisy sa na stale dodane w `openwrt/diffconfig_WeTekPlay_2512`:

```ini
CONFIG_PACKAGE_hdmi-launcher=y
CONFIG_PACKAGE_luci-app-statistics=y
CONFIG_PACKAGE_collectd=y
CONFIG_PACKAGE_collectd-mod-cpu=y
CONFIG_PACKAGE_collectd-mod-cpufreq=y
CONFIG_PACKAGE_collectd-mod-interface=y
CONFIG_PACKAGE_collectd-mod-iwinfo=y
CONFIG_PACKAGE_collectd-mod-load=y
CONFIG_PACKAGE_collectd-mod-memory=y
CONFIG_PACKAGE_collectd-mod-network=y
CONFIG_PACKAGE_collectd-mod-rrdtool=y
CONFIG_PACKAGE_collectd-mod-sensors=y
CONFIG_PACKAGE_collectd-mod-thermal=y
CONFIG_PACKAGE_libltdl=y
CONFIG_PACKAGE_librrd1=y
CONFIG_PACKAGE_lm-sensors=y
CONFIG_PACKAGE_rrdtool1=y
```

Kompilacja pojedynczego pakietu bez grafu zaleznosci jadra (`~/openwrt_2512` na `serveropenwrt`):

```sh
cd ~/openwrt_2512
export PATH=$PWD/staging_dir/host/bin:$PWD/staging_dir/hostpkg/bin:$PATH
make -C package/hdmi-launcher TOPDIR=$PWD clean compile V=s
```

## 3. Wdrozenie na WeTek Play 1 (glibc, offline `--no-network`)

```powershell
scp -O -r D:\git\wetek_hdmi_apks root@192.168.1.215:/tmp/hdmi_apks
ssh root@192.168.1.215 'apk add --allow-untrusted --no-network /tmp/hdmi_apks/*.apk'
ssh root@192.168.1.215 'uci set luci_statistics.collectd_rrdtool.backup=1; uci set luci_statistics.collectd_thermal.enable=1; uci commit luci_statistics; /etc/init.d/luci_statistics enable; /etc/init.d/luci_statistics restart'
ssh root@192.168.1.215 '/etc/init.d/kodi disable && /etc/init.d/hdmi-ui enable && /etc/init.d/hdmi-ui start'
```

Akcje kafelka **ENIGMA2** mozna dostosowac w `/etc/hdmi-launcher/enigma2.sh`
(plik w `conffiles`, przezywa `sysupgrade`).
