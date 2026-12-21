/* Register-level drivers for STM32G431CBT6 (no HAL).
   Reference: RM0440 (STM32G4 reference manual), DS12589 (STM32G431 datasheet).
   Items marked VERIFY must be checked against those documents on the first board. */
#include "hw.h"
#include "board.h"
#include "stm32g431xx.h"

#define PARAM_PAGE0     62u
#define PARAM_ADDR(p)   (0x08000000u + (PARAM_PAGE0 + (uint32_t)(p)) * 2048u)
static volatile bool ecc_error;

static volatile bool break_latched;
static volatile uint32_t ms_ticks;

static void delay_cycles(uint32_t n) { while (n--) __asm volatile("nop"); }

static void gpio_mode(GPIO_TypeDef *p, int pin, uint32_t mode, uint32_t af)
{
    p->MODER = (p->MODER & ~(3u << (pin * 2))) | (mode << (pin * 2));
    if (mode == 2u) {
        volatile uint32_t *afr = &p->AFR[pin >> 3];
        int sh = (pin & 7) * 4;
        *afr = (*afr & ~(0xFu << sh)) | (af << sh);
        p->OSPEEDR |= (3u << (pin * 2));
    }
}

static void clock_init(void)
{
    /* Range 1 boost mode is required above 150 MHz */
    RCC->APB1ENR1 |= RCC_APB1ENR1_PWREN;
    PWR->CR5 &= ~PWR_CR5_R1MODE;
    FLASH->ACR = FLASH_ACR_LATENCY_4WS | FLASH_ACR_PRFTEN | FLASH_ACR_ICEN | FLASH_ACR_DCEN;
    while ((FLASH->ACR & FLASH_ACR_LATENCY) != FLASH_ACR_LATENCY_4WS) {}

    RCC->CR |= RCC_CR_HSEON;
    uint32_t to = 2000000;
    while (!(RCC->CR & RCC_CR_HSERDY) && --to) {}
    uint32_t src = (RCC->CR & RCC_CR_HSERDY) ? RCC_PLLCFGR_PLLSRC_HSE : RCC_PLLCFGR_PLLSRC_HSI;
    uint32_t m = (src == RCC_PLLCFGR_PLLSRC_HSE) ? 1u : 3u;   /* /2 for 8 MHz HSE, /4 for 16 MHz HSI */
    if (src == RCC_PLLCFGR_PLLSRC_HSI) { RCC->CR |= RCC_CR_HSION; while (!(RCC->CR & RCC_CR_HSIRDY)) {} }
    RCC->PLLCFGR = src | (m << RCC_PLLCFGR_PLLM_Pos) | (85u << RCC_PLLCFGR_PLLN_Pos)
                 | (0u << RCC_PLLCFGR_PLLR_Pos) | RCC_PLLCFGR_PLLREN;     /* 4 MHz x 85 / 2 = 170 MHz */
    RCC->CR |= RCC_CR_PLLON;
    while (!(RCC->CR & RCC_CR_PLLRDY)) {}
    /* step through AHB /2 when switching to > 80 MHz (RM0440) */
    RCC->CFGR = (RCC->CFGR & ~RCC_CFGR_HPRE) | RCC_CFGR_HPRE_DIV2;
    RCC->CFGR = (RCC->CFGR & ~RCC_CFGR_SW) | RCC_CFGR_SW_PLL;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL) {}
    delay_cycles(200);
    RCC->CFGR &= ~RCC_CFGR_HPRE;
}

static void gpio_init(void)
{
    RCC->AHB2ENR |= RCC_AHB2ENR_GPIOAEN | RCC_AHB2ENR_GPIOBEN | RCC_AHB2ENR_GPIOCEN | RCC_AHB2ENR_GPIOFEN;
    /* PWM pins: drive low as GPIO first so the gate drivers see 0 until the timer owns them */
    GPIOA->BSRR = (1u << (PIN_UH + 16)) | (1u << (PIN_VH + 16)) | (1u << (PIN_WH + 16));
    GPIOB->BSRR = (1u << (PIN_UL + 16)) | (1u << (PIN_VL + 16)) | (1u << (PIN_WL + 16));
    gpio_mode(GPIOA, PIN_UH, 2, AF_TIM1_PA);
    gpio_mode(GPIOA, PIN_VH, 2, AF_TIM1_PA);
    gpio_mode(GPIOA, PIN_WH, 2, AF_TIM1_PA);
    gpio_mode(GPIOB, PIN_UL, 2, AF_TIM1_CH1N_CH2N);
    gpio_mode(GPIOB, PIN_VL, 2, AF_TIM1_CH1N_CH2N);
    gpio_mode(GPIOB, PIN_WL, 2, AF_TIM1_CH3N);
    gpio_mode(GPIOB, PIN_BKIN, 2, AF_TIM1_BKIN);
    /* analog */
    for (int p = 0; p <= 7; p++) gpio_mode(GPIOA, p, 3, 0);
    gpio_mode(GPIOB, 0, 3, 0); gpio_mode(GPIOB, 1, 3, 0); gpio_mode(GPIOB, 2, 3, 0);
    /* inputs (external pull-ups) */
    gpio_mode(GPIOB, HALL_A_PIN, 0, 0); gpio_mode(GPIOB, HALL_B_PIN, 0, 0); gpio_mode(GPIOB, HALL_C_PIN, 0, 0);
    gpio_mode(GPIOC, 13, 0, 0); gpio_mode(GPIOC, 14, 0, 0); gpio_mode(GPIOC, 15, 0, 0);
    gpio_mode(GPIOB, 9, 0, 0); gpio_mode(GPIOA, 15, 0, 0); gpio_mode(GPIOB, 11, 0, 0);
    /* speed pulse output */
    GPIOB->BSRR = (1u << (8 + 16));
    gpio_mode(GPIOB, 8, 1, 0);
    /* USART2 PB3/PB4, USART3 PB10 open drain */
    gpio_mode(GPIOB, 3, 2, 7); gpio_mode(GPIOB, 4, 2, 7);
    gpio_mode(GPIOB, 10, 2, 7);
    GPIOB->OTYPER |= (1u << 10);
}

static void tim1_init(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_TIM1EN;
    TIM1->CR1 = TIM_CR1_CMS_0 | TIM_CR1_ARPE;               /* centre-aligned mode 1 */
    TIM1->PSC = 0;
    TIM1->ARR = PWM_ARR;
    TIM1->RCR = 1;                                         /* update once per PWM period */
    TIM1->CCMR1 = (6u << TIM_CCMR1_OC1M_Pos) | TIM_CCMR1_OC1PE | (6u << TIM_CCMR1_OC2M_Pos) | TIM_CCMR1_OC2PE;
    TIM1->CCMR2 = (6u << TIM_CCMR2_OC3M_Pos) | TIM_CCMR2_OC3PE | (7u << TIM_CCMR2_OC4M_Pos) | TIM_CCMR2_OC4PE;
    TIM1->CCR1 = TIM1->CCR2 = TIM1->CCR3 = PWM_ARR / 2;
    TIM1->CCR4 = PWM_ARR - 1;                              /* ADC trigger at the counter peak: low sides on */
    TIM1->CCER = TIM_CCER_CC1E | TIM_CCER_CC1NE | TIM_CCER_CC2E | TIM_CCER_CC2NE | TIM_CCER_CC3E | TIM_CCER_CC3NE;
    TIM1->CR2 = 0;                                         /* idle states low (OISx = 0) */
    /* dead time, break on PB12 active low with filter, off-state outputs inactive, lock level 1 */
    TIM1->BDTR = (DEADTIME_DTG << TIM_BDTR_DTG_Pos) | TIM_BDTR_BKE | (6u << TIM_BDTR_BKF_Pos)   /* fDTS/4, N=6: about 140 ns filter against shunt di/dt spikes */
               | TIM_BDTR_OSSR | TIM_BDTR_OSSI | TIM_BDTR_LOCK_0;
    TIM1->DIER = TIM_DIER_BIE;
    TIM1->EGR = TIM_EGR_UG;
    TIM1->SR = 0;
    NVIC_SetPriority(TIM1_BRK_TIM15_IRQn, 0);
    NVIC_EnableIRQ(TIM1_BRK_TIM15_IRQn);
    TIM1->CR1 |= TIM_CR1_CEN;
}

void TIM1_BRK_TIM15_IRQHandler(void)
{
    if (TIM1->SR & TIM_SR_BIF) {
        TIM1->DIER &= ~TIM_DIER_BIE;                       /* a held break must not re-enter forever; re-armed on clear */
        TIM1->SR = ~TIM_SR_BIF;
        break_latched = true;                              /* MOE already cleared by hardware */
    }
}

/* NMI: flash ECC double error (half-written page) -> flag and return; anything else -> outputs off and hang (IWDG) */
void NMI_Handler(void)
{
    if (FLASH->ECCR & FLASH_ECCR_ECCD) { FLASH->ECCR |= FLASH_ECCR_ECCD; ecc_error = true; return; }
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    for (;;) {}
}

static void opamp_init(void)
{
    RCC->APB2ENR |= RCC_APB2ENR_SYSCFGEN;
    /* PGA, non-inverting gain 16 (PGGAIN = 00011) for 2 x 0.5 mOhm shunts in parallel (0.25 mOhm), VINP0, output on pin */
    uint32_t csr = OPAMP_CSR_OPAMPxEN | (2u << OPAMP_CSR_VMSEL_Pos) | (3u << OPAMP_CSR_PGGAIN_Pos)
                 | OPAMP_CSR_HIGHSPEEDEN;
    OPAMP1->CSR = csr;   /* VINP0 = PA1, VOUT = PA2 */
    OPAMP2->CSR = csr;   /* VINP0 = PA7, VOUT = PA6 */
    OPAMP3->CSR = csr;   /* VINP0 = PB0, VOUT = PB1 */
}

static void adc_enable(ADC_TypeDef *a)
{
    a->CR &= ~ADC_CR_DEEPPWD;
    a->CR |= ADC_CR_ADVREGEN;
    delay_cycles(170 * 25);                                /* tADCVREG_STUP 20 us */
    a->CR |= ADC_CR_ADCAL;
    while (a->CR & ADC_CR_ADCAL) {}
    delay_cycles(100);
    a->ISR = ADC_ISR_ADRDY;
    a->CR |= ADC_CR_ADEN;
    while (!(a->ISR & ADC_ISR_ADRDY)) {}
}

static void adc_init(void)
{
    RCC->AHB2ENR |= RCC_AHB2ENR_ADC12EN;
    ADC12_COMMON->CCR = (3u << ADC_CCR_CKMODE_Pos);         /* HCLK/4 = 42.5 MHz */
    adc_enable(ADC1);
    adc_enable(ADC2);
    /* sample times: 12.5 cycles (code 2) for currents/vbus, 47.5 cycles (code 4) for slow signals */
    ADC1->SMPR1 = (2u << (3 * ADC_CH_IU)) | (4u << (3 * ADC_CH_THROTTLE));
    ADC1->SMPR2 = (2u << (3 * (ADC_CH_IW - 10)));
    ADC2->SMPR1 = (2u << (3 * ADC_CH_IV)) | (2u << (3 * ADC_CH_VBUS));
    ADC2->SMPR2 = (4u << (3 * (ADC_CH_NTC_FET - 10))) | (4u << (3 * (ADC_CH_NTC_MOT - 10)))
                | (4u << (3 * (ADC_CH_SPEEDSEL - 10)));
    /* injected: 2 conversions each, triggered by TIM1 CC4 rising edge */
    uint32_t trig = (ADC_JEXTSEL_TIM1_CC4 << ADC_JSQR_JEXTSEL_Pos) | (1u << ADC_JSQR_JEXTEN_Pos) | (1u << ADC_JSQR_JL_Pos);
    ADC1->JSQR = trig | (ADC_CH_IU << ADC_JSQR_JSQ1_Pos) | (ADC_CH_IW << ADC_JSQR_JSQ2_Pos);
    ADC2->JSQR = trig | (ADC_CH_IV << ADC_JSQR_JSQ1_Pos) | (ADC_CH_VBUS << ADC_JSQR_JSQ2_Pos);
    ADC1->IER = ADC_IER_JEOSIE;
    ADC1->CR |= ADC_CR_JADSTART;
    ADC2->CR |= ADC_CR_JADSTART;
    NVIC_SetPriority(ADC1_2_IRQn, 1);
    NVIC_EnableIRQ(ADC1_2_IRQn);
}

static void tim2_init(void)
{
    RCC->APB1ENR1 |= RCC_APB1ENR1_TIM2EN;
    TIM2->PSC = SYSCLK_HZ / 1000000u - 1u;
    TIM2->ARR = 0xFFFFFFFFu;
    TIM2->EGR = TIM_EGR_UG;
    TIM2->CR1 = TIM_CR1_CEN;
}

static void exti_init(void)
{
    /* PB5, PB6, PB7 -> EXTI5..7, both edges */
    SYSCFG->EXTICR[1] = (SYSCFG->EXTICR[1] & ~0xFFF0u) | (1u << 4) | (1u << 8) | (1u << 12);
    EXTI->RTSR1 |= (7u << 5);
    EXTI->FTSR1 |= (7u << 5);
    EXTI->IMR1 |= (7u << 5);
    NVIC_SetPriority(EXTI9_5_IRQn, 2);
    NVIC_EnableIRQ(EXTI9_5_IRQn);
}

static void uart_init(void)
{
    RCC->APB1ENR1 |= RCC_APB1ENR1_USART2EN | RCC_APB1ENR1_USART3EN;
    USART2->BRR = SYSCLK_HZ / CONFIG_BAUD;
    USART2->CR1 = USART_CR1_FIFOEN | USART_CR1_TE | USART_CR1_RE | USART_CR1_UE;   /* 8-byte RX FIFO */
    USART3->BRR = SYSCLK_HZ / DISPLAY_BAUD;
    USART3->CR3 = USART_CR3_HDSEL;
    USART3->CR1 = USART_CR1_TE | USART_CR1_RE | USART_CR1_UE;
}

static void iwdg_init(void)
{
    IWDG->KR = 0xCCCCu;            /* start */
    IWDG->KR = 0x5555u;            /* unlock */
    IWDG->PR = 3u;                 /* /32 -> 1 kHz from 32 kHz LSI */
    IWDG->RLR = 100u;              /* 100 ms */
    while (IWDG->SR) {}
    IWDG->KR = 0xAAAAu;
}

void SysTick_Handler(void) { ms_ticks++; }
uint32_t hw_millis(void) { return ms_ticks; }

void ADC1_2_IRQHandler(void)
{
    ADC1->ISR = ADC_ISR_JEOS;
    app_current_loop();
}

void EXTI9_5_IRQHandler(void)
{
    uint32_t pr = EXTI->PR1 & (7u << 5);
    EXTI->PR1 = pr;
    uint32_t t = TIM2->CNT;
    uint8_t s1 = hw_hall_read();
    delay_cycles(170 * 3);                                 /* about 3 us: glitches shorter than this are ignored */
    if (hw_hall_read() != s1) return;
    app_hall_edge(t, s1);
}

void hw_init(void)
{
    clock_init();
    gpio_init();
    tim2_init();
    opamp_init();
    delay_cycles(170 * 60);                                /* op-amp start-up: outputs must settle before the break input is armed */
    DBGMCU->APB2FZ |= DBGMCU_APB2FZ_DBG_TIM1_STOP;        /* debugger halt stops TIM1 and disables its outputs */
    tim1_init();
    adc_init();
    exti_init();
    uart_init();
    SysTick_Config(SYSCLK_HZ / 1000u);
    NVIC_SetPriority(SysTick_IRQn, 3);
    iwdg_init();
}

uint32_t hw_micros(void) { return TIM2->CNT; }

uint8_t hw_hall_read(void)
{
    uint32_t idr = HALL_PORT->IDR;
    return (uint8_t)(((idr >> HALL_A_PIN) & 1u) | (((idr >> HALL_B_PIN) & 1u) << 1) | (((idr >> HALL_C_PIN) & 1u) << 2));
}

void hw_pwm_set(float da, float db, float dc)
{
    TIM1->CCR1 = (uint32_t)(da * PWM_ARR);
    TIM1->CCR2 = (uint32_t)(db * PWM_ARR);
    TIM1->CCR3 = (uint32_t)(dc * PWM_ARR);
}

void hw_pwm_enable(bool on)
{
    if (on && !break_latched) TIM1->BDTR |= TIM_BDTR_MOE;
    else TIM1->BDTR &= ~TIM_BDTR_MOE;
}

bool hw_pwm_enabled(void) { return (TIM1->BDTR & TIM_BDTR_MOE) != 0; }
bool hw_break_latched(void) { return break_latched; }
bool hw_break_input_active(void) { return (GPIOB->IDR & (1u << PIN_BKIN)) == 0; }
void hw_break_clear(void)
{
    /* the break input must be released (comparators back to normal) before clearing */
    if (hw_break_input_active()) return;
    TIM1->SR = ~TIM_SR_BIF;
    break_latched = false;
    TIM1->DIER |= TIM_DIER_BIE;
}

void hw_fast_read(hw_fast_samples_t *s)
{
    s->iu = (uint16_t)ADC1->JDR1;
    s->iw = (uint16_t)ADC1->JDR2;
    s->iv = (uint16_t)ADC2->JDR1;
    s->vbus = (uint16_t)ADC2->JDR2;
}

uint16_t hw_adc_regular(uint8_t adc, uint8_t ch)
{
    ADC_TypeDef *a = (adc == 1) ? ADC1 : ADC2;
    a->SQR1 = ((uint32_t)ch << ADC_SQR1_SQ1_Pos);           /* L = 0: one conversion */
    a->ISR = ADC_ISR_EOC;
    a->CR |= ADC_CR_ADSTART;
    uint32_t to = 20000;
    while (!(a->ISR & ADC_ISR_EOC) && --to) {}
    return (uint16_t)a->DR;
}

bool hw_input(void *port, int pin) { return (((GPIO_TypeDef *)port)->IDR & (1u << pin)) == 0; }
void hw_output(void *port, int pin, bool high)
{
    ((GPIO_TypeDef *)port)->BSRR = high ? (1u << pin) : (1u << (pin + 16));
}

void hw_watchdog_kick(void) { IWDG->KR = 0xAAAAu; }
bool hw_reset_was_watchdog(void)
{
    bool w = (RCC->CSR & RCC_CSR_IWDGRSTF) != 0;
    RCC->CSR |= RCC_CSR_RMVF;
    return w;
}

/* config RX ring: drained on every main-loop pass (the USART has a single-byte RDR) */
#define CFG_RXN 128u
static uint8_t cfg_rx[CFG_RXN];
static uint16_t rx_h, rx_t;
static void cfg_rx_drain(void)
{
    while (USART2->ISR & (USART_ISR_RXNE | USART_ISR_ORE)) {
        if (USART2->ISR & USART_ISR_ORE) USART2->ICR = USART_ICR_ORECF;
        if (!(USART2->ISR & USART_ISR_RXNE)) break;
        uint8_t c = (uint8_t)(USART2->RDR & 0xFF);
        uint16_t n = (uint16_t)((rx_h + 1u) % CFG_RXN);
        if (n != rx_t) { cfg_rx[rx_h] = c; rx_h = n; }
    }
}

/* non-blocking TX ring buffers, drained by hw_uart_poll() from the main loop */
#define CFG_TXN 1024u
#define DSP_TXN 64u
static uint8_t cfg_tx[CFG_TXN], dsp_tx[DSP_TXN];
static uint16_t cfg_h, cfg_t, dsp_h, dsp_t;

void hw_uart_config_write(const char *s)
{
    while (*s) {
        uint16_t n = (uint16_t)((cfg_h + 1u) % CFG_TXN);
        if (n == cfg_t) return;                            /* full: drop the rest rather than block */
        cfg_tx[cfg_h] = (uint8_t)*s++; cfg_h = n;
    }
}
int hw_uart_config_getc(void)
{
    cfg_rx_drain();
    if (rx_t == rx_h) return -1;
    int c = cfg_rx[rx_t]; rx_t = (uint16_t)((rx_t + 1u) % CFG_RXN);
    return c;
}
void hw_uart_display_write(const uint8_t *b, int n)
{
    for (int i = 0; i < n; i++) {
        uint16_t nx = (uint16_t)((dsp_h + 1u) % DSP_TXN);
        if (nx == dsp_t) return;
        dsp_tx[dsp_h] = b[i]; dsp_h = nx;
    }
}
int hw_uart_display_getc(void)
{
    if (USART3->ISR & USART_ISR_ORE) USART3->ICR = USART_ICR_ORECF;
    return (USART3->ISR & USART_ISR_RXNE) ? (int)(USART3->RDR & 0xFF) : -1;
}
uint32_t hw_irq_lock(void) { uint32_t k = __get_PRIMASK(); __disable_irq(); return k; }
void hw_irq_unlock(uint32_t key) { __set_PRIMASK(key); }

void hw_uart_poll(void)
{
    cfg_rx_drain();
    for (int k = 0; k < 16 && cfg_t != cfg_h && (USART2->ISR & USART_ISR_TXE); k++) {
        USART2->TDR = cfg_tx[cfg_t]; cfg_t = (uint16_t)((cfg_t + 1u) % CFG_TXN);
    }
    if (dsp_t != dsp_h && (USART3->ISR & USART_ISR_TXE)) {
        USART3->TDR = dsp_tx[dsp_t]; dsp_t = (uint16_t)((dsp_t + 1u) % DSP_TXN);
    }
}

const void *hw_flash_page(int page) { return (const void *)PARAM_ADDR(page); }
void hw_flash_ecc_clear(void) { ecc_error = false; }
bool hw_flash_ecc_error(void) { return ecc_error; }

bool hw_flash_write_page(int page, const void *data, uint32_t len)
{
    if (len > 2048u) return false;
    __disable_irq();
    while (FLASH->SR & FLASH_SR_BSY) {}
    if (FLASH->CR & FLASH_CR_LOCK) { FLASH->KEYR = 0x45670123u; FLASH->KEYR = 0xCDEF89ABu; }
    FLASH->SR = FLASH->SR;                                 /* clear error flags */
    FLASH->CR = FLASH_CR_PER | ((PARAM_PAGE0 + (uint32_t)page) << FLASH_CR_PNB_Pos);
    FLASH->CR |= FLASH_CR_STRT;
    while (FLASH->SR & FLASH_SR_BSY) {}
    FLASH->CR = FLASH_CR_PG;
    const uint32_t *src = (const uint32_t *)data;
    volatile uint32_t *dst = (volatile uint32_t *)PARAM_ADDR(page);
    for (uint32_t i = 0; i < (len + 7u) / 8u; i++) {
        dst[2 * i] = src[2 * i];
        dst[2 * i + 1] = src[2 * i + 1];
        while (FLASH->SR & FLASH_SR_BSY) {}
    }
    FLASH->CR = FLASH_CR_LOCK;
    FLASH->ACR &= ~(FLASH_ACR_DCEN | FLASH_ACR_ICEN);       /* flush caches after erase/program (RM0440 3.3.3) */
    FLASH->ACR |= FLASH_ACR_DCRST | FLASH_ACR_ICRST;
    FLASH->ACR &= ~(FLASH_ACR_DCRST | FLASH_ACR_ICRST);
    FLASH->ACR |= FLASH_ACR_DCEN | FLASH_ACR_ICEN;
    __enable_irq();
    return (FLASH->SR & (FLASH_SR_PGAERR | FLASH_SR_PROGERR | FLASH_SR_WRPERR)) == 0;
}
