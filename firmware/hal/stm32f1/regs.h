/* Copyright (c) 2026 ED. MIT licence, see LICENSE. */
/* SPDX-License-Identifier: MIT */
/*
 * The registers of the STM32F103RC this project uses, from the reference
 * manual RM0008 (addresses: its memory map; bits: the register chapters) and
 * the Cortex-M3 manual PM0056. No vendor header or library.
 *
 * Every access goes through rd32() and wr32(). On the chip they are plain
 * volatile accesses; in the host tests (FW_SIM_REGS) they go to a simulated
 * register map that records the order of all writes (H4).
 */
#ifndef FW_REGS_H
#define FW_REGS_H

#include <stdint.h>

#ifdef FW_SIM_REGS
uint32_t rd32(uint32_t address);
void     wr32(uint32_t address, uint32_t value);
static inline uint32_t dma_address(const void *p) { return (uint32_t)(uintptr_t)p; }
#else
static inline uint32_t rd32(uint32_t address) { return *(volatile uint32_t *)address; }
static inline void     wr32(uint32_t address, uint32_t value) { *(volatile uint32_t *)address = value; }
static inline uint32_t dma_address(const void *p) { return (uint32_t)p; }
#endif
static inline void set32(uint32_t address, uint32_t bits) { wr32(address, rd32(address) | bits); }
static inline void clr32(uint32_t address, uint32_t bits) { wr32(address, rd32(address) & ~bits); }

#define BIT(n) (1u << (n))

/* ---- reset and clock control ---- */
#define RCC_BASE        0x40021000u
#define RCC_CR          (RCC_BASE + 0x00u)
#define   CR_HSION      BIT(0)
#define   CR_HSIRDY     BIT(1)
#define   CR_HSEON      BIT(16)
#define   CR_HSERDY     BIT(17)
#define   CR_CSSON      BIT(19)
#define   CR_PLLON      BIT(24)
#define   CR_PLLRDY     BIT(25)
#define RCC_CFGR        (RCC_BASE + 0x04u)
#define   CFGR_SW_MASK  3u
#define   CFGR_SW_HSI   0u
#define   CFGR_SW_PLL   2u
#define   CFGR_SWS_MASK (3u << 2)
#define   CFGR_SWS_PLL  (2u << 2)
#define   CFGR_PPRE1_2  (4u << 8)            /* APB1 = clock / 2 */
#define   CFGR_ADCPRE_6 (2u << 14)
#define   CFGR_PLLSRC_HSE BIT(16)            /* 0: internal oscillator / 2 */
#define   CFGR_PLLMUL(n) (((n) - 2u) << 18)  /* 2 to 16 */
#define RCC_CIR         (RCC_BASE + 0x08u)
#define   CIR_CSSC      BIT(23)
#define RCC_APB2RSTR    (RCC_BASE + 0x0Cu)
#define RCC_APB1RSTR    (RCC_BASE + 0x10u)
#define RCC_AHBENR      (RCC_BASE + 0x14u)
#define   AHB_DMA1      BIT(0)
#define   AHB_AFTER_RESET 0x14u              /* SRAM and flash interface in sleep */
#define RCC_APB2ENR     (RCC_BASE + 0x18u)
#define   APB2_AFIO     BIT(0)
#define   APB2_GPIO(port) BIT(2u + (port))   /* 0 = A */
#define   APB2_ADC1     BIT(9)
#define   APB2_TIM1     BIT(11)
#define   APB2_TIM8     BIT(13)
#define   APB2_USART1   BIT(14)
#define RCC_APB1ENR     (RCC_BASE + 0x1Cu)
#define   APB1_TIM2     BIT(0)
#define   APB1_TIM4     BIT(2)
#define   APB1_TIM5     BIT(3)
#define   APB1_TIM6     BIT(4)
#define   APB1_USART2   BIT(17)
#define   APB1_BKP      BIT(27)
#define   APB1_PWR      BIT(28)
#define RCC_BDCR        (RCC_BASE + 0x20u)
#define   BDCR_RTCSEL_MASK (3u << 8)
#define   BDCR_RTCSEL_HSE  (3u << 8)         /* crystal / 128 */
#define   BDCR_RTCEN    BIT(15)
#define   BDCR_BDRST    BIT(16)
#define RCC_CSR         (RCC_BASE + 0x24u)
#define   CSR_LSION     BIT(0)
#define   CSR_LSIRDY    BIT(1)
#define   CSR_RMVF      BIT(24)
#define   CSR_PINRSTF   BIT(26)
#define   CSR_PORRSTF   BIT(27)
#define   CSR_IWDGRSTF  BIT(29)

/* ---- flash interface: reading only; the write side is in boot/boot_flash.c and nowhere else (SF-16) ---- */
#define FLASH_ACR_ADDR  0x40022000u
#define   ACR_2_WAIT_STATES_PREFETCH 0x12u

/* ---- power, backup ---- */
#define PWR_CR          0x40007000u
#define   PWR_DBP       BIT(8)
#define BKP_DR(n)       (0x40006C00u + 4u * (n)) /* 1 to 10 */

/* ---- real-time clock: only as a counter of the crystal ---- */
#define RTC_CRL         0x40002804u
#define   RTC_RSF       BIT(3)
#define RTC_DIVL        0x40002814u

/* ---- pins ---- */
#define GPIO_BASE(port) (0x40010800u + 0x400u * (uint32_t)(port))
#define GPIO_CRL(port)  (GPIO_BASE(port) + 0x00u)
#define GPIO_CRH(port)  (GPIO_BASE(port) + 0x04u)
#define GPIO_IDR(port)  (GPIO_BASE(port) + 0x08u)
#define GPIO_BSRR(port) (GPIO_BASE(port) + 0x10u)
enum { /* configuration nibbles */
    PIN_ANALOG = 0x0, PIN_INPUT = 0x4, PIN_INPUT_PULL = 0x8,
    PIN_OUT_2MHZ = 0x2, PIN_OUT_OPEN_DRAIN = 0x5 /* 10 MHz */, PIN_ALT_2MHZ = 0xA, PIN_ALT_50MHZ = 0xB
};
#define AFIO_MAPR       0x40010004u
#define   MAPR_TIM2_PARTIAL_1 (1u << 8)      /* channels 1, 2 on PA15, PB3 */
#define   MAPR_JTAG_OFF (2u << 24)           /* serial-wire debug stays on */
#define AFIO_EXTICR(n)  (0x40010008u + 4u * (n)) /* 0 to 3: four lines each */
#define EXTI_IMR        0x40010400u
#define EXTI_RTSR       0x40010408u
#define EXTI_SWIER      0x40010410u
#define EXTI_PR         0x40010414u

/* ---- timers ---- */
#define TIM1_BASE       0x40012C00u
#define TIM8_BASE       0x40013400u
#define TIM2_BASE       0x40000000u
#define TIM4_BASE       0x40000800u
#define TIM5_BASE       0x40000C00u
#define TIM6_BASE       0x40001000u
#define TIM_CR1(t)      ((t) + 0x00u)
#define   TIM_CEN       BIT(0)
#define   TIM_ARPE      BIT(7)
#define TIM_SMCR(t)     ((t) + 0x08u)
#define   TIM_ENCODER_BOTH 3u
#define TIM_DIER(t)     ((t) + 0x0Cu)
#define   TIM_UIE       BIT(0)
#define TIM_SR(t)       ((t) + 0x10u)
#define TIM_EGR(t)      ((t) + 0x14u)
#define   TIM_UG        BIT(0)
#define TIM_CCMR1(t)    ((t) + 0x18u)
#define TIM_CCMR2(t)    ((t) + 0x1Cu)
#define   CCMR_PWM1_LOW  0x68u               /* channel 1 or 3: PWM mode 1, preloaded */
#define   CCMR_PWM1_HIGH 0x6800u             /* channel 2 or 4 */
#define   CCMR_ENCODER_INPUTS 0x3131u        /* both inputs direct, filter: 8 equal samples */
#define TIM_CCER(t)     ((t) + 0x20u)
#define   CCER_CC1E     BIT(0)
#define   CCER_CC2E     BIT(4)
#define   CCER_CC4E     BIT(12)
#define TIM_CNT(t)      ((t) + 0x24u)
#define TIM_PSC(t)      ((t) + 0x28u)
#define TIM_ARR(t)      ((t) + 0x2Cu)
#define TIM_CCR(t, ch)  ((t) + 0x30u + 4u * (ch)) /* 1 to 4 */
#define TIM_BDTR(t)     ((t) + 0x44u)
#define   BDTR_MOE      BIT(15)

/* ---- serial ports ---- */
#define USART1_BASE     0x40013800u
#define USART2_BASE     0x40004400u
#define USART_DR(u)     ((u) + 0x04u)
#define USART_BRR(u)    ((u) + 0x08u)
#define USART_CR1(u)    ((u) + 0x0Cu)
#define   USART_RE      BIT(2)
#define   USART_TE      BIT(3)
#define   USART_UE      BIT(13)
#define USART_CR3(u)    ((u) + 0x14u)
#define   USART_DMAR    BIT(6)
#define   USART_DMAT    BIT(7)

/* ---- DMA 1 ---- */
#define DMA1_ISR        0x40020000u
#define DMA1_IFCR       0x40020004u
#define   DMA_TCIF(ch)  BIT(4u * ((ch) - 1u) + 1u)
#define   DMA_ALL(ch)   (0xFu << (4u * ((ch) - 1u)))
#define DMA1_CCR(ch)    (0x40020008u + 20u * ((ch) - 1u))
#define   DMA_EN        BIT(0)
#define   DMA_DIR_OUT   BIT(4)               /* memory to peripheral */
#define   DMA_CIRC      BIT(5)
#define   DMA_MINC      BIT(7)
#define   DMA_PSIZE_16  BIT(8)
#define   DMA_MSIZE_16  BIT(10)
#define DMA1_CNDTR(ch)  (0x4002000Cu + 20u * ((ch) - 1u))
#define DMA1_CPAR(ch)   (0x40020010u + 20u * ((ch) - 1u))
#define DMA1_CMAR(ch)   (0x40020014u + 20u * ((ch) - 1u))

/* ---- analogue ---- */
#define ADC1_SR         0x40012400u
#define ADC1_CR1        0x40012404u
#define ADC1_CR2        0x40012408u
#define   ADC_ADON      BIT(0)
#define   ADC_CONT      BIT(1)
#define   ADC_CAL       BIT(2)
#define   ADC_RSTCAL    BIT(3)
#define   ADC_DMA       BIT(8)
#define   ADC_EXTSEL_SW (7u << 17)
#define   ADC_EXTTRIG   BIT(20)
#define   ADC_SWSTART   BIT(22)
#define ADC1_SMPR1      0x4001240Cu          /* channels 10 to 17 */
#define ADC1_SQR1       0x4001242Cu
#define ADC1_SQR3       0x40012434u
#define ADC1_DR         0x4001244Cu

/* ---- independent watchdog ---- */
#define IWDG_KR         0x40003000u
#define   IWDG_FEED     0xAAAAu
#define   IWDG_UNLOCK   0x5555u
#define   IWDG_START    0xCCCCu
#define IWDG_PR         0x40003004u
#define IWDG_RLR        0x40003008u
#define IWDG_SR         0x4000300Cu

/* ---- core (PM0056) ---- */
#define NVIC_ISER(n)    (0xE000E100u + 4u * (n))
#define NVIC_PRIO_WORD(irq) (0xE000E400u + ((irq) & ~3u))
#define IRQ_EXTI15_10   40u
#define IRQ_TIM6        54u
#define SCB_VTOR        0xE000ED08u
#define SCB_AIRCR       0xE000ED0Cu
#define   AIRCR_KEY     0x05FA0000u
#define   AIRCR_PRIGROUP_4_0 0x300u          /* four bits of priority, no subpriority */
#define   AIRCR_SYSRESETREQ BIT(2)
#define DEMCR           0xE000EDFCu
#define   DEMCR_TRCENA  BIT(24)
#define DWT_CTRL        0xE0001000u
#define   DWT_CYCCNTENA BIT(0)
#define DWT_CYCCNT      0xE0001004u

#define DBG_IDCODE      0xE0042000u          /* device and revision */
#define FLASH_SIZE_KB   0x1FFFF7E0u          /* low half-word */

#endif
