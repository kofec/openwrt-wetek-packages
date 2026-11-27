include $(TOPDIR)/rules.mk

PKG_NAME:=fstrcmp
PKG_VERSION:=0.7.1
PKG_RELEASE:=1

PKG_SOURCE:=$(PKG_NAME)_0.7.D001.orig.tar.gz
PKG_SOURCE_URL:=https://deb.debian.org/debian/pool/main/f/fstrcmp/
PKG_HASH:=skip

PKG_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-0.7.D001
PKG_INSTALL:=1

include $(INCLUDE_DIR)/package.mk

define Package/fstrcmp
  SECTION:=libs
  CATEGORY:=Libraries
  TITLE:=Fuzzy string comparison library
endef

FSTRCMP_SRCS := \
	lib/ac/string.c lib/downcase.c lib/fmemcmp.c lib/fmemcmpi.c \
	lib/fstrcasecmp.c lib/fstrcasecmpi.c lib/fstrcmp.c lib/fstrcmpi.c \
	lib/fstrcoll.c lib/fstrcolli.c lib/fwcscmp.c lib/fwcscmpi.c \
	lib/mbs_to_wcs.c lib/nmalloc.c lib/program_name.c lib/version.c \
	lib/version_print.c

define Build/Compile
	( cd $(PKG_BUILD_DIR) && \
		$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -I. -fPIC -shared \
			-Wl,-soname,libfstrcmp.so.0 $(TARGET_LDFLAGS) \
			$(FSTRCMP_SRCS) -o libfstrcmp.so.0.6.0 )
endef

define Build/Install
	$(INSTALL_DIR) $(PKG_INSTALL_DIR)/usr/include $(PKG_INSTALL_DIR)/usr/lib/pkgconfig
	$(INSTALL_DATA) $(PKG_BUILD_DIR)/lib/fstrcmp.h $(PKG_INSTALL_DIR)/usr/include/
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/libfstrcmp.so.0.6.0 $(PKG_INSTALL_DIR)/usr/lib/
	ln -sf libfstrcmp.so.0.6.0 $(PKG_INSTALL_DIR)/usr/lib/libfstrcmp.so.0
	ln -sf libfstrcmp.so.0.6.0 $(PKG_INSTALL_DIR)/usr/lib/libfstrcmp.so
	printf 'prefix=/usr\nexec_prefix=/usr\nlibdir=/usr/lib\nincludedir=/usr/include\n\nName: fstrcmp\nDescription: Fuzzy string comparison library\nVersion: 0.7.1\nLibs: -L/usr/lib -lfstrcmp\nCflags: -I/usr/include\n' > $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/fstrcmp.pc
endef

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include $(1)/usr/lib/pkgconfig
	$(INSTALL_DATA) $(PKG_INSTALL_DIR)/usr/include/fstrcmp.h $(1)/usr/include/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libfstrcmp.so* $(1)/usr/lib/
	$(INSTALL_DATA) $(PKG_INSTALL_DIR)/usr/lib/pkgconfig/fstrcmp.pc $(1)/usr/lib/pkgconfig/
endef

define Package/fstrcmp/install
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/libfstrcmp.so* $(1)/usr/lib/
endef

$(eval $(call BuildPackage,fstrcmp))
