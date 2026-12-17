/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The public half of the owner's signing key, built into the bootloader.
 * Replace the zeros with the output of
 *   python scripts/pack_image.py public-key <your key file>
 * before the bootloader is built for the robot. The private half is never in
 * the repository (07-bootloader). While these are zeros, every update fails.
 */
#ifndef BL_KEY_H
#define BL_KEY_H

#define BL_PUBLIC_KEY_INIT {0}

#endif
