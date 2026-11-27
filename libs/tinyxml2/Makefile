include $(TOPDIR)/rules.mk

PKG_NAME:=tinyxml2
PKG_VERSION:=10.0.0
PKG_RELEASE:=1

PKG_SOURCE:=$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://github.com/leethomason/tinyxml2/archive/refs/tags/
PKG_HASH:=skip

PKG_LICENSE:=Zlib

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/tinyxml2
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Simple, small, efficient C++ XML parser
  DEPENDS:=+libstdcpp
endef

CMAKE_OPTIONS += \
	-DBUILD_SHARED_LIBS=ON \
	-Dtinyxml2_BUILD_TESTING=OFF

define Build/InstallDev
	$(CP) $(PKG_INSTALL_DIR)/* $(1)/
endef

define Package/tinyxml2/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libtinyxml2*.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,tinyxml2))
