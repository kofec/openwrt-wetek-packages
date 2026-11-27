include $(TOPDIR)/rules.mk

PKG_NAME:=exiv2
PKG_VERSION:=0.28.5
PKG_RELEASE:=1

PKG_SOURCE:=$(PKG_NAME)-$(PKG_VERSION).tar.gz
PKG_SOURCE_URL:=https://codeload.github.com/Exiv2/exiv2/tar.gz/refs/tags/v$(PKG_VERSION)?
PKG_HASH:=skip

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/exiv2
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Image metadata library
  DEPENDS:=+zlib +libstdcpp
endef

CMAKE_OPTIONS += \
	-DBUILD_SHARED_LIBS=ON \
	-DEXIV2_ENABLE_PNG=ON \
	-DEXIV2_ENABLE_XMP=OFF \
	-DEXIV2_ENABLE_EXTERNAL_XMP=OFF \
	-DEXIV2_ENABLE_BROTLI=OFF \
	-DEXIV2_ENABLE_INIH=OFF \
	-DEXIV2_ENABLE_WEBREADY=OFF \
	-DEXIV2_ENABLE_CURL=OFF \
	-DEXIV2_ENABLE_NLS=OFF \
	-DEXIV2_ENABLE_LENSDATA=OFF \
	-DEXIV2_ENABLE_BMFF=ON \
	-DEXIV2_BUILD_SAMPLES=OFF \
	-DEXIV2_BUILD_EXIV2_COMMAND=OFF \
	-DEXIV2_BUILD_UNIT_TESTS=OFF \
	-DEXIV2_BUILD_DOC=OFF

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig $(1)/usr/lib/cmake
	$(CP) $(PKG_INSTALL_DIR)/usr/include/exiv2 $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libexiv2*.so* $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/exiv2.pc $(1)/usr/lib/pkgconfig/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/cmake/exiv2 $(1)/usr/lib/cmake/
endef

define Package/exiv2/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libexiv2*.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,exiv2))
