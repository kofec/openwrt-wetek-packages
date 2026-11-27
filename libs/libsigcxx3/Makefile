include $(TOPDIR)/rules.mk

PKG_NAME:=libsigcxx3
PKG_VERSION:=3.6.0
PKG_RELEASE:=1

PKG_SOURCE:=libsigc++-$(PKG_VERSION).tar.xz
PKG_SOURCE_URL:=@GNOME/libsigc++/3.6
PKG_HASH:=c3d23b37dfd6e39f2e09f091b77b1541fbfa17c4f0b6bf5c89baef7229080e17
PKG_BUILD_DIR:=$(BUILD_DIR)/libsigc++-$(PKG_VERSION)

PKG_LICENSE:=LGPL-3.0-or-later
PKG_BUILD_PARALLEL:=1

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/meson.mk

define Package/libsigcxx3
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Typesafe callback system for standard C++ (ABI 3.0)
  URL:=https://libsigcplusplus.github.io/libsigcplusplus/
  DEPENDS:=+libstdcpp
endef

MESON_ARGS += \
	-Dbuild-documentation=false \
	-Dbuild-examples=false \
	-Dbuild-tests=false \
	-Dbenchmark=false

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig
	$(CP) $(PKG_INSTALL_DIR)/usr/include/sigc++-3.0 $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/sigc++-3.0 $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libsigc-3.0.* $(1)/usr/lib/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/sigc++-3.0.pc $(1)/usr/lib/pkgconfig/
endef

define Package/libsigcxx3/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libsigc-3.0.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,libsigcxx3))
