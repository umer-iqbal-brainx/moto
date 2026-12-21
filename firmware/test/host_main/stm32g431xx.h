/* Host shim: only what main.c needs from the device header (GPIO port pointers in board.h). */
#ifndef STM32G431XX_SHIM_H
#define STM32G431XX_SHIM_H
#include <stdint.h>
typedef struct { volatile uint32_t IDR, BSRR; } GPIO_TypeDef;
extern GPIO_TypeDef fakeA, fakeB, fakeC;
#define GPIOA (&fakeA)
#define GPIOB (&fakeB)
#define GPIOC (&fakeC)
#endif
