include $(TOPDIR)/rules.mk

PKG_NAME:=hdmi-launcher
PKG_VERSION:=1.0
PKG_RELEASE:=12

PKG_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-$(PKG_VERSION)

include $(INCLUDE_DIR)/package.mk

define Package/hdmi-launcher
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=OpenWrt HDMI DRM/Cairo Launcher (WeTek Play / Amlogic)
  DEPENDS:=+libdrm +libcairo +libfreetype +libpng +libjson-c
endef

define Package/hdmi-launcher/description
  Lekki ekran startowy HDMI dla OpenWrt oparty bezposrednio o DRM/KMS (dumb buffer
  ARGB8888 dla Meson6), Cairo, FreeType, libpng i evdev (bez X11/Wayland/SDL2 i bez
  obciazania GPU). Przekazuje wylacznosc DRM Master do Kodi lub skryptu Enigma2 oraz
  wyswietla telemetrie OpenWrt i wykresy rrdtool/collectd.
endef

define Package/hdmi-launcher/conffiles
/etc/hdmi-launcher/enigma2.sh
/etc/hdmi-launcher/lang
/etc/config/hdmi-ui
endef

define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
	$(CP) ./src/* $(PKG_BUILD_DIR)/
endef

define Build/Compile
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) \
		-Wall -Wextra \
		-I$(STAGING_DIR)/usr/include/libdrm \
		-I$(STAGING_DIR)/usr/include/cairo \
		-I$(STAGING_DIR)/usr/include/freetype2 \
		-I$(STAGING_DIR)/usr/include/json-c \
		$(PKG_BUILD_DIR)/hdmi-launcher.c \
		-o $(PKG_BUILD_DIR)/hdmi-launcher \
		$(TARGET_LDFLAGS) -ldrm -lcairo -lfreetype -lpng -ljson-c -lm
endef

define Package/hdmi-launcher/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/hdmi-launcher $(1)/usr/bin/
	$(INSTALL_BIN) ./files/hdmi-session-manager $(1)/usr/bin/
	$(INSTALL_BIN) ./files/hdmi-gen-rrd.sh $(1)/usr/bin/

	$(INSTALL_DIR) $(1)/etc/hdmi-launcher
	$(INSTALL_BIN) ./files/enigma2.sh $(1)/etc/hdmi-launcher/

	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/hdmi-ui.init $(1)/etc/init.d/hdmi-ui

	$(INSTALL_DIR) $(1)/etc/config
	$(INSTALL_CONF) ./files/hdmi-ui.config $(1)/etc/config/hdmi-ui
endef

$(eval $(call BuildPackage,hdmi-launcher))
