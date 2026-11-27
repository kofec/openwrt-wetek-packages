include $(TOPDIR)/rules.mk

PKG_NAME:=spdlog
PKG_VERSION:=1.15.1
PKG_RELEASE:=1

PKG_SOURCE:=v$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://github.com/gabime/spdlog/archive/refs/tags/
PKG_HASH:=skip

PKG_LICENSE:=MIT
PKG_MAINTAINER:=Kodi Team

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/spdlog
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Very fast, only header/compiled C++ logging library
  DEPENDS:=+libfmt +libstdcpp
  URL:=https://github.com/gabime/spdlog
endef

CMAKE_OPTIONS += \
	-DSPDLOG_BUILD_SHARED=ON \
	-DSPDLOG_FMT_EXTERNAL=ON \
	-DSPDLOG_BUILD_EXAMPLE=OFF \
	-DSPDLOG_BUILD_TESTS=OFF \
	-DSPDLOG_BUILD_BENCH=OFF

define Build/InstallDev
	$(CP) $(PKG_INSTALL_DIR)/* $(1)/
endef

define Package/spdlog/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libspdlog*.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,spdlog))
