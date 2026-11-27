include $(TOPDIR)/rules.mk

PKG_NAME:=libdvbsipp
PKG_VERSION:=0.3.9
PKG_RELEASE:=1

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/mtdcr/libdvbsi.git
PKG_SOURCE_VERSION:=515a1b65618324198fbeb8a5c8e3bf1caad7ffa6
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=LGPL-2.1-only
PKG_FIXUP:=autoreconf
PKG_INSTALL:=1
PKG_BUILD_PARALLEL:=1

include $(INCLUDE_DIR)/package.mk

define Package/libdvbsipp
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=C++ parsing library for DVB Service Information (SI/PSI)
  URL:=https://github.com/mtdcr/libdvbsi
  DEPENDS:=+libstdcpp
endef

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig
	$(CP) $(PKG_INSTALL_DIR)/usr/include/dvbsi++ $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libdvbsi++.* $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/libdvbsi++.pc $(1)/usr/lib/pkgconfig/
endef

define Package/libdvbsipp/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libdvbsi++.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,libdvbsipp))
