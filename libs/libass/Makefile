include $(TOPDIR)/rules.mk

PKG_NAME:=libass
PKG_VERSION:=0.17.3
PKG_RELEASE:=1

PKG_SOURCE:=$(PKG_NAME)-$(PKG_VERSION).tar.xz
PKG_SOURCE_URL:=https://github.com/libass/libass/releases/download/$(PKG_VERSION)/
PKG_HASH:=skip

PKG_FIXUP:=autoreconf
PKG_INSTALL:=1
PKG_BUILD_PARALLEL:=1

include $(INCLUDE_DIR)/package.mk

define Package/libass
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Portable subtitle renderer for the ASS/SSA format
  URL:=https://github.com/libass/libass
  DEPENDS:=+libfreetype +fribidi +harfbuzz
endef

CONFIGURE_ARGS += \
	--disable-asm \
	--disable-test \
	--disable-profile

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include/ass
	$(CP) $(PKG_INSTALL_DIR)/usr/include/ass/* $(1)/usr/include/ass/
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libass.* $(1)/usr/lib/
	$(INSTALL_DIR) $(1)/usr/lib/pkgconfig
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/libass.pc $(1)/usr/lib/pkgconfig/
endef

define Package/libass/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libass.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,libass))
