/** @file
  S3M library implementation for GNR-D.

  Copyright (c) 2026, Intel Corporation. All rights reserved.<BR>
  SPDX-License-Identifier: BSD-2-Clause-Patent

**/

#include <Base.h>
#include <Uefi/UefiBaseType.h>
#include <Library/BaseLib.h>
#include <Library/DebugLib.h>
#include <Library/IoLib.h>
#include <Library/PcdLib.h>
#include <Library/BootloaderCommonLib.h>
#include <Library/S3mLib.h>
#include <Register/Intel/Cpuid.h>
#include <Register/CpuRegs.h>
#include <Register/UboxMiscRegs.h>
#include <Register/S3mRegs.h>

/**
  Read the committed S3M FW revision ID of the current socket.

  Equivalent of BIOS UsraCsrRead (SocketId, 0, S3M_S3MFW_REVID_N1_S3M_TREG_REG),
  translated to UBOX SCF BAR + S3M offset + register offset.

  @param[out] RevID  Pointer to receive the S3M FW committed RevID.

  @retval EFI_SUCCESS            RevID read successfully.
  @retval EFI_INVALID_PARAMETER  RevID is NULL.
  @retval EFI_NOT_READY          SCF BAR is not programmed or not accessible.
  @retval EFI_UNSUPPORTED        Not a GNR-D CPU or address not reachable.
**/
EFI_STATUS
EFIAPI
GetS3mFwRevId (
  OUT UINT32    *RevID
  )
{
  CPUID_VERSION_INFO_EAX              VersionInfo;
  UINT8                               CpuModel;
  UINTN                               UboxDfxBase;
  UINT32                              MmioBase;
  UINT32                              ScfBar;
  UINT64                              RegAddr;
  S3M_S3MFW_REVID_N1_S3M_TREG_STRUCT  S3mFwRevIDN1;

  if (RevID == NULL) {
    return EFI_INVALID_PARAMETER;
  }

  AsmCpuid (CPUID_VERSION_INFO, &VersionInfo.Uint32, NULL, NULL, NULL);
  CpuModel = (UINT8)((VersionInfo.Bits.ExtendedModelId << 4) | VersionInfo.Bits.Model);
  if ((VersionInfo.Bits.FamilyId != CPU_FAMILY_GNRD) || (CpuModel != CPU_MODEL_GNRD)) {
    DEBUG ((DEBUG_ERROR, "S3M RevID: unsupported CPU 0x%x\n", VersionInfo.Uint32));
    return EFI_UNSUPPORTED;
  }

  UboxDfxBase = MM_PCI_ADDRESS ((UINT8)AsmReadMsr64 (MSR_CPU_BUSNUMBER), UBOX_DFX_DEV_NUM, UBOX_DFX_FUNC_NUM, 0);
  MmioBase    = MmioRead32 (UboxDfxBase + R_MMIO_BASE_UBOX_DFX);
  ScfBar      = MmioRead32 (UboxDfxBase + R_SCF_BAR_UBOX_DFX);
  if ((MmioBase == MAX_UINT32) || (ScfBar == MAX_UINT32) ||
      ((ScfBar & B_SCF_BAR_UBOX_DFX_VALID) == 0)) {
    DEBUG ((DEBUG_ERROR, "S3M RevID: SCF BAR not valid (0x%x)\n", ScfBar));
    return EFI_NOT_READY;
  }

  RegAddr = LShiftU64 ((UINT64)(MmioBase & B_MMIO_BASE_UBOX_DFX_ADDR), N_MMIO_BASE_UBOX_DFX_ADDR) +
            LShiftU64 ((UINT64)(ScfBar & B_SCF_BAR_UBOX_DFX_BASE_ADDR), N_SCF_BAR_UBOX_DFX_BASE_ADDR) +
            S3M_OFFSET_BASE_GNRD + R_S3M_S3MFW_REVID_N1_S3M_TREG;
  if (RegAddr > MAX_UINTN) {
    DEBUG ((DEBUG_ERROR, "S3M RevID: address 0x%lx not reachable\n", RegAddr));
    return EFI_UNSUPPORTED;
  }

  S3mFwRevIDN1.Data = MmioRead32 ((UINTN)RegAddr);
  *RevID = S3mFwRevIDN1.Bits.s3m_s3mfw_commited_revid;

  return EFI_SUCCESS;
}
