include $(TOPDIR)/rules.mk

PKG_NAME:=crossguid
PKG_VERSION:=2022.09.26
PKG_RELEASE:=1

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/xbmc/crossguid.git
PKG_SOURCE_VERSION:=528403effd181cef142f9bc9386ce9a62c8daf52
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=MIT

include $(INCLUDE_DIR)/package.mk

define Package/crossguid
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Lightweight cross platform C++ UUID library
  DEPENDS:=+libuuid +libstdcpp
endef

define Build/Compile
	$(TARGET_CXX) $(TARGET_CXXFLAGS) $(TARGET_CPPFLAGS) \
		-std=c++11 -DGUID_LIBUUID -I$(PKG_BUILD_DIR) \
		-c $(PKG_BUILD_DIR)/guid.cpp -o $(PKG_BUILD_DIR)/guid.o
	$(TARGET_AR) rcs $(PKG_BUILD_DIR)/libcrossguid.a $(PKG_BUILD_DIR)/guid.o
endef

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/cmake/crossguid
	$(CP) $(PKG_BUILD_DIR)/guid.h $(1)/usr/include/
	$(CP) $(PKG_BUILD_DIR)/libcrossguid.a $(1)/usr/lib/
	$(CP) $(PKG_BUILD_DIR)/cmake/crossguid-config.cmake $(1)/usr/lib/cmake/crossguid/
endef

define Package/crossguid/install
	:
endef

$(eval $(call BuildPackage,crossguid))
