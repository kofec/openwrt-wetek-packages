include $(TOPDIR)/rules.mk

PKG_NAME:=tinyxml
PKG_VERSION:=2.6.2
PKG_RELEASE:=1

PKG_SOURCE:=$(PKG_NAME)_$(PKG_VERSION).orig.tar.gz
PKG_SOURCE_URL:=https://deb.debian.org/debian/pool/main/t/tinyxml/
PKG_HASH:=skip

PKG_BUILD_DIR:=$(BUILD_DIR)/tinyxml
PKG_INSTALL:=1

include $(INCLUDE_DIR)/package.mk

define Package/tinyxml
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Simple, small, C++ XML parser
  DEPENDS:=+libstdcpp
endef

TIXML_SRCS := tinyxml.cpp tinyxmlparser.cpp tinyxmlerror.cpp tinystr.cpp

define Build/Compile
	( cd $(PKG_BUILD_DIR) && \
		$(TARGET_CXX) $(TARGET_CXXFLAGS) $(TARGET_CPPFLAGS) -DTIXML_USE_STL -fPIC -shared \
			-Wl,-soname,libtinyxml.so.0 $(TARGET_LDFLAGS) \
			$(TIXML_SRCS) -o libtinyxml.so.0.2.6.2 )
endef

define Build/Install
	$(INSTALL_DIR) $(PKG_INSTALL_DIR)/usr/include $(PKG_INSTALL_DIR)/usr/lib/pkgconfig
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/tinyxml.h $(PKG_BUILD_DIR)/tinystr.h $(PKG_INSTALL_DIR)/usr/include/
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/libtinyxml.so.0.2.6.2 $(PKG_INSTALL_DIR)/usr/lib/
	ln -sf libtinyxml.so.0.2.6.2 $(PKG_INSTALL_DIR)/usr/lib/libtinyxml.so.0
	ln -sf libtinyxml.so.0.2.6.2 $(PKG_INSTALL_DIR)/usr/lib/libtinyxml.so
	printf 'prefix=/usr\nexec_prefix=/usr\nlibdir=/usr/lib\nincludedir=/usr/include\n\nName: TinyXml\nDescription: Simple, small, C++ XML parser\nVersion: 2.6.2\nLibs: -L/usr/lib -ltinyxml\nCflags: -I/usr/include -DTIXML_USE_STL\n' > $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/tinyxml.pc
endef

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig
	$(INSTALL_DATA) $(PKG_INSTALL_DIR)/usr/include/*.h $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libtinyxml.so* $(1)/usr/lib/
	$(INSTALL_DATA) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/tinyxml.pc $(1)/usr/lib/pkgconfig/
endef

define Package/tinyxml/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libtinyxml.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,tinyxml))
