include $(TOPDIR)/rules.mk

# Cheetah3 template engine, maintained as "CT3" on PyPI (supports Python 3.13).
# Not in the OpenWrt 25.12 feeds; needed by the OpenWebif plugin.

PKG_NAME:=python-cheetah
PKG_VERSION:=3.4.0
PKG_RELEASE:=5
CT3_VERSION:=3.4.0.post5

PYPI_NAME:=ct3
PKG_SOURCE:=ct3-$(CT3_VERSION).tar.gz
PKG_HASH:=1c5f2000d52d591703c74f6f5f7ef427ed1b6501be28e3f1634f62c3a5d792e1

PKG_LICENSE:=MIT
PKG_LICENSE_FILES:=LICENSE
PKG_BUILD_DEPENDS:=python3/host python-setuptools/host

include $(TOPDIR)/feeds/packages/lang/python/pypi.mk
PKG_BUILD_DIR:=$(BUILD_DIR)/pypi/ct3-$(CT3_VERSION)
include $(INCLUDE_DIR)/package.mk
include $(TOPDIR)/feeds/packages/lang/python/python3-package.mk

PYTHON3_PKG_WHEEL_VERSION:=$(CT3_VERSION)

define Package/python3-cheetah
  SECTION:=lang
  CATEGORY:=Languages
  SUBMENU:=Python
  TITLE:=Cheetah3 template engine (CT3)
  URL:=https://cheetahtemplate.org/
  DEPENDS:=+python3-light +python3-codecs +python3-logging
endef

define Package/python3-cheetah/description
Cheetah3 is a template engine and code generation tool for Python
(PyPI name CT3), with the _namemapper C extension.
endef

$(eval $(call Py3Package,python3-cheetah))
$(eval $(call BuildPackage,python3-cheetah))
