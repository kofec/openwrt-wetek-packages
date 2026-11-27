include $(TOPDIR)/rules.mk

PKG_NAME:=libcdio
PKG_VERSION:=2.1.0
PKG_RELEASE:=1

PKG_SOURCE:=$(PKG_NAME)-$(PKG_VERSION).tar.bz2
PKG_SOURCE_URL:=https://mirrors.kernel.org/gnu/libcdio/ https://ftpmirror.gnu.org/gnu/libcdio/
PKG_HASH:=skip

PKG_INSTALL:=1

include $(INCLUDE_DIR)/package.mk

define Package/libcdio
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=GNU Compact Disc Input and Control Library
endef

TARGET_CFLAGS += -Wno-incompatible-pointer-types -Wno-implicit-function-declaration

CONFIGURE_ARGS += \
	--disable-static \
	--enable-shared \
	--disable-cxx \
	--disable-cpp-progs \
	--disable-example-progs \
	--disable-cddb \
	--disable-vcd-info \
	--without-cd-drive \
	--without-cd-info \
	--without-cd-read \
	--without-cdda-player \
	--without-iso-info \
	--without-iso-read

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig
	$(CP) $(PKG_INSTALL_DIR)/usr/include/cdio $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/lib{cdio,iso9660,udf}*.so* $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/*.pc $(1)/usr/lib/pkgconfig/
endef

define Package/libcdio/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/lib{cdio,iso9660,udf}*.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,libcdio))
