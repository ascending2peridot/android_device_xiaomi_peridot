#
# Copyright (C) 2024 The LineageOS Project
#
# SPDX-License-Identifier: Apache-2.0
#

# Inherit from those products. Most specific first.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit_only.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)

# Inherit some common Evolution X stuff.
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)
TARGET_SCREEN_WIDTH := 1220
TARGET_SCREEN_HEIGHT := 2712

# Inherit from peridot device
$(call inherit-product, device/xiaomi/peridot/device.mk)

# Inherit some goodies stuff
$(call inherit-product-if-exists, vendor/xiaomi/peridot-extra/config.mk)

# Basic Call Recorder
$(call inherit-product-if-exists, vendor/extras/bcr/prebuilts/prebuilts.mk)

# Evolution X
EVO_BUILD_TYPE := Unofficial
TARGET_BOOT_ANIMATION_RES := 1080
PRODUCT_NO_CAMERA := true
TARGET_HAS_UDFPS := true
TARGET_INCLUDE_ACCORD := false
TARGET_SUPPORTS_QUICK_TAP := true
PERF_ANIM_OVERRIDE := true
SURFACE_FLINGER_BOOST := true

PRODUCT_NAME := lineage_peridot
PRODUCT_DEVICE := peridot
PRODUCT_MANUFACTURER := Xiaomi
PRODUCT_BRAND := POCO
PRODUCT_MODEL := 24069PC21G

PRODUCT_SYSTEM_NAME := peridot_global
PRODUCT_SYSTEM_DEVICE := peridot

PRODUCT_BUILD_PROP_OVERRIDES += \
    BuildDesc="peridot_global-user 16 BP2A.250605.031.A3 OS3.0.6.0.WNPMIXM release-keys" \
    BuildFingerprint=POCO/peridot_global/peridot:16/BP2A.250605.031.A3/OS3.0.6.0.WNPMIXM:user/release-keys \
    DeviceName=$(PRODUCT_SYSTEM_DEVICE) \
    DeviceProduct=$(PRODUCT_SYSTEM_NAME)

PRODUCT_GMS_CLIENTID_BASE := android-xiaomi
