include $(TOPDIR)/rules.mk

PKG_NAME:=enigma2-plugin-systemplugins-wetekcec
PKG_VERSION:=1.0.0
PKG_RELEASE:=1

PKG_LICENSE:=GPL-2.0-or-later

include $(INCLUDE_DIR)/package.mk

define Package/enigma2-plugin-systemplugins-wetekcec
  SECTION:=multimedia
  CATEGORY:=Multimedia
  TITLE:=WeTek CEC control plugin for Enigma2
  PKGARCH:=all
  DEPENDS:=+enigma2
endef

define Package/enigma2-plugin-systemplugins-wetekcec/description
  User-configurable HDMI-CEC controller for Enigma2 on WeTek Play 1:
  event-to-action rules for projector HDMI hotplug and CEC messages,
  CEC remote power keys, box standby/wakeup actions, Yamaha AVR volume
  forwarding, live CEC status screen, and /tmp/wetekcec.log.
  Defaults to disabled and no-op on installation.
endef

define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
endef

define Build/Compile
endef

define Package/enigma2-plugin-systemplugins-wetekcec/install
	$(INSTALL_DIR) $(1)/usr/lib/enigma2/python/Plugins/SystemPlugins/WeTekCEC
	$(INSTALL_DATA) ./files/__init__.py $(1)/usr/lib/enigma2/python/Plugins/SystemPlugins/WeTekCEC/
	$(INSTALL_DATA) ./files/cec_core.py $(1)/usr/lib/enigma2/python/Plugins/SystemPlugins/WeTekCEC/
	$(INSTALL_DATA) ./files/plugin.py $(1)/usr/lib/enigma2/python/Plugins/SystemPlugins/WeTekCEC/
endef

$(eval $(call BuildPackage,enigma2-plugin-systemplugins-wetekcec))
