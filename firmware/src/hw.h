/* Target hardware layer for STM32G431CBT6. */
#ifndef HW_H
#define HW_H

#include <stdint.h>
#include <stdbool.h>

typedef struct {
    uint16_t iu, iv, iw, vbus;   /* injected raw samples */
} hw_fast_samples_t;

void     hw_init(void);
uint32_t hw_millis(void);
/* application callbacks, called from interrupt context */
void     app_current_loop(void);                          /* 16 kHz, after injected ADC */
void     app_hall_edge(uint32_t t_us, uint8_t state);       /* any hall edge */
uint32_t hw_micros(void);                 /* TIM2 free-running, 1 MHz */
uint8_t  hw_hall_read(void);              /* bit0 A, bit1 B, bit2 C */
void     hw_pwm_set(float da, float db, float dc);   /* 0..1 high-side duty */
void     hw_pwm_enable(bool on);          /* sets/clears MOE */
bool     hw_pwm_enabled(void);
bool     hw_break_latched(void);          /* hardware break occurred since last clear */
void     hw_break_clear(void);
void     hw_fast_read(hw_fast_samples_t *s);
uint16_t hw_adc_regular(uint8_t adc, uint8_t channel);  /* blocking, ~2 us */
bool     hw_input(void *port, int pin);   /* true = active (pin low) */
void     hw_output(void *port, int pin, bool high);
void     hw_watchdog_kick(void);
bool     hw_reset_was_watchdog(void);
/* serial */
void     hw_uart_config_write(const char *s);
int      hw_uart_config_getc(void);       /* -1 if none */
void     hw_uart_display_write(const uint8_t *b, int n);
int      hw_uart_display_getc(void);
/* flash parameter page */
bool     hw_flash_write_page(int page, const void *data, uint32_t len);   /* page 0 or 1 (flash pages 62, 63) */
const void *hw_flash_page(int page);
void     hw_flash_ecc_clear(void);
bool     hw_flash_ecc_error(void);
bool     hw_break_input_active(void);      /* raw: BKIN pin low now */
void     hw_uart_poll(void);
uint32_t hw_irq_lock(void);                /* disable interrupts, return previous PRIMASK */
void     hw_irq_unlock(uint32_t key);               /* non-blocking TX: call every loop iteration */

#endif
