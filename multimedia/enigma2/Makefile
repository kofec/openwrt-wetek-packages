include $(TOPDIR)/rules.mk

PKG_NAME:=enigma2
PKG_VERSION:=2026.11
PKG_RELEASE:=19

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/OpenPLi/enigma2.git
PKG_SOURCE_VERSION:=91d32b5c2d4223e4b8f6410dac933bc04200c762
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=GPL-2.0-only
PKG_BUILD_DEPENDS:=swig/host
PKG_FIXUP:=autoreconf
PKG_INSTALL:=1
PKG_BUILD_PARALLEL:=1

include $(INCLUDE_DIR)/package.mk
$(call include_mk, python3-package.mk)

PYTHON3_VER:=$(if $(PYTHON3_VERSION),$(PYTHON3_VERSION),3.13)

define Package/enigma2
  SECTION:=multimedia
  CATEGORY:=Multimedia
  TITLE:=OpenPLi Enigma2 GUI with DRM/KMS ARGB8888 backend (WeTek Play)
  URL:=https://github.com/OpenPLi/enigma2
  DEPENDS:=+libstdcpp +libatomic +libpthread +librt +USE_GLIBC:libcrypt-compat \
	+libfreetype +fribidi +glib2 +libdvbsipp +libpng +libxml2 \
	+libsigcxx3 +libopenssl +libjpeg-turbo +giflib +libdrm \
	+libudfread +alsa-lib +libffmpeg-full \
	+python3 +python3-base +python3-light +python3-codecs \
	+python3-ctypes +python3-email +python3-logging \
	+python3-multiprocessing +python3-openssl +python3-sqlite3 \
	+python3-urllib +python3-xml +python3-twisted \
	+python3-six +python3-pillow
endef

define Package/enigma2/description
  OpenPLi Enigma2 (scarthgap, Python 3) compiled natively for OpenWrt 25.12
  musl on WeTek Play 1 with a direct DRM/KMS ARGB8888 framebuffer backend
  on /dev/dri/card1 (OSD1 plane 35, leaving VD1 plane 38 ready for zero-copy
  video). Live TV from the fallback tuner and IPTV streams play through
  FFmpeg: V4L2 M2M decoding to DRM PRIME buffers on VD1, ALSA audio.
endef

CONFIGURE_VARS += \
	PYTHON="$(STAGING_DIR_HOSTPKG)/bin/python3" \
	PYTHON_VERSION="$(PYTHON3_VER)" \
	PYTHON_CPPFLAGS="-I$(STAGING_DIR)/usr/include/python$(PYTHON3_VER)" \
	PYTHON_LIBS="-L$(STAGING_DIR)/usr/lib -lpython$(PYTHON3_VER)" \
	PYTHON_EXTRA_LIBS="-lpthread -ldl -lm" \
	PYTHON_EXTRA_LDFLAGS="" \
	PYTHON_SITE_PKG="/usr/lib/python$(PYTHON3_VER)/site-packages" \
	PYTHON_PLATFORM_SITE_PKG="/usr/lib/python$(PYTHON3_VER)/site-packages" \
	SWIG="$(STAGING_DIR_HOSTPKG)/bin/swig"

CONFIGURE_ARGS += \
	--with-boxtype=wetekplay \
	--without-tuxtxt \
	--without-avahi \
	--with-drmfb \
	--with-drmprimeplayer \
	--with-alsa \
	--with-alsacard=hw:0 \
	--without-libsdl \
	--without-libxine \
	--without-po \
	--with-alphablendingacceleration=never

TARGET_CXXFLAGS += -std=c++17
# musl gives threads 128 KB of stack unless PT_GNU_STACK says otherwise;
# avformat_find_stream_info() and the FFmpeg decoders in the player threads
# need more (same as Kodi)
TARGET_LDFLAGS += -Wl,-z,stack-size=2097152

define Package/enigma2/conffiles
/etc/enigma2/
endef

define Package/enigma2/install
	$(INSTALL_DIR) $(1)/usr/bin $(1)/usr/lib/enigma2 $(1)/usr/share/enigma2/po $(1)/usr/share/fonts $(1)/usr/share/meta $(1)/etc/enigma2 $(1)/media
	$(INSTALL_BIN) $(PKG_INSTALL_DIR)/usr/bin/enigma2 $(1)/usr/bin/
	$(INSTALL_BIN) ./files/enigma2-wetek.sh $(1)/usr/bin/
	$(INSTALL_DATA) ./files/enigma.info $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/enigma2/python $(1)/usr/lib/enigma2/
	$(INSTALL_DATA) ./files/netifaces.py $(1)/usr/lib/enigma2/python/
	$(INSTALL_DIR) $(1)/usr/lib/enigma2/python/Plugins/Extensions/ExitToLauncher
	$(INSTALL_DATA) ./files/ExitToLauncher/__init__.py $(1)/usr/lib/enigma2/python/Plugins/Extensions/ExitToLauncher/
	$(INSTALL_DATA) ./files/ExitToLauncher/plugin.py $(1)/usr/lib/enigma2/python/Plugins/Extensions/ExitToLauncher/
	$(CP) $(PKG_INSTALL_DIR)/usr/share/enigma2/* $(1)/usr/share/enigma2/
	$(CP) $(PKG_INSTALL_DIR)/usr/share/fonts/* $(1)/usr/share/fonts/
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/data/fonts/tuxtxt.ttf $(1)/usr/share/fonts/
	rm -rf $(1)/usr/share/enigma2/po/*
	$(CP) $(PKG_INSTALL_DIR)/usr/share/enigma2/po/en $(1)/usr/share/enigma2/po/
	$(CP) $(PKG_INSTALL_DIR)/usr/share/enigma2/po/pl $(1)/usr/share/enigma2/po/
	if [ -f "$(PKG_INSTALL_DIR)/usr/share/meta/index-enigma2.xml" ]; then \
		$(CP) $(PKG_INSTALL_DIR)/usr/share/meta/index-enigma2.xml $(1)/usr/share/meta/; \
	fi
endef

$(eval $(call BuildPackage,enigma2))
