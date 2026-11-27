include $(TOPDIR)/rules.mk

PKG_NAME:=p8-platform
PKG_VERSION:=2.1.0.1
PKG_RELEASE:=1

PKG_SOURCE:=p8-platform-$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://github.com/Pulse-Eight/platform/archive/refs/tags/
PKG_HASH:=skip

PKG_BUILD_DIR:=$(BUILD_DIR)/platform-p8-platform-$(PKG_VERSION)
CMAKE_INSTALL:=1

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/libp8-platform
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Pulse-Eight platform support library
  DEPENDS:=+libstdcpp +libpthread +librt
endef

CMAKE_OPTIONS += \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DBUILD_SHARED_LIBS=ON

define Package/libp8-platform/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libp8-platform.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,libp8-platform))
