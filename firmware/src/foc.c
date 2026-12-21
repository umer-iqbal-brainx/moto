#include "foc.h"

static inline float fsqrt(float x) { return __builtin_sqrtf(x); }

float foc_wrap(float a)
{
    while (a >= FOC_PI)  a -= FOC_2PI;
    while (a < -FOC_PI)  a += FOC_2PI;
    return a;
}

/* sin on [-pi/2, pi/2]: odd polynomial (Taylor to x^11 is < 6e-8 on this range). */
static float sin_core(float x)
{
    const float x2 = x * x;
    return x * (1.0f + x2 * (-1.0f / 6 + x2 * (1.0f / 120 + x2 * (-1.0f / 5040
           + x2 * (1.0f / 362880 + x2 * (-1.0f / 39916800))))));
}

void foc_sincos(float a, float *s, float *c)
{
    a = foc_wrap(a);
    /* sin */
    float xs = a;
    if (xs > FOC_PI / 2)       xs = FOC_PI - xs;
    else if (xs < -FOC_PI / 2) xs = -FOC_PI - xs;
    *s = sin_core(xs);
    /* cos(a) = sin(a + pi/2) */
    float xc = foc_wrap(a + FOC_PI / 2);
    if (xc > FOC_PI / 2)       xc = FOC_PI - xc;
    else if (xc < -FOC_PI / 2) xc = -FOC_PI - xc;
    *c = sin_core(xc);
}

/* atan on [0, 1]: odd minimax-style polynomial, then octant reconstruction */
static float atan_core(float z)
{
    const float z2 = z * z;
    return z * (0.99997726f + z2 * (-0.33262347f + z2 * (0.19354346f + z2 * (-0.11643287f
           + z2 * (0.05265332f + z2 * (-0.01172120f))))));
}

float foc_atan2(float y, float x)
{
    float ax = x < 0 ? -x : x, ay = y < 0 ? -y : y;
    if (ax == 0.0f && ay == 0.0f) return 0.0f;
    float a = (ay <= ax) ? atan_core(ay / ax) : (FOC_PI / 2 - atan_core(ax / ay));
    if (x < 0) a = FOC_PI - a;
    return (y < 0) ? -a : a;
}

ab_t foc_clarke(float ia, float ib, float ic)
{
    /* amplitude-invariant; uses all three for noise averaging */
    ab_t r;
    r.a = (2.0f * ia - ib - ic) * (1.0f / 3.0f);
    r.b = (ib - ic) * FOC_INV_SQRT3;
    return r;
}

dq_t foc_park(ab_t x, float s, float c)
{
    dq_t r;
    r.d = x.a * c + x.b * s;
    r.q = -x.a * s + x.b * c;
    return r;
}

ab_t foc_ipark(dq_t x, float s, float c)
{
    ab_t r;
    r.a = x.d * c - x.q * s;
    r.b = x.d * s + x.q * c;
    return r;
}

void foc_pi_init(pi_t *p, float kp, float ki, float ts)
{
    p->kp = kp; p->ki = ki; p->ts = ts;
    p->integ = 0.0f; p->out_min = -1e9f; p->out_max = 1e9f;
}

float foc_pi_run(pi_t *p, float err)
{
    float prop = p->kp * err;
    float integ = p->integ + p->ki * p->ts * err;
    float out = prop + integ;
    /* conditional integration anti-windup */
    if (out > p->out_max) {
        out = p->out_max;
        if (err < 0) p->integ = integ;              /* allow unwinding only */
    } else if (out < p->out_min) {
        out = p->out_min;
        if (err > 0) p->integ = integ;
    } else {
        p->integ = integ;
    }
    /* keep the integrator itself bounded */
    if (p->integ > p->out_max) p->integ = p->out_max;
    if (p->integ < p->out_min) p->integ = p->out_min;
    return out;
}

dq_t foc_limit_circle(dq_t v, float vmax)
{
    float m2 = v.d * v.d + v.q * v.q;
    if (m2 > vmax * vmax && m2 > 0.0f) {
        /* keep d (needed for decoupling / field weakening), shorten q */
        if (v.d > vmax) v.d = vmax;
        if (v.d < -vmax) v.d = -vmax;
        float qmax = fsqrt(vmax * vmax - v.d * v.d);
        if (v.q > qmax) v.q = qmax;
        if (v.q < -qmax) v.q = -qmax;
    }
    return v;
}

svpwm_t foc_svpwm(ab_t v, float vdc, float dmax)
{
    svpwm_t o;
    /* phase voltages */
    float va = v.a;
    float vb = -0.5f * v.a + 0.5f * FOC_SQRT3 * v.b;
    float vc = -0.5f * v.a - 0.5f * FOC_SQRT3 * v.b;
    /* min-max zero-sequence injection == SVPWM */
    float vmax = va, vmin = va;
    if (vb > vmax) vmax = vb;
    if (vc > vmax) vmax = vc;
    if (vb < vmin) vmin = vb;
    if (vc < vmin) vmin = vc;
    float span = vmax - vmin;                 /* needed line-line span */
    float avail = vdc * (2.0f * dmax - 1.0f); /* usable span within duty limits */
    float k = 1.0f;
    o.vmag_ratio = (avail > 0.0f) ? span / avail : 10.0f;
    if (o.vmag_ratio > 1.0f) k = 1.0f / o.vmag_ratio;
    float voff = -0.5f * (vmax + vmin) * k;
    float inv = (vdc > 1.0f) ? 1.0f / vdc : 0.0f;
    o.duty_a = 0.5f + (va * k + voff) * inv;
    o.duty_b = 0.5f + (vb * k + voff) * inv;
    o.duty_c = 0.5f + (vc * k + voff) * inv;
    return o;
}
