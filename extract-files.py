#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

import subprocess

from extract_utils.fixups_blob import (
    BlobFixupCtx,
    File,
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)
from extract_utils.tools import (
    llvm_objdump_path,
)
from extract_utils.utils import (
    run_cmd,
)

namespace_imports = [
    'hardware/qcom-caf/sm8650',
    'hardware/qcom-caf/wlan',
    'hardware/xiaomi',
    'vendor/qcom/opensource/commonsys/display',
    'vendor/qcom/opensource/commonsys-intf/display',
    'vendor/qcom/opensource/dataservices',
    'vendor/qcom/opensource/display',
]

def blob_fixup_graphic_buffer_size(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    disassemble_symbols: [str],
    *args,
    **kwargs,
):
    for line in run_cmd(
        [
            llvm_objdump_path,
            f'--disassemble-symbols={",".join(disassemble_symbols)}',
            file_path,
        ]
    ).splitlines():
        line = line.split(maxsplit=5)
        if len(line) != 6:
            continue

        # The size of GraphicBuffer changed from 0x100 to 0xd30
        offset, _, instruction, register, value, _ = line
        if instruction == 'mov' and register[:-1] == 'w0' and value == '#0x100':
            with open(file_path, 'rb+') as f:
                f.seek(int(offset[:-1], 16))
                f.write(b'\x00\xa6\x81\x52')  # AArch64 mov w0, #0xd30


THERMAL_AES_KEY_HEX = b'thermalopenssl.h'.hex()

THERMAL_CURVE4_MONITOR_BAT = '\n'.join([
    'algo_type\tmonitor',
    'sensor\tVIRTUAL-SENSOR0',
    'device\tbattery',
    'polling\t2000',
    'trig\t44500\t46500\t48000\t49500\t51000',
    'clr\t43000\t45000\t47000\t48500\t50000',
    'target\t500\t900\t1200\t1400\t1500',
])

THERMAL_CURVE4_SIC_BAT = '\n'.join([
    'algo_type\tsic',
    'sensor\tVIRTUAL-SENSOR0',
    'device\tthermal_fcc_override',
    'polling\t2000',
    'proportion\t0',
    'trig\t15000\t44000\t44500\t46500\t48000\t49500\t51000\t52500',
    'clr\t14000\t42500\t43000\t45000\t46500\t48000\t49500\t51000',
    'target\t0\t44000\t45500\t47200\t48500\t50000\t51500\t52500',
    'ks\t0\t0\t6500000\t6300000\t6000000\t6000000\t6000000\t6000000',
    'ki\t0\t0\t100000\t100000\t100000\t100000\t100000\t100000',
    'kc\t0\t0\t0\t0\t0\t0\t0\t0',
    'max\t22000\t22000\t15600\t9000\t4500\t1500\t800\t500',
    'min\t22000\t22000\t7000\t4500\t2500\t1500\t800\t500',
])


def blob_fixup_thermal_curve4(
    ctx: BlobFixupCtx,
    file: File,
    file_path: str,
    *args,
    **kwargs,
):
    with open(file_path, 'rb') as f:
        encrypted = f.read()

    plain = subprocess.run(
        [
            'openssl',
            'enc',
            '-aes-128-cbc',
            '-d',
            '-K',
            THERMAL_AES_KEY_HEX,
            '-iv',
            THERMAL_AES_KEY_HEX,
        ],
        input=encrypted,
        capture_output=True,
        check=True,
    ).stdout.decode('latin1')

    patched_sections = []
    for sec in plain.strip().split('\n\n'):
        lines = sec.splitlines()
        if not lines:
            continue
        header = lines[0]
        if 'algo_type\tmonitor' in lines and 'device\tbattery' in lines:
            patched_sections.append(f'{header}\n{THERMAL_CURVE4_MONITOR_BAT}')
        elif 'algo_type\tsic' in lines and 'device\tthermal_fcc_override' in lines:
            patched_sections.append(f'{header}\n{THERMAL_CURVE4_SIC_BAT}')
        else:
            patched_sections.append(sec)

    new_plain = ('\n\n'.join(patched_sections) + '\n').encode('latin1')
    new_encrypted = subprocess.run(
        [
            'openssl',
            'enc',
            '-aes-128-cbc',
            '-K',
            THERMAL_AES_KEY_HEX,
            '-iv',
            THERMAL_AES_KEY_HEX,
        ],
        input=new_plain,
        capture_output=True,
        check=True,
    ).stdout

    with open(file_path, 'wb') as f:
        f.write(new_encrypted)


def lib_fixup_odm_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'odm' else None

def lib_fixup_vendor_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'vendor' else None

def lib_fixup_protobuf_cpp_full(lib: str, partition: str, *args, **kwargs):
    return 'libprotobuf-cpp-full'

lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    'libprotobuf-cpp-full-6.33.5': lib_fixup_protobuf_cpp_full,
    (
        'sqlite3',
        'libqshcamera',
    ): lib_fixup_odm_suffix,
    (
        'vendor.qti.diaghal@1.0',
        'vendor.qti.hardware.qccsyshal@1.0',
        'vendor.qti.hardware.qccsyshal@1.1',
        'vendor.qti.hardware.qccsyshal@1.2',
        'vendor.qti.ImsRtpService-V1-ndk',
        'vendor.qti.imsrtpservice@3.0',
        'vendor.qti.imsrtpservice@3.1',
        'vendor.qti.qccvndhal_aidl-V1-ndk',
    ): lib_fixup_vendor_suffix,
}

blob_fixups: blob_fixups_user_type = {
    'system_ext/etc/init/qspa_system.rc': blob_fixup()
        .regex_replace(r'\$\{ro\.boot\.vendor\.qspa:-default\}', 'default'),
    'system_ext/etc/permissions/telephony_system-ext_privapp-permissions-qti.xml': blob_fixup()
        .regex_replace(
            r'(<permission name="android\.permission\.MODIFY_AUDIO_SETTINGS"/>\n)\s*<permission name="android\.permission\.MANAGE_USERS"/>\n',
            r'\1',
        ),
    'system_ext/etc/vintf/manifest/vendor.qti.qesdsys.service.xml': blob_fixup()
        .regex_replace(r'(?s)^.*?(?=<manifest)', ''),
    'odm/bin/hw/vendor.xiaomi.sensor.citsensorservice.aidl': blob_fixup()
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so',
        )
        # Silence per-cycle CWB log spam (request dump start, handle id, NotifyCWBBufferDone)
        .sig_replace(
            '63 f2 40 b9 80 00 80 52 e1 03 16 aa e2 03 17 aa b4 48 00 94',
            '63 f2 40 b9 80 00 80 52 e1 03 16 aa e2 03 17 aa 1f 20 03 d5',
        )
        .sig_replace(
            'ec 1b 00 b9 eb 13 00 b9 ea 0b 00 b9 e9 03 00 b9 9b 4b 00 94',
            'ec 1b 00 b9 eb 13 00 b9 ea 0b 00 b9 e9 03 00 b9 1f 20 03 d5',
        )
        .sig_replace(
            'f4 03 08 aa 31 47 00 94 60 2a 40 f9',
            'f4 03 08 aa 1f 20 03 d5 60 2a 40 f9',
        ),
    'odm/lib64/libclient2slpi.notifier.so': blob_fixup()
        # Silence per-cycle CWB trigger log
        .sig_replace(
            '83 42 44 39 e2 ff ff d0 42 84 3c 91 80 00 80 52 e1 03 1f aa c8 04 00 94',
            '83 42 44 39 e2 ff ff d0 42 84 3c 91 80 00 80 52 e1 03 1f aa 1f 20 03 d5',
        ),
    'vendor/bin/hw/vendor.qti.hardware.display.composer-service': blob_fixup()
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so',
        )
        # Silence per-cycle CWB logs (PostBuffer, NotifyCWBStatus, ProcessCWBStatus)
        .sig_replace(
            'a1 fd ff 90 21 28 1e 91 62 fd ff d0 42 18 2c 91 e0 03 16 aa e3 03 1c 2a 00 01 3f d6',
            'a1 fd ff 90 21 28 1e 91 62 fd ff d0 42 18 2c 91 e0 03 16 aa e3 03 1c 2a 1f 20 03 d5',
        )
        .sig_replace(
            'e0 03 18 aa a1 fa ff d0 21 44 33 91 82 fa ff d0 42 84 3f 91 e3 03 1b 2a 00 01 3f d6',
            'e0 03 18 aa a1 fa ff d0 21 44 33 91 82 fa ff d0 42 84 3f 91 e3 03 1b 2a 1f 20 03 d5',
        )
        .sig_replace(
            '61 fa ff d0 21 ec 2b 91 a2 fa ff f0 42 d0 39 91 e0 03 14 aa e3 0f 40 b9 00 01 3f d6',
            '61 fa ff d0 21 ec 2b 91 a2 fa ff f0 42 d0 39 91 e0 03 14 aa e3 0f 40 b9 1f 20 03 d5',
        ),
    'vendor/lib64/libsdmcore.so': blob_fixup()
        # Silence per-cycle CompManager::NotifyCwbDone log
        .sig_replace(
            'a1 fc ff 90 21 e4 25 91 a2 fc ff b0 42 20 3b 91 e0 03 17 aa e3 03 14 2a 00 01 3f d6',
            'a1 fc ff 90 21 e4 25 91 a2 fc ff b0 42 20 3b 91 e0 03 17 aa e3 03 14 2a 1f 20 03 d5',
        ),
    'vendor/lib64/libsdmdal.so': blob_fixup()
        # Silence per-cycle HWDeviceDRM::SetupConcurrentWriteback teardown log
        .sig_replace(
            '41 fe ff b0 21 40 27 91 42 fe ff b0 42 74 3f 91 e0 03 13 aa 00 01 3f d6',
            '41 fe ff b0 21 40 27 91 42 fe ff b0 42 74 3f 91 e0 03 13 aa 1f 20 03 d5',
        ),
    (
        'odm/lib64/camera/plugins/com.xiaomi.plugin.anchor.so',
        'odm/lib64/com.qti.feature2.anchorsync.so',
        'odm/lib64/hw/displayfeature.default.so',
        'vendor/lib64/libaudiocloudctrl.so',
        'vendor/lib64/libdpps.so',
        'vendor/lib64/liblearningmodule.so',
        'vendor/lib64/libsnapdragoncolor-manager.so',
    ): blob_fixup()
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
    ),
    (
        'odm/etc/thermal-4k.conf',
        'odm/etc/thermal-arvr.conf',
        'odm/etc/thermal-camera.conf',
        'odm/etc/thermal-cclassvideo.conf',
        'odm/etc/thermal-cgame.conf',
        'odm/etc/thermal-class0.conf',
        'odm/etc/thermal-highfps.conf',
        'odm/etc/thermal-hp-mgame.conf',
        'odm/etc/thermal-hp-normal.conf',
        'odm/etc/thermal-huanji.conf',
        'odm/etc/thermal-mgame.conf',
        'odm/etc/thermal-navigation.conf',
        'odm/etc/thermal-nolimits.conf',
        'odm/etc/thermal-normal.conf',
        'odm/etc/thermal-per-class0.conf',
        'odm/etc/thermal-per-normal.conf',
        'odm/etc/thermal-per-video.conf',
        'odm/etc/thermal-phone.conf',
        'odm/etc/thermal-tgame.conf',
        'odm/etc/thermal-video.conf',
        'odm/etc/thermal-videochat.conf',
        'odm/etc/thermal-yuanshen.conf',
    ): blob_fixup()
        .call(blob_fixup_thermal_curve4),
    (
        'odm/etc/camera/enhance_motiontuning.xml',
        'odm/etc/camera/motiontuning.xml',
        'odm/etc/camera/night_motiontuning.xml'
    ): blob_fixup()
        .regex_replace('xml=version', 'xml version'),
    'odm/lib64/anc.hal.so': blob_fixup()
        .add_needed('libion.so'),
    (
        'odm/lib64/camera/plugins/com.xiaomi.plugin.gainmap.so',
        'odm/lib64/camera/plugins/com.xiaomi.plugin.jpegrAggr.so',
    ): blob_fixup()
        .replace_needed(
            'libultrahdr.so',
            'libultrahdr_prebuilt.so'
    ),
    (
        'odm/lib64/hw/camera.qcom.so',
        'odm/lib64/hw/com.qti.chi.override.so',
        'odm/lib64/libchifeature2.so',
    ): blob_fixup()
        .add_needed('libprocessgroup_shim.so')
        .replace_needed(
            'android.hardware.graphics.allocator-V1-ndk.so',
            'android.hardware.graphics.allocator-V2-ndk.so'
    ),
    'odm/lib64/hw/camera.xiaomi.so': blob_fixup()
        .add_needed('libprocessgroup_shim.so')
        .replace_needed(
            'android.hardware.graphics.allocator-V1-ndk.so',
            'android.hardware.graphics.allocator-V2-ndk.so'
        )
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
        )
        .call(
            blob_fixup_graphic_buffer_size,
            [
                '_ZN5mihal9GraBufferC2EjjimNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE',
                '_ZN5mihal9GraBufferC2EPKNS_6StreamENSt3__112basic_stringIcNS4_11char_traitsIcEENS4_9allocatorIcEEEE',
                '_ZN5mihal9GraBufferC2EjjimPK13native_handle',
                '_ZN5mihal9GraBufferC2EPKNS_6StreamEPK13native_handle',
            ],
    ),
    (
        'odm/lib64/camera/com.qti.actuator.peridot_aac_imx882_gt9764ber_wide_i_actuator.so',
        'odm/lib64/camera/com.qti.actuator.peridot_ofilm_imx882_aw86016csr_wide_ii_actuator.so',
        'odm/lib64/camera/com.qti.actuator.peridot_ofilm_imx882_gt9764ber_wide_iii_actuator.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_aac_imx355_gt24p64e_ultra_i_eeprom.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_aac_imx882_gt24p128f_wide_i_eeprom.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_aac_ov20b40_gt24p64e_front_ii_eeprom.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_ofilm_imx355_p24c64e_ultra_ii_eeprom.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_ofilm_imx882_bl24sa128b_wide_ii_eeprom.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_ofilm_imx882_gt24p128f_wide_iii_eeprom.so',
        'odm/lib64/camera/com.qti.eeprom.peridot_ofilm_ov20b40_p24c64e_front_eeprom.so',
        'odm/lib64/camera/com.qti.sensor.peridot_aac_imx355_ultra_i.so',
        'odm/lib64/camera/com.qti.sensor.peridot_aac_imx882_wide_i.so',
        'odm/lib64/camera/com.qti.sensor.peridot_ofilm_ov20b40_front.so',
        'odm/lib64/camera/components/com.jigan.node.videobokeh.so',
        'odm/lib64/camera/components/com.mi.node.aiasd.so',
        'odm/lib64/camera/components/com.mi.node.dlengine.so',
        'odm/lib64/camera/components/com.mi.node.mawsaliency.so',
        'odm/lib64/camera/components/com.mi.node.skinbeautifier.so',
        'odm/lib64/camera/components/com.mi.node.videobokeh.so',
        'odm/lib64/camera/components/com.mi.node.videofilter.so',
        'odm/lib64/camera/components/com.mi.node.videonight.so',
        'odm/lib64/camera/components/com.qti.hwcfg.bps.so',
        'odm/lib64/camera/components/com.qti.hwcfg.ife.so',
        'odm/lib64/camera/components/com.qti.hwcfg.ipe.so',
        'odm/lib64/camera/components/com.qti.node.aon.so',
        'odm/lib64/camera/components/com.qti.node.depth.so',
        'odm/lib64/camera/components/com.qti.node.depthprovider.so',
        'odm/lib64/camera/components/com.qti.node.dewarp.so',
        'odm/lib64/camera/components/com.qti.node.eisv2.so',
        'odm/lib64/camera/components/com.qti.node.eisv3.so',
        'odm/lib64/camera/components/com.qti.node.evadepth.so',
        'odm/lib64/camera/components/com.qti.node.gme.so',
        'odm/lib64/camera/components/com.qti.node.gyrornn.so',
        'odm/lib64/camera/components/com.qti.node.hdr10pgen.so',
        'odm/lib64/camera/components/com.qti.node.hdr10phist.so',
        'odm/lib64/camera/components/com.qti.node.itofpreprocess.so',
        'odm/lib64/camera/components/com.qti.node.ml.so',
        'odm/lib64/camera/components/com.qti.node.mlinference.so',
        'odm/lib64/camera/components/com.qti.node.pixelstats.so',
        'odm/lib64/camera/components/com.qti.node.seg.so',
        'odm/lib64/camera/components/com.qti.node.swec.so',
        'odm/lib64/camera/components/com.qti.node.swregistration.so',
        'odm/lib64/camera/components/com.qti.stats.cnndriver.so',
        'odm/lib64/camera/components/libcamxevainterface.so',
        'odm/lib64/camera/components/libdepthmapwrapper_itof.so',
        'odm/lib64/camera/components/libdepthmapwrapper_secure.so',
        'odm/lib64/camera/libchxlogicalcameratable.so',
        'odm/lib64/com.qti.camx.chiiqutils.so',
        'odm/lib64/com.qti.chiusecaseselector.so',
        'odm/lib64/com.qti.feature2.afbrckt.so',
        'odm/lib64/com.qti.feature2.demux.so',
        'odm/lib64/com.qti.feature2.derivedoffline.so',
        'odm/lib64/com.qti.feature2.fusion.so',
        'odm/lib64/com.qti.feature2.generic.so',
        'odm/lib64/com.qti.feature2.gs.sm8650.so',
        'odm/lib64/com.qti.feature2.hdr.so',
        'odm/lib64/com.qti.feature2.mcreprocrt.so',
        'odm/lib64/com.qti.feature2.memcpy.so',
        'odm/lib64/com.qti.feature2.metadataserializer.so',
        'odm/lib64/com.qti.feature2.mfsr.so',
        'odm/lib64/com.qti.feature2.ml.so',
        'odm/lib64/com.qti.feature2.mux.so',
        'odm/lib64/com.qti.feature2.offlinestatsregeneration.so',
        'odm/lib64/com.qti.feature2.qcfa.so',
        'odm/lib64/com.qti.feature2.rawhdr.so',
        'odm/lib64/com.qti.feature2.realtimeserializer.so',
        'odm/lib64/com.qti.feature2.rt.so',
        'odm/lib64/com.qti.feature2.rtmcx.so',
        'odm/lib64/com.qti.feature2.serializer.so',
        'odm/lib64/com.qti.feature2.statsregeneration.so',
        'odm/lib64/com.qti.feature2.stub.so',
        'odm/lib64/com.qti.feature2.swmf.so',
        'odm/lib64/com.qti.qseeutils.so',
        'odm/lib64/com.qualcomm.mcx.distortionmapper.so',
        'odm/lib64/com.qualcomm.mcx.linearmapper.so',
        'odm/lib64/com.qualcomm.mcx.nonlinearmapper.so',
        'odm/lib64/com.qualcomm.mcx.policy.mfl.so',
        'odm/lib64/com.qualcomm.qti.mcx.usecase.extension.so',
        'odm/lib64/com.xiaomi.camx.hook.so',
        'odm/lib64/com.xiaomi.chi.hook.so',
        'odm/lib64/hw/camera.qcom.sm8650.so',
        'odm/lib64/hw/com.qti.chi.offline.so',
        'odm/lib64/libcamerapostproc.so',
        'odm/lib64/libcamxhwnodecontext.so',
        'odm/lib64/libcamxifestriping.so',
        'odm/lib64/libcamximageformatutils.so',
        'odm/lib64/libcamxncsdatafactory.so',
        'odm/lib64/libcom.xiaomi.mawutilsold.so',
        'odm/lib64/libcommonchiutils.so',
        'odm/lib64/libfastmessage.so',
        'odm/lib64/libhme.so',
        'odm/lib64/libipebpsstriping.so',
        'odm/lib64/libipebpsstriping170.so',
        'odm/lib64/libipebpsstriping480.so',
        'odm/lib64/libisphwsetting.so',
        'odm/lib64/libjpege.so',
        'odm/lib64/libmctfengine_stub.so',
        'odm/lib64/libmfec.so',
        'odm/lib64/libmmcamera_bestats.so',
        'odm/lib64/libmmcamera_cac.so',
        'odm/lib64/libmmcamera_lscv35.so',
        'odm/lib64/libmmcamera_pdpc.so',
        'odm/lib64/libofflinefeatureintf.so',
        'odm/lib64/libopestriping.so',
        'odm/lib64/libtfestriping.so',
        'odm/lib64/libubifocus.so',
        'odm/lib64/vendor.qti.hardware.camera.aon-service-impl.so',
        'odm/lib64/vendor.qti.hardware.camera.offlinecamera-service-impl.so',
        'odm/lib64/vendor.qti.hardware.camera.postproc@1.0-service-impl.so',
    ): blob_fixup()
        .replace_needed(
            'android.hardware.graphics.allocator-V1-ndk.so',
            'android.hardware.graphics.allocator-V2-ndk.so'
    ),
    'odm/lib64/com.qti.feature2.anchorsync.so': blob_fixup()
        .replace_needed(
            'android.hardware.graphics.allocator-V1-ndk.so',
            'android.hardware.graphics.allocator-V2-ndk.so'
        )
        .replace_needed(
            'libtinyxml2.so',
            'libtinyxml2-v34.so'
    ),
    (
        'odm/lib64/libcamxcommonutils.so',
        'odm/lib64/libmialgoengine.so',
        'vendor/lib64/libcameraopt.so',
    ): blob_fixup()
        .add_needed('libprocessgroup_shim.so'),
    (
        'odm/lib64/libAncHumanVideoBokehV4.so',
        'odm/lib64/libTrueSight.so',
        'odm/lib64/libMiPhotoFilter.so',
        'odm/lib64/libwa_widelens_undistort.so',
        'odm/lib64/libmorpho_ubwc.so'
    ): blob_fixup()
        .clear_symbol_version('AHardwareBuffer_allocate')
        .clear_symbol_version('AHardwareBuffer_describe')
        .clear_symbol_version('AHardwareBuffer_isSupported')
        .clear_symbol_version('AHardwareBuffer_lock')
        .clear_symbol_version('AHardwareBuffer_lockPlanes')
        .clear_symbol_version('AHardwareBuffer_release')
        .clear_symbol_version('AHardwareBuffer_unlock'),
    'odm/lib64/libsnpe_config.so': blob_fixup()
        .add_needed('liblog.so'),
    (
        'odm/lib64/libaudioroute_ext.so',
        'vendor/lib64/libagm.so',
        'vendor/lib64/libkaraokepal.so',
        'vendor/lib64/libmcs.so',
    ): blob_fixup()
        .replace_needed(
            'libaudioroute.so',
            'libaudioroute-v34.so'
    ),
    'vendor/lib64/libar-pal.so': blob_fixup()
        .replace_needed(
            'libaudioroute.so',
            'libaudioroute-v34.so',
        )
        # Skip setAwReValue miid=0 ADSP send on unsupported codenames (peridot has no ADSP Awinic module)
        .sig_replace(
            '8b ae ec f2 29 01 0b ca 29 01 0a aa 89 07 00 b5 69 09 88 52',
            '8b ae ec f2 29 01 0b ca 29 01 0a aa 89 0f 00 b5 69 09 88 52',
        ),
    'vendor/etc/clstc_config_library.xml': blob_fixup()
        .regex_replace(r'<library>\s*<name>libdolbyclstc[\s\S]*?</library>', ''),
    'vendor/etc/init/libxiaomi_qcril.rc': blob_fixup()
        .regex_replace(r'(?m)^#withresult[\s\S]*?start mtb_start_modem_crash\n\n?', '')
        .regex_replace(r'(?m)^service exec-debug-diag[\s\S]*?start exec-debug-diag\n\n?', ''),
    'vendor/etc/seccomp_policy/c2audio.vendor.ext-arm64.policy': blob_fixup()
        .add_line_if_missing('setsockopt: 1'),
    'vendor/etc/vintf/manifest/c2_manifest_vendor.xml': blob_fixup()
        .regex_replace('.+DOLBY.+\n', ''),
    (
        'vendor/bin/qcc-vendor',
        'vendor/bin/qms',
        'vendor/bin/xtra-daemon',
        'vendor/lib64/libcne.so',
        'vendor/lib64/libqcc_sdk.so',
        'vendor/lib64/libqms_client.so',
    ): blob_fixup()
        .add_needed('libbinder_shim.so'),
    'vendor/lib64/libCneAppJni.so': blob_fixup()
        # Pass own=true to android.os.NativeHandle in AidlClient::requestNatKeepAlive
        # so NativeAidlServerCallback.requestNatKeepAlive() closes the dup'd UDP/4500 FD
        .sig_replace(
            'e3 03 19 aa e4 03 1a aa e5 03 1f 2a ef 01 00 94 f9 03 00 aa e0 03 16 aa',
            'e3 03 19 aa e4 03 1a aa 25 00 80 52 ef 01 00 94 f9 03 00 aa e0 03 16 aa',
        ),
    'vendor/lib64/libqcodec2_core.so': blob_fixup()
        .add_needed('libcodec2_shim.so'),
    'vendor/lib64/libqcrilNrVoiceModule.so': blob_fixup()
        .sig_replace('a1 00 80 52 22', 'a1 00 80 52 02'),
    'vendor/lib64/vendor.libdpmframework.so': blob_fixup()
        .add_needed('libbinder_shim.so')
        .add_needed('libhidlbase_shim.so'),
    'vendor/lib64/libultrahdr_prebuilt.so': blob_fixup()
        .replace_needed(
            'libjpegdecoder.so',
            'libjpegdecoder_prebuilt.so'
        )
        .replace_needed(
            'libjpegencoder.so',
            'libjpegencoder_prebuilt.so'
    ),
    (
        'vendor/lib64/libVoiceSdk.so',
        'vendor/lib64/libcapiv2uvvendor.so',
        'vendor/lib64/liblistensoundmodel2vendor.so',
    ): blob_fixup()
        .replace_needed(
            'libtensorflowlite_c.so',
            'libtensorflowlite_c_vendor.so',
    ),
}  # fmt: skip

module = ExtractUtilsModule(
    'peridot',
    'xiaomi',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
    add_firmware_proprietary_file=True,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
