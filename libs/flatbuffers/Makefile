include $(TOPDIR)/rules.mk

PKG_NAME:=flatbuffers
PKG_VERSION:=23.3.3
PKG_RELEASE:=1

PKG_SOURCE:=v$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://github.com/google/flatbuffers/archive/refs/tags/
PKG_HASH:=skip

PKG_LICENSE:=Apache-2.0

include $(INCLUDE_DIR)/host-build.mk
include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/flatbuffers
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Memory Efficient Serialization Library
  DEPENDS:=+libstdcpp
endef

CMAKE_HOST_OPTIONS += \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DFLATBUFFERS_BUILD_TESTS=OFF \
	-DFLATBUFFERS_BUILD_FLATC=ON \
	-DFLATBUFFERS_BUILD_FLATHASH=OFF

CMAKE_OPTIONS += \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DFLATBUFFERS_BUILD_TESTS=OFF \
	-DFLATBUFFERS_BUILD_FLATC=OFF \
	-DFLATBUFFERS_BUILD_FLATHASH=OFF

define Host/Install
	$(INSTALL_DIR) $(STAGING_DIR_HOST)/bin
	$(CP) $(HOST_BUILD_DIR)/flatc $(STAGING_DIR_HOST)/bin/
endef

define Build/InstallDev
	$(CP) $(PKG_INSTALL_DIR)/* $(1)/
endef

define Package/flatbuffers/install
	:
endef

$(eval $(call HostBuild))
$(eval $(call BuildPackage,flatbuffers))
