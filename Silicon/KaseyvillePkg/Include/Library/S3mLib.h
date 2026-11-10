/** @file
  S3M library interface.

  Copyright (c) 2026, Intel Corporation. All rights reserved.<BR>
  SPDX-License-Identifier: BSD-2-Clause-Patent

**/

#ifndef _S3M_LIB_H_
#define _S3M_LIB_H_

#include <Uefi/UefiBaseType.h>

//
// S3M FW RevID layout
//
#define S3M_REVID_MAJOR(RevId)    (((RevId) >> 24) & 0xFF)
#define S3M_REVID_MINOR(RevId)    (((RevId) >> 20) & 0xF)
#define S3M_REVID_RELEASE(RevId)  (((RevId) >> 14) & 0x3F)
#define S3M_REVID_BUILD(RevId)    ((RevId) & 0x3FFF)

/**
  Read the committed S3M FW revision ID of the current socket.

  @param[out] RevID  Pointer to receive the S3M FW committed RevID.

  @retval EFI_SUCCESS            RevID read successfully.
  @retval EFI_INVALID_PARAMETER  RevID is NULL.
  @retval EFI_NOT_READY          SCF BAR is not programmed or not accessible.
  @retval EFI_UNSUPPORTED        Not a supported CPU or address not reachable.
**/
EFI_STATUS
EFIAPI
GetS3mFwRevId (
  OUT UINT32    *RevID
  );

#endif // _S3M_LIB_H_
