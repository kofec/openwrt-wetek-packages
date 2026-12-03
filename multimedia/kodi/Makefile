export CMAKE_POLICY_VERSION_MINIMUM=3.5
include $(TOPDIR)/rules.mk

PKG_NAME:=kodi
PKG_VERSION:=21.3
PKG_SOURCE:=kodi-$(PKG_VERSION)-Omega.tar.zst
PKG_RELEASE:=2

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/xbmc/xbmc.git
PKG_SOURCE_VERSION:=$(PKG_VERSION)-Omega
PKG_MIRROR_HASH:=65c0759b74816c4bbb09779ae0a8a1d6cc27b12f41aa2af82e3306609dbcfbe6

CMAKE_INSTALL:=1
PKG_BUILD_PARALLEL:=1
PKG_BUILD_DEPENDS:=rapidjson

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk
$(call include_mk, python3-package.mk)

define Package/kodi
  SECTION:=multimedia
  CATEGORY:=Multimedia
  TITLE:=Kodi Media Center (GBM / Mesa Lima GLES2)
  URL:=https://kodi.tv
  DEPENDS:=+libffmpeg-full +libcdio +exiv2 +tinyxml +libpcre2 \
	+libstdcpp +libatomic +libiconv-full \
	+libdrm +libmesa-lima +bluez-libs +libcap \
	+alsa-lib +libcec +libudev-zero +libinput +xkeyboard-config \
	+libpcre +fstrcmp +libuuid \
	+libass +fribidi +harfbuzz +libfreetype \
	+libfmt +taglib +libsqlite3 +libmicrohttpd \
	+libcurl +libopenssl +libxml2 +libxslt +libexpat \
	+libjpeg-turbo +libpng +giflib +liblzo +zlib \
	+libplist +libxkbcommon +libdisplay-info \
	+spdlog +tinyxml2 +libudfread +crossguid +flatbuffers \
	+python3 +python3-sqlite3 +python3-urllib3 +python3-requests +python3-pillow
endef

ICONV_PREFIX:=$(STAGING_DIR)/usr/lib/libiconv-full
JAVA_BIN:=$(firstword $(wildcard /usr/lib/jvm/java-21-openjdk*/bin/java /usr/lib/jvm/java-1.21*-openjdk*/bin/java /usr/lib/jvm/java-17-openjdk*/bin/java) $(shell which java))

TARGET_CXXFLAGS += \
	-DTIXML_USE_STL \
	-std=c++17 \
	-DEGL_NO_X11 \
	-DMESA_EGL_NO_X11_HEADERS

# musl default thread stack size is 128 KB, which causes SIGSEGV in Python/GUI/EPG;
# match Alpine Linux Kodi (2 MB) and link against GNU libiconv-full
TARGET_LDFLAGS += \
	-Wl,-z,stack-size=2097152 \
	-L$(ICONV_PREFIX)/lib \
	-Wl,-rpath-link,$(ICONV_PREFIX)/lib

CMAKE_OPTIONS += \
	-DJava_JAVA_EXECUTABLE=$(JAVA_BIN) \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DICONV_INCLUDE_DIR=$(ICONV_PREFIX)/include \
	-DICONV_LIBRARY=$(ICONV_PREFIX)/lib/libiconv.so \
	-DIconv_INCLUDE_DIR=$(ICONV_PREFIX)/include \
	-DIconv_LIBRARY=$(ICONV_PREFIX)/lib/libiconv.so \
	-DCORE_PLATFORM_NAME=gbm \
	-DAPP_RENDER_SYSTEM=gles \
	-DWITH_ARCH=arm \
	-DWITH_CPU="cortex-a9" \
	-DENABLE_NEON=ON \
	-DENABLE_LTO=OFF \
	-DENABLE_INTERNAL_FFMPEG=OFF \
	-DFFMPEG_PATH=$(STAGING_DIR)/usr \
	-DENABLE_INTERNAL_CROSSGUID=OFF \
	-DENABLE_INTERNAL_FLATBUFFERS=OFF \
	-DENABLE_INTERNAL_FMT=OFF \
	-DENABLE_INTERNAL_FSTRCMP=OFF \
	-DENABLE_INTERNAL_RAPIDJSON=OFF \
	-DENABLE_INTERNAL_SPDLOG=OFF \
	-DENABLE_INTERNAL_TAGLIB=OFF \
	-DENABLE_INTERNAL_TINYXML2=OFF \
	-DENABLE_INTERNAL_UDFREAD=OFF \
	-DENABLE_OPENGL=OFF \
	-DENABLE_OPENGLES=ON \
	-DENABLE_VAAPI=OFF \
	-DENABLE_VDPAU=OFF \
	-DENABLE_WAYLAND=OFF \
	-DENABLE_X11=OFF \
	-DENABLE_PULSEAUDIO=OFF \
	-DENABLE_PIPEWIRE=OFF \
	-DENABLE_ALSA=ON \
	-DENABLE_CEC=ON \
	-DENABLE_UDEV=ON \
	-DENABLE_LIBINPUT=ON \
	-DENABLE_DBUS=OFF \
	-DENABLE_AVAHI=OFF \
	-DENABLE_OPTICAL=OFF \
	-DENABLE_DVDCSS=OFF \
	-DENABLE_AIRTUNES=OFF \
	-DENABLE_SMBCLIENT=OFF \
	-DENABLE_NFS=OFF \
	-DENABLE_UPNP=ON \
	-DENABLE_TESTING=OFF \
	-DPYTHON_EXECUTABLE=$(STAGING_DIR_HOSTPKG)/bin/python3 \
	-DPYTHON_INCLUDE_DIRS=$(STAGING_DIR)/usr/include/python$(PYTHON3_VERSION) \
	-DPYTHON_LIBRARIES=$(STAGING_DIR)/usr/lib/libpython$(PYTHON3_VERSION).so \
	-DWITH_JSONSCHEMABUILDER=$(PKG_BUILD_DIR)/host-tools/bin/JsonSchemaBuilder \
	-DWITH_TEXTUREPACKER=$(PKG_BUILD_DIR)/host-tools/bin/TexturePacker

define Build/Configure
	mkdir -p $(PKG_BUILD_DIR)/host-tools/bin $(PKG_BUILD_DIR)/host-tools/tp-build
	$(HOSTCXX) -std=c++17 \
		$(PKG_BUILD_DIR)/tools/depends/native/JsonSchemaBuilder/src/JsonSchemaBuilder.cpp \
		-o $(PKG_BUILD_DIR)/host-tools/bin/JsonSchemaBuilder
	( cd $(PKG_BUILD_DIR)/host-tools/tp-build && \
		env -u PKG_CONFIG_PATH -u PKG_CONFIG_LIBDIR cmake $(PKG_BUILD_DIR)/tools/depends/native/TexturePacker/src -DKODI_SOURCE_DIR=$(PKG_BUILD_DIR) -DCMAKE_MODULE_PATH=$(PKG_BUILD_DIR)/cmake/modules \
			-DCMAKE_CXX_FLAGS="-std=c++17 -DTARGET_POSIX -I$(PKG_BUILD_DIR)/xbmc/guilib" \
			-DCMAKE_INSTALL_PREFIX=$(PKG_BUILD_DIR)/host-tools && \
		$(MAKE) -j$(CONFIG_PKG_BUILD_JOBS) && \
		cp TexturePacker $(PKG_BUILD_DIR)/host-tools/bin/ )
	$(call Build/Configure/Default)
endef

define Build/InstallDev
	$(INSTALL_DIR) $(1)/usr/include/kodi $(1)/usr/lib/kodi/cmake $(1)/usr/share/kodi/cmake
	$(CP) $(PKG_INSTALL_DIR)/usr/include/kodi/* $(1)/usr/include/kodi/
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/kodi/cmake/* $(1)/usr/lib/kodi/cmake/
	$(CP) $(PKG_INSTALL_DIR)/usr/share/kodi/cmake/* $(1)/usr/share/kodi/cmake/
endef

define Package/kodi/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) $(PKG_INSTALL_DIR)/usr/bin/kodi $(1)/usr/bin/
	$(INSTALL_BIN) $(PKG_INSTALL_DIR)/usr/bin/kodi-standalone $(1)/usr/bin/

	$(INSTALL_DIR) $(1)/usr/lib/kodi
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/kodi/* $(1)/usr/lib/kodi/

	$(INSTALL_DIR) $(1)/usr/share/kodi
	$(CP) $(PKG_INSTALL_DIR)/usr/share/kodi/* $(1)/usr/share/kodi/

	$(INSTALL_DIR) $(1)/root/.kodi/userdata
	$(INSTALL_DATA) ./files/advancedsettings.xml $(1)/root/.kodi/userdata/

	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/kodi.init $(1)/etc/init.d/kodi
endef

$(eval $(call BuildPackage,kodi))
