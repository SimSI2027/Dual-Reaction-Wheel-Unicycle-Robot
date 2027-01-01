/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * One script for the bootloader and for the firmware in its slot (3.9.0: one slot; until 3.8.0 slot A and slot B)
 * (07-bootloader, flash layout). scripts/build_target.py puts
 * link_flash_base and link_flash_size in front of it: an image starts after
 * its 512-byte header and runs where it lies.
 */
ENTRY(start_up)

link_stack_top = 0x2000C000;          /* 48 KB of RAM */
link_stack_least = 4096;

SECTIONS
{
    . = link_flash_base;
    .text : {
        KEEP(*(.vectors))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
    }
    link_data_from = .;

    . = 0x20000000;
    .data : AT(link_data_from) {
        link_data_start = .;
        *(.data .data.*)
        . = ALIGN(4);
        link_data_end = .;
    }
    .bss (NOLOAD) : {
        link_bss_start = .;
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        link_bss_end = .;
    }
    link_image_end = link_data_from + SIZEOF(.data);

    /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .eh_frame* .comment .note*) }
}

ASSERT(link_image_end - link_flash_base <= link_flash_size, "the image does not fit its place in flash")
ASSERT(link_bss_end + link_stack_least <= link_stack_top, "too little RAM left for the stack")
