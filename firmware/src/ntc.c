#include "ntc.h"

float ntc_ln(float x)
{
    if (!(x > 0.0f)) return -100.0f;
    union { float f; uint32_t u; } v = { .f = x };
    uint32_t u = v.u;
    int e = (int)((u >> 23) & 0xFF) - 127;
    u = (u & 0x007FFFFFu) | 0x3F800000u;                 /* mantissa in [1, 2) */
    v.u = u;
    float m = v.f;
    if (m > 1.41421356f) { m *= 0.5f; e++; }              /* m in [0.707, 1.414) */
    float t = (m - 1.0f) / (m + 1.0f);                   /* ln m = 2 atanh t, |t| < 0.172 */
    float t2 = t * t;
    float s = t * (2.0f + t2 * (0.6666667f + t2 * (0.4f + t2 * 0.2857143f)));
    return s + (float)e * 0.69314718f;
}

float ntc_temp_c(uint16_t adc, float beta, float r25, float r_pull)
{
    if (adc < 1u) adc = 1u;
    if (adc > 4094u) adc = 4094u;
    float r = r_pull * (float)adc / (4095.0f - (float)adc);
    float inv = 1.0f / 298.15f + ntc_ln(r / r25) / beta;
    float t = 1.0f / inv - 273.15f;
    if (t < -40.0f) t = -40.0f;
    if (t > 250.0f) t = 250.0f;
    return t;
}
