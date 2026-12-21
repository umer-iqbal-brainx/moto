/* Field-oriented control math: no hardware access, host-testable. */
#ifndef FOC_H
#define FOC_H

#include <stdint.h>

#define FOC_PI      3.14159265358979f
#define FOC_2PI     6.28318530717959f
#define FOC_SQRT3   1.73205080756888f
#define FOC_INV_SQRT3 0.57735026918963f

typedef struct { float a, b; } ab_t;     /* alpha-beta */
typedef struct { float d, q; } dq_t;

typedef struct {
    float kp, ki, ts;       /* gains and sample time */
    float integ;            /* integrator state */
    float out_min, out_max; /* output clamp (updated each call for the voltage circle) */
} pi_t;

typedef struct {
    float duty_a, duty_b, duty_c;   /* 0..1 high-side duty */
    float vmag_ratio;               /* |Vref| / max linear voltage, >1 means clipped */
} svpwm_t;

float foc_wrap(float angle);                         /* wrap to [-pi, pi) */
void  foc_sincos(float angle, float *s, float *c);   /* max error < 2e-4 */
float foc_atan2(float y, float x);                   /* max error < 2e-4 rad, no libm */
ab_t  foc_clarke(float ia, float ib, float ic);
dq_t  foc_park(ab_t x, float s, float c);
ab_t  foc_ipark(dq_t x, float s, float c);
void  foc_pi_init(pi_t *p, float kp, float ki, float ts);
float foc_pi_run(pi_t *p, float err);
/* Space-vector PWM. v is the alpha-beta voltage, vdc the bus voltage, dmax the max duty (e.g. 0.95).
   Voltage is scaled down to the inscribed circle if needed. */
svpwm_t foc_svpwm(ab_t v, float vdc, float dmax);
/* Limit a dq voltage vector to vmax keeping the d priority used by the current loop. */
dq_t  foc_limit_circle(dq_t v, float vmax);

#endif
