# OpenWrt WeTek Play 1 Packages (`openwrt-25.12`)

Additional OpenWrt 25.12 package feed for **WeTek Play 1 (Amlogic AML8726-MX / Meson6)** with hardware-accelerated video decoding (`meson_vdec` V4L2 M2M → DRM PRIME → VD1 zero-copy overlay), **Kodi 21.3-Omega**, **OpenPLi Enigma2**, and **HDMI Launcher**.

Designed to be used together with the [`kofec/openwrt`](https://github.com/kofec/openwrt/tree/openwrt-25.12-wetek-play) (`openwrt-25.12-wetek-play` branch).

## Included Packages

### Multimedia (`multimedia/`)
- **`ffmpeg`** (`6.1.4-r10`) — overrides upstream `packages` feed with `libdrm` + `libpostproc` enabled and `v4l2-drmprime` zero-copy support for Meson6 VD1 (`DRM_FORMAT_MOD_AMLOGIC_MESON6_SWAP64` / `AM12` + bob deinterlacing).
- **`kodi`** (`21.3-Omega`) — GBM / Mesa Lima GLES2, musl + NEON, hardware H.264/MPEG-2 decoding, ALSA HDMI audio, HDMI-CEC.
- **`kodi-pvr-vuplus`** (`21.3.2`) — Enigma2 / Vu+ PVR client addon for Kodi.
- **`enigma2`** (`OpenPLi`, Python 3) — native DRM/KMS ARGB8888 OSD backend (`/dev/dri/card1`) + FFmpeg V4L2 DRM PRIME player on VD1.
- **`enigma2-plugin-openwebif`** — OpenWebif web interface for Enigma2.
- **`enigma2-skin-pli-fullnighthd`** — PLi FullNightHD skin.

### Utilities (`utils/`)
- **`hdmi-launcher`** — lightweight DRM/KMS boot launcher on HDMI for switching between Kodi, Enigma2, and live `collectd`/`rrdtool1` system charts.

### Libraries (`libs/` & `lang/python/`)
- Kodi & Enigma2 dependencies not present (or requiring specific versions) in `openwrt-25.12`: `crossguid`, `exiv2`, `flatbuffers`, `fstrcmp`, `libass`, `libcdio`, `libcec`, `libdvbsipp`, `libsigcxx3`, `libudfread`, `p8-platform`, `pcre`, `rapidjson`, `spdlog`, `tinyxml`, `tinyxml2`, `python3-cheetah`.

## Usage

Add this feed **before** the standard `packages` feed in `feeds.conf.default` (so the patched `ffmpeg` takes precedence automatically):

```text
src-git wetek https://github.com/kofec/openwrt-wetek-packages.git;25.12
```

Then update and install feeds:

```bash
./scripts/feeds update -a
./scripts/feeds install -a
```

> **Note:** Building `kodi` requires **OpenJDK 17 or 21** (`openjdk-21-jre-headless`) on the build host in addition to the standard OpenWrt build prerequisites.
