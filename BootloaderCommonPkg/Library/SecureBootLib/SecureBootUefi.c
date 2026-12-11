/** @file
  Secure boot library routines to query the UEFI payload Secure Boot state.

  Copyright (c) 2026, Intel Corporation. All rights reserved.<BR>
  SPDX-License-Identifier: BSD-2-Clause-Patent

**/

#include <Library/UefiVariableLib.h>
#include <Library/DebugLib.h>
#include <Library/BaseLib.h>
#include <Library/SecureBootLib.h>

#define UEFI_SECURE_BOOT_MODE_ENABLE                1
#define UEFI_SECURE_BOOT_ENABLE_NAME                L"SecureBootEnable"

//
// gEfiSecureBootEnableDisableGuid (F0A30BC7-AF08-4556-99C4-001009C93A44).
// The NV-persisted "SecureBootEnable" setup knob; SBL runs before the payload
// recreates the volatile "SecureBoot" variable, so this is the only readable source.
//
STATIC CONST EFI_GUID mSecureBootEnableDisableGuid = {
  0xf0a30bc7, 0xaf08, 0x4556, { 0x99, 0xc4, 0x00, 0x10, 0x09, 0xc9, 0x3a, 0x44 }
};

/**
  Read the effective UEFI Secure Boot state.

  The payload's "SecureBoot" variable is volatile (BS+RT) and is recreated by the
  payload at runtime, so it does not exist in flash when SBL queries it.
  The payload deletes the persisted "SecureBootEnable" variable when PK is cleared,
  so it alone reflects the effective state.

  @retval TRUE   UEFI Secure Boot is effectively enabled.
  @retval FALSE  Secure Boot is disabled or the variable is not present.

**/
BOOLEAN
EFIAPI
GetUefiSecureBootState (
  VOID
  )
{
  EFI_STATUS   Status;
  UINT8        SecureBootEnable;
  UINTN        DataSize;

  SecureBootEnable = 0;
  DataSize         = sizeof (SecureBootEnable);
  Status = UefiGetVariable (
             UEFI_SECURE_BOOT_ENABLE_NAME,
             (EFI_GUID *)&mSecureBootEnableDisableGuid,
             NULL,
             &DataSize,
             &SecureBootEnable
             );
  if (EFI_ERROR (Status)) {
    DEBUG ((DEBUG_INFO, "UEFI SecureBootEnable variable not available yet (%r)\n", Status));
    return FALSE;
  }

  if (SecureBootEnable != UEFI_SECURE_BOOT_MODE_ENABLE) {
    DEBUG ((DEBUG_INFO, "UEFI SecureBootEnable disabled (0x%02x)\n", SecureBootEnable));
    return FALSE;
  }

  DEBUG ((DEBUG_INFO, "UEFI Secure Boot effectively enabled\n"));
  return TRUE;
}
