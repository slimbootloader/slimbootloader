/** @file
  Register names for UBOX_MISC

  Copyright (c) 2026, Intel Corporation. All rights reserved.<BR>
  SPDX-License-Identifier: BSD-2-Clause-Patent

**/

#ifndef __UBOX_MISC_H__
#define __UBOX_MISC_H__


#define UBOX_DECS_BUS_NUM                         0x1E
#define UBOX_DECS_DEV_NUM                         0
#define UBOX_DECS_FUNC_NUM                        2
#define R_BIOSSCRATCHPAD3_UBOX_DECS               0xAC

#define UBOX_DFX_DEV_NUM                          0
#define UBOX_DFX_FUNC_NUM                         1
#define R_MMIO_BASE_UBOX_DFX                      0xD0
#define B_MMIO_BASE_UBOX_DFX_ADDR                 0x1FFFFFFF
#define N_MMIO_BASE_UBOX_DFX_ADDR                 23
#define R_SCF_BAR_UBOX_DFX                        0xD4
#define B_SCF_BAR_UBOX_DFX_BASE_ADDR              0x7FF
#define N_SCF_BAR_UBOX_DFX_BASE_ADDR              12
#define B_SCF_BAR_UBOX_DFX_VALID                  BIT31

#endif /* __UBOX_MISC_H__ */
