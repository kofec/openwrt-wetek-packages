include $(TOPDIR)/rules.mk

PKG_NAME:=libudfread
PKG_VERSION:=1.1.2
PKG_RELEASE:=1

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://code.videolan.org/videolan/libudfread.git
PKG_SOURCE_VERSION:=1.1.2
PKG_HASH:=skip

PKG_LICENSE:=LGPL-2.1-or-later
PKG_FIXUP:=autoreconf
PKG_INSTALL:=1

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/autotools.mk

define Package/libudfread
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=UDF reader library
  DEPENDS:=+libstdcpp
endef

define Build/InstallDev
	$(CP) $(PKG_INSTALL_DIR)/* $(1)/
endef

define Package/libudfread/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libudfread.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,libudfread))
