/* Board pin map: must match controller/kicad schematic (U1 STM32G431CBT6, LQFP48).
   VERIFY every alternate function and ADC channel against ST DS12589 (STM32G431xx datasheet)
   tables "Alternate function" and "ADC channels" before the first power-up. */
#ifndef BOARD_H
#define BOARD_H

#define SYSCLK_HZ        170000000u
#define HSE_HZ           8000000u
#define PWM_HZ           16000u
#define PWM_ARR          (SYSCLK_HZ / (2u * PWM_HZ))     /* centre-aligned: 5312 */
#define PWM_DMAX         0.95f
#define DEADTIME_DTG     149u   /* 0x80 + 21: (64 + 21) x 2 x 5.88 ns = 1000 ns (review 2: 500 ns too short with real driver strength) */
#define CTRL_TS          (1.0f / PWM_HZ)

/* PWM (TIM1) */
#define PIN_UH  /* PA8  TIM1_CH1  AF6 */ 8
#define PIN_VH  /* PA9  TIM1_CH2  AF6 */ 9
#define PIN_WH  /* PA10 TIM1_CH3  AF6 */ 10
#define PIN_UL  /* PB13 TIM1_CH1N AF6 */ 13
#define PIN_VL  /* PB14 TIM1_CH2N AF6 */ 14
#define PIN_WL  /* PB15 TIM1_CH3N AF4 (verify) */ 15
#define PIN_BKIN /* PB12 TIM1_BKIN AF6, active low from LM339 wired-OR */ 12
#define AF_TIM1_PA 6u
#define AF_TIM1_CH1N_CH2N 6u
#define AF_TIM1_CH3N 4u
#define AF_TIM1_BKIN 6u

/* Analog (ADC12 clock = HCLK/4) */
/* PA0 VBUS  ADC12_IN1 | PA1 OPAMP1_VINP (Iu shunt) | PA2 OPAMP1_VOUT ADC1_IN3
   PA3 THROTTLE ADC1_IN4 | PA4 NTC_FET ADC2_IN17 | PA5 NTC_MOTOR ADC2_IN13
   PA6 OPAMP2_VOUT ADC2_IN3 | PA7 OPAMP2_VINP (Iv shunt)
   PB0 OPAMP3_VINP (Iw shunt) | PB1 OPAMP3_VOUT ADC1_IN12 | PB2 SPEED_SEL ADC2_IN12 */
#define ADC_CH_IU        3u   /* ADC1 */
#define ADC_CH_IW        12u  /* ADC1 */
#define ADC_CH_IV        3u   /* ADC2 */
#define ADC_CH_VBUS      1u   /* ADC2 (PA0 is shared by ADC1/2) */
#define ADC_CH_THROTTLE  4u   /* ADC1 regular */
#define ADC_CH_NTC_FET   17u  /* ADC2 regular */
#define ADC_CH_NTC_MOT   13u  /* ADC2 regular */
#define ADC_CH_SPEEDSEL  12u  /* ADC2 regular */
#define ADC_JEXTSEL_TIM1_CC4 1u   /* RM0440 injected trigger table: verify */

/* Halls PB5 PB6 PB7 (EXTI 5,6,7), external 4.7k pull-ups to 5 V, FT pins */
#define HALL_PORT        GPIOB
#define HALL_A_PIN       5
#define HALL_B_PIN       6
#define HALL_C_PIN       7

/* Digital inputs, active LOW (switch to ground) after conditioning */
#define IN_BRAKE         GPIOC, 13
#define IN_CRUISE        GPIOC, 14
#define IN_SIDESTAND     GPIOC, 15
#define IN_REVERSE       GPIOB, 9
#define IN_PARK          GPIOA, 15
#define IN_ANTITHEFT     GPIOB, 11

/* Outputs */
#define OUT_SPEED_PULSE  GPIOB, 8     /* PB8-BOOT0: keep low at reset; set option nSWBOOT0 = 0 */

/* Serial */
/* USART3 TX PB10 AF7, half-duplex one-wire display bus (open drain, 5 V pull-up on board) */
/* USART2 TX PB3 AF7 / RX PB4 AF7: configuration port (PC tool or Bluetooth module) */
#define DISPLAY_BAUD     9600u
#define CONFIG_BAUD      115200u

/* FDCAN1 PA11 RX / PA12 TX AF9: hardware fitted, firmware support not implemented yet. */

#endif
