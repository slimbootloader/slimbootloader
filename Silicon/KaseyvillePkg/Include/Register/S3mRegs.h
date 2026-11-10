/** @file
  Register definitions for S3M

  Copyright (c) 2026, Intel Corporation. All rights reserved.<BR>
  SPDX-License-Identifier: BSD-2-Clause-Patent

**/

#ifndef __S3M_REGS_H__
#define __S3M_REGS_H__

//
// S3M block offset within the UBOX SCF BAR
//
#define S3M_OFFSET_BASE_GNRD                      0x539000

#define R_S3M_S3MFW_REVID_N1_S3M_TREG             0x2DC

typedef union {
  struct {
    UINT32 s3m_s3mfw_commited_revid : 32;
  }      Bits;
  UINT32 Data;
} S3M_S3MFW_REVID_N1_S3M_TREG_STRUCT;

#endif /* __S3M_REGS_H__ */
