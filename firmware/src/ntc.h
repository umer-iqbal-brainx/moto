/* NTC temperature from ADC count: beta equation (no table, no libm). */
#ifndef NTC_H
#define NTC_H
#include <stdint.h>
float ntc_ln(float x);                                   /* natural log, |error| < 2e-5 for x > 0 */
/* NTC to ground, pull-up r_pull to the ADC reference; returns deg C, clamped to -40..250 */
float ntc_temp_c(uint16_t adc, float beta, float r25, float r_pull);
#endif
