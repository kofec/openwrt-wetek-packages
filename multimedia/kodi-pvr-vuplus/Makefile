include $(TOPDIR)/rules.mk

PKG_NAME:=kodi-pvr-vuplus
PKG_VERSION:=21.3.2
PKG_RELEASE:=3

PKG_SOURCE_PROTO:=git
PKG_SOURCE_URL:=https://github.com/kodi-pvr/pvr.vuplus.git
PKG_SOURCE_VERSION:=$(PKG_VERSION)-Omega
PKG_MIRROR_HASH:=skip

PKG_LICENSE:=GPL-2.0-or-later
PKG_BUILD_DEPENDS:=nlohmannjson
PKG_BUILD_PARALLEL:=1
CMAKE_INSTALL:=1

include $(INCLUDE_DIR)/package.mk
include $(INCLUDE_DIR)/cmake.mk

define Package/kodi-pvr-vuplus
  SECTION:=multimedia
  CATEGORY:=Multimedia
  TITLE:=Kodi PVR client for Enigma2 receivers (OpenWebif)
  URL:=https://github.com/kodi-pvr/pvr.vuplus
  DEPENDS:=+kodi +tinyxml +libstdcpp
endef

define Package/kodi-pvr-vuplus/description
  Kodi PVR add-on pvr.vuplus: live TV, EPG, recordings and timers from
  Enigma2 boxes over OpenWebif.
endef

# Add-on dev kit (headers, KodiConfig.cmake, AddonHelpers.cmake) is staged by
# package/kodi/kodi Build/InstallDev into $(STAGING_DIR).
# Installed paths stay /usr/lib/kodi and /usr/share/kodi (KodiConfig default).
KODI_DEVKIT:=$(STAGING_DIR)

# libtinyxml in package/kodi/tinyxml is built with TIXML_USE_STL
TARGET_CXXFLAGS += -DTIXML_USE_STL

CMAKE_OPTIONS += \
	-DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
	-DKodi_DIR=$(KODI_DEVKIT)/usr/lib/kodi/cmake \
	-DKODI_INCLUDE_DIR=$(KODI_DEVKIT)/usr/include/kodi \
	-DCMAKE_MODULE_PATH=$(KODI_DEVKIT)/usr/share/kodi/cmake

# inputstream.ffmpegdirect (timeshift/catch-up) is not built; plain live
# streams play through Kodi's own demuxer, so the import is made optional,
# otherwise Kodi refuses to enable the add-on
define Build/Prepare
	$(call Build/Prepare/Default)
	sed -i 's|\(<import addon="inputstream.ffmpegdirect"[^/]*\)/>|\1 optional="true"/>|' \
		$(PKG_BUILD_DIR)/pvr.vuplus/addon.xml.in
	grep -q 'inputstream.ffmpegdirect.*optional="true"' $(PKG_BUILD_DIR)/pvr.vuplus/addon.xml.in
endef

define Package/kodi-pvr-vuplus/install
	$(INSTALL_DIR) $(1)/usr/lib/kodi/addons $(1)/usr/share/kodi/addons
	$(CP) $(PKG_INSTALL_DIR)/usr/lib/kodi/addons/pvr.vuplus $(1)/usr/lib/kodi/addons/
	$(CP) $(PKG_INSTALL_DIR)/usr/share/kodi/addons/pvr.vuplus $(1)/usr/share/kodi/addons/
endef

$(eval $(call BuildPackage,kodi-pvr-vuplus))
