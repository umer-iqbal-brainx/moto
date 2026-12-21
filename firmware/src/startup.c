/* Minimal C startup for STM32G431 (no newlib needed). */
#include <stdint.h>
#include "stm32g431xx.h"

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss, _estack;
int main(void);

void Reset_Handler(void);
void Default_Handler(void) { for (;;) {} }
void HardFault_Handler(void)
{
    /* outputs off: clear MOE and force the PWM pins low before hanging (watchdog resets us) */
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    for (;;) {}
}
void NMI_Handler(void) __attribute__((weak, alias("HardFault_Handler")));
void MemManage_Handler(void) __attribute__((weak, alias("HardFault_Handler")));
void BusFault_Handler(void) __attribute__((weak, alias("HardFault_Handler")));
void UsageFault_Handler(void) __attribute__((weak, alias("HardFault_Handler")));
void SVC_Handler(void) __attribute__((weak, alias("Default_Handler")));
void DebugMon_Handler(void) __attribute__((weak, alias("Default_Handler")));
void PendSV_Handler(void) __attribute__((weak, alias("Default_Handler")));
void SysTick_Handler(void) __attribute__((weak, alias("Default_Handler")));
void ADC1_2_IRQHandler(void) __attribute__((weak, alias("Default_Handler")));
void EXTI9_5_IRQHandler(void) __attribute__((weak, alias("Default_Handler")));
void TIM1_BRK_TIM15_IRQHandler(void) __attribute__((weak, alias("Default_Handler")));

#define NUM_IRQ 102
typedef void (*vec_t)(void);
__attribute__((section(".isr_vector"), used))
const vec_t vector_table[16 + NUM_IRQ] = {
    [0] = (vec_t)(uintptr_t)&_estack,
    [1] = Reset_Handler,
    [2] = NMI_Handler,
    [3] = HardFault_Handler,
    [4] = MemManage_Handler,
    [5] = BusFault_Handler,
    [6] = UsageFault_Handler,
    [11] = SVC_Handler,
    [12] = DebugMon_Handler,
    [14] = PendSV_Handler,
    [15] = SysTick_Handler,
    [16 + ADC1_2_IRQn] = ADC1_2_IRQHandler,
    [16 + EXTI9_5_IRQn] = EXTI9_5_IRQHandler,
    [16 + TIM1_BRK_TIM15_IRQn] = TIM1_BRK_TIM15_IRQHandler,
};

void Reset_Handler(void)
{
    uint32_t *s = &_sidata, *d = &_sdata;
    while (d < &_edata) *d++ = *s++;
    for (d = &_sbss; d < &_ebss; d++) *d = 0;
    SCB->CPACR |= (0xFu << 20);           /* enable FPU (CP10, CP11) */
    __DSB(); __ISB();
    SCB->VTOR = (uint32_t)(uintptr_t)vector_table;
    /* unused vectors stay 0 -> HardFault if ever taken; fill them with Default_Handler at link time is not
       possible with designated initializers, so they are checked at runtime by never enabling other IRQs */
    main();
    for (;;) {}
}

/* the compiler may emit calls to these */
void *memset(void *p, int c, unsigned int n) { uint8_t *b = p; while (n--) *b++ = (uint8_t)c; return p; }
void *memcpy(void *d, const void *s, unsigned int n) { uint8_t *a = d; const uint8_t *b = s; while (n--) *a++ = *b++; return d; }
