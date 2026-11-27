include $(TOPDIR)/rules.mk

PKG_NAME:=enigma2-plugin-openwebif
PKG_VERSION:=2026.05.15
PKG_RELEASE:=1

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/E2OpenPlugins/e2openplugin-OpenWebif.git
PKG_SOURCE_VERSION:=e46534fb6696cb33eb36ed9982d9e5db1bd8a31e
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=GPL-2.0-or-later
PKG_BUILD_DEPENDS:=gettext-full/host

include $(INCLUDE_DIR)/package.mk

define Package/enigma2-plugin-openwebif
  SECTION:=multimedia
  CATEGORY:=Multimedia
  TITLE:=OpenWebif web interface for Enigma2 (port 8000)
  URL:=https://github.com/E2OpenPlugins/e2openplugin-OpenWebif
  DEPENDS:=+enigma2 +python3-cheetah +python3-twisted +python3-six \
	+python3-pyopenssl +python3-email +python3-urllib +python3-xml
  PKGARCH:=all
endef

define Package/enigma2-plugin-openwebif/description
  OpenWebif for Enigma2 on WeTek Play 1: Python 3.13 fixes (no "imp",
  "crypt", "spwd") and HTTP on port 8000 (80 is LuCI, 8080 Domoticz).
  The Cheetah templates are compiled on the box after installation.
endef

define Build/Compile
	for po in $(PKG_BUILD_DIR)/locale/pl.po; do \
		lang=$$$$(basename $$$$po .po); \
		mkdir -p $(PKG_BUILD_DIR)/plugin/locale/$$$$lang/LC_MESSAGES; \
		msgfmt -o $(PKG_BUILD_DIR)/plugin/locale/$$$$lang/LC_MESSAGES/OpenWebif.mo $$$$po; \
	done
endef

define Package/enigma2-plugin-openwebif/install
	$(INSTALL_DIR) $(1)/usr/lib/enigma2/python/Plugins/Extensions
	$(CP) $(PKG_BUILD_DIR)/plugin $(1)/usr/lib/enigma2/python/Plugins/Extensions/OpenWebif
endef

define Package/enigma2-plugin-openwebif/postinst
#!/bin/sh
[ -n "$${IPKG_INSTROOT}" ] && exit 0
python3 -m Cheetah.CheetahWrapper compile --nobackup --iext=.tmpl -R \
	/usr/lib/enigma2/python/Plugins/Extensions/OpenWebif/controllers/views/ >/dev/null 2>&1 || \
	echo "OpenWebif: template compilation failed, the plugin falls back to .tmpl"
exit 0
endef

$(eval $(call BuildPackage,enigma2-plugin-openwebif))
