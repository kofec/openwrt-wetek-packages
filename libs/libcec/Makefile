include $(TOPDIR)/rules.mk

PKG_NAME:=libcec
PKG_VERSION:=6.0.2
PKG_RELEASE:=2

PKG_SOURCE:=libcec-$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://github.com/Pulse-Eight/libcec/archive/refs/tags/
PKG_HASH:=skip

PKG_BUILD_DIR:=$(BUILD_DIR)/libcec-libcec-$(PKG_VERSION)
PKG_BUILD_DEPENDS:=p8-platform
CMAKE_INSTALL:=1

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/libcec
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=USB/SoC HDMI CEC communication library
  URL:=https://libcec.pulse-eight.com/
  DEPENDS:=+libstdcpp +libp8-platform +libudev-zero
endef

CMAKE_OPTIONS += \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DBUILD_SHARED_LIBS=ON \
	-DSKIP_PYTHON_WRAPPER=ON \
	-DHAVE_LINUX_API=ON \
	-DHAVE_P8_PLATFORM=ON \
	-DHAVE_EXYNOS_API=OFF \
	-DHAVE_TDA995X_API=OFF \
	-DHAVE_AOCEC_API=OFF \
	-DHAVE_RPI_API=OFF \
	-DHAVE_DRM_API=OFF \
	-DP8_PLATFORM_INCLUDE_DIRS=$(STAGING_DIR)/usr/include/p8-platform \
	-DP8_PLATFORM_LIBRARIES=$(STAGING_DIR)/usr/lib/libp8-platform.so

define Package/libcec/install
	$(INSTALL_DIR) $(1)/usr/lib $(1)/usr/bin
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libcec.so* $(1)/usr/lib/
	$(INSTALL_BIN) $(PKG_INSTALL_DIR)/usr/bin/cec-client* $(1)/usr/bin/ || true
endef

$(eval $(call BuildPackage,libcec))
