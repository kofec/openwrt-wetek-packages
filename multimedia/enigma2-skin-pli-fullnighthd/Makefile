include $(TOPDIR)/rules.mk

PKG_NAME:=enigma2-skin-pli-fullnighthd
PKG_VERSION:=2026.11
PKG_RELEASE:=1

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/littlesat/skin-PLiHD.git
PKG_SOURCE_VERSION:=220a1dca09308037dd11b6d1092e2d54261ee924
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=GPL-2.0-or-later

include $(INCLUDE_DIR)/package.mk

define Package/enigma2-skin-pli-fullnighthd
  SECTION:=multimedia
  CATEGORY:=Multimedia
  TITLE:=OpenPLi PLi-FullNightHD 1920x1080 skin for Enigma2
  URL:=https://github.com/littlesat/skin-PLiHD
  PKGARCH:=all
  DEPENDS:=+enigma2
endef

define Package/enigma2-skin-pli-fullnighthd/description
  Modern dark FullHD (1920x1080) OpenPLi skin (PLi-FullNightHD) for Enigma2.
  Runs 1:1 native 1080p on WeTek Play DRM/KMS OSD1 without CPU scaling.
endef

define Build/Compile
endef

define Package/enigma2-skin-pli-fullnighthd/install
	$(INSTALL_DIR) $(1)/usr/share/enigma2
	$(CP) $(PKG_BUILD_DIR)/usr/share/enigma2/PLi-FullNightHD $(1)/usr/share/enigma2/
endef

$(eval $(call BuildPackage,enigma2-skin-pli-fullnighthd))
