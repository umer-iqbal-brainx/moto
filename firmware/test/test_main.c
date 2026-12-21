/* Host unit tests for the hardware-independent firmware modules.
   Build and run: make -C firmware test */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "../src/foc.h"
#include "../src/hall.h"
#include "../src/vehicle.h"
#include "../src/ntc.h"
#include "../src/params_default.h"

static int fails = 0, checks = 0;
#define CHECK(cond, ...) do { checks++; if (!(cond)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static void test_sincos(void)
{
    float worst = 0;
    for (int i = 0; i <= 20000; i++) {
        float a = -10.0f + 20.0f * i / 20000.0f;
        float s, c;
        foc_sincos(a, &s, &c);
        float e = fmaxf(fabsf(s - sinf(a)), fabsf(c - cosf(a)));
        if (e > worst) worst = e;
    }
    CHECK(worst < 2e-4f, "sincos worst error %g", worst);
}

static void test_atan2(void)
{
    float worst = 0;
    for (int i = 0; i < 3600; i++) {
        float a = -FOC_PI + i * FOC_2PI / 3600.0f;
        for (float r = 0.01f; r < 100.0f; r *= 10.0f) {
            float e = fabsf(foc_wrap(foc_atan2(r * sinf(a), r * cosf(a)) - a));
            if (e > worst) worst = e;
        }
    }
    CHECK(worst < 2e-4f, "atan2 worst error %g rad", worst);
    CHECK(foc_atan2(0, 0) == 0.0f, "atan2(0,0)");
}

static void test_transforms(void)
{
    for (int k = 0; k < 360; k += 7) {
        float th = k * FOC_PI / 180.0f, s, c;
        foc_sincos(th, &s, &c);
        float ia = 50 * cosf(th + 0.3f), ib = 50 * cosf(th + 0.3f - 2.0944f), ic = 50 * cosf(th + 0.3f + 2.0944f);
        dq_t dq = foc_park(foc_clarke(ia, ib, ic), s, c);
        CHECK(fabsf(dq.d - 50 * cosf(0.3f)) < 0.05f && fabsf(dq.q - 50 * sinf(0.3f)) < 0.05f,
              "park at %d deg: d %f q %f", k, dq.d, dq.q);
        ab_t back = foc_ipark(dq, s, c);
        ab_t ref = foc_clarke(ia, ib, ic);
        CHECK(fabsf(back.a - ref.a) < 1e-3f && fabsf(back.b - ref.b) < 1e-3f, "ipark round trip");
    }
}

static void test_svpwm(void)
{
    const float vdc = 72.0f, dmax = 0.95f;
    for (int k = 0; k < 360; k += 5) {
        float th = k * FOC_PI / 180.0f;
        /* inside linear range */
        ab_t v = {30.0f * cosf(th), 30.0f * sinf(th)};
        svpwm_t o = foc_svpwm(v, vdc, dmax);
        float vab = (o.duty_a - o.duty_b) * vdc;
        float ref_ab = v.a - (-0.5f * v.a + 0.5f * FOC_SQRT3 * v.b);
        CHECK(fabsf(vab - ref_ab) < 0.01f, "svpwm vab %f vs %f", vab, ref_ab);
        CHECK(o.duty_a >= 1 - dmax - 1e-4f && o.duty_a <= dmax + 1e-4f, "duty range");
        /* over-modulated request is scaled, duties stay inside limits */
        ab_t big = {80.0f * cosf(th), 80.0f * sinf(th)};
        svpwm_t ob = foc_svpwm(big, vdc, dmax);
        CHECK(ob.vmag_ratio > 1.0f, "overmod flagged");
        float dmx = fmaxf(ob.duty_a, fmaxf(ob.duty_b, ob.duty_c));
        float dmn = fminf(ob.duty_a, fminf(ob.duty_b, ob.duty_c));
        CHECK(dmx <= dmax + 1e-4f && dmn >= 1 - dmax - 1e-4f, "clipped duty range %f %f", dmn, dmx);
    }
}

static void test_pi(void)
{
    pi_t p;
    foc_pi_init(&p, 0.5f, 100.0f, 1.0f / 16000);
    p.out_min = -10; p.out_max = 10;
    for (int i = 0; i < 100000; i++) foc_pi_run(&p, 100.0f);   /* sustained saturation */
    CHECK(p.integ <= 10.0f, "integrator bounded %f", p.integ);
    float o = 0; int n = 0;
    while ((o = foc_pi_run(&p, -1.0f)) > 0 && n < 100000) n++;
    CHECK(n < 2000, "unwinds quickly after saturation (%d steps)", n);
}

static void test_hall(void)
{
    hall_cal_t cal; hall_t h;
    hall_cal_default(&cal);
    static const uint8_t seq[6] = {1, 3, 2, 6, 4, 5};
    hall_init(&h, 1);
    /* forward at 200 Hz electrical */
    const float we = FOC_2PI * 200.0f;
    uint32_t t = 1000;
    float worst = 0;
    for (int e = 1; e < 6 * 20; e++) {
        t += (uint32_t)(1e6f * (FOC_PI / 3) / we);
        hall_edge(&h, &cal, seq[e % 6], t);
        if (e > 12) {
            /* check angle 100 us after the edge */
            float est = hall_angle(&h, &cal, t + 100);
            float truth = foc_wrap((e % 6) * FOC_PI / 3 + we * 100e-6f);
            float err = fabsf(foc_wrap(est - truth));
            if (err > worst) worst = err;
        }
    }
    CHECK(h.dir == 1, "forward detected");
    CHECK(fabsf(h.omega_e - we) / we < 0.02f, "speed %f vs %f", h.omega_e, we);
    CHECK(worst < 2.0f * FOC_PI / 180.0f, "angle error %f deg", worst * 180 / FOC_PI);
    /* reverse */
    for (int e = 6 * 20; e > 6 * 10; e--) { t += 2000; hall_edge(&h, &cal, seq[e % 6], t); }
    CHECK(h.dir == -1 && h.omega_e < 0, "reverse detected");
    /* invalid state */
    hall_edge(&h, &cal, 7, t + 10);
    CHECK(h.bad_count == 1, "invalid state counted");
    /* glitch bounce at speed is undone: state, angle and speed survive */
    {
        hall_t g; hall_init(&g, 1); uint32_t tt = 1000;
        for (int e = 1; e < 30; e++) { tt += 2000; hall_edge(&g, &cal, seq[e % 6], tt); }
        float w0 = g.omega_e; uint8_t s0 = g.state;
        hall_edge(&g, &cal, seq[30 % 6], tt + 300);        /* early edge (glitch) */
        hall_edge(&g, &cal, s0, tt + 302);                 /* bounce back 2 us later */
        CHECK(g.state == s0 && fabsf(g.omega_e - w0) < 1e-3f, "hall glitch bounce undone (state %d, w %f vs %f)", g.state, g.omega_e, w0);
        uint8_t bad = (uint8_t)((s0 == 1) ? 6 : 1);         /* impossible jump */
        hall_edge(&g, &cal, (uint8_t)(cal.next_fwd[cal.next_fwd[s0]]), tt + 600);
        CHECK(g.state == s0 && g.seq_errors >= 2, "impossible jump ignored and counted (%d)", g.seq_errors);
        (void)bad;
    }
    /* timeout -> zero speed */
    CHECK(hall_omega(&h, t + 500000, 200000) == 0.0f, "speed times out");
}

/* ---------------- vehicle ---------------- */
static veh_in_t base_in(void)
{
    veh_in_t in;
    memset(&in, 0, sizeof in);
    in.dt = 0.001f; in.throttle_v = 0.85f; in.vbus = 78.0f; in.t_fet = 40; in.t_motor_ntc = 40;
    in.motor_ntc_ok = true; in.speed_mode = 3; in.offsets_ok = true; in.params_ok = true; in.hall_ok_now = true;
    return in;
}
static void run(vehicle_t *v, veh_in_t *in, veh_out_t *o, float secs)
{
    int n = (int)(secs / in->dt + 0.5f);
    for (int i = 0; i < n; i++) vehicle_step(v, in, o);
}
/* like run(), but releases the event latches the way main.c does once the supervisor has cleared the fault */
static void run_latched(vehicle_t *v, veh_in_t *in, veh_out_t *o, float secs)
{
    int n = (int)(secs / in->dt + 0.5f);
    for (int i = 0; i < n; i++) {
        vehicle_step(v, in, o);
        if (!(o->faults & F_LATCHING)) { if (!in->hw_break_active) in->hw_break = false; if (in->hall_ok_now) in->hall_fault = false; }
    }
}

static void press_park(vehicle_t *v, veh_in_t *in, veh_out_t *o)
{
    in->park_btn = true; run(v, in, o, 0.05f); in->park_btn = false; run(v, in, o, 0.05f);
}

static void test_vehicle(void)
{
    vehicle_t v; veh_out_t o; veh_in_t in;
    bool f;
    CHECK(vehicle_throttle_demand(0.5f, &f) == 0.0f && f, "throttle short to ground -> fault");
    CHECK(vehicle_throttle_demand(4.5f, &f) == 0.0f && f, "throttle open/short to 5 V -> fault");
    CHECK(vehicle_throttle_demand(THR_FULL_V, &f) == 1.0f && !f, "full throttle");

    /* key-on with throttle open: no drive */
    vehicle_init(&v); in = base_in(); in.throttle_v = 2.5f;
    run(&v, &in, &o, 0.5f);
    CHECK(o.faults & F_THR_NOT_ZERO, "throttle-not-zero at key-on");
    press_park(&v, &in, &o);
    CHECK(!o.pwm_enable && o.iq_ref == 0.0f, "no drive with throttle open at start");
    in.throttle_v = 0.85f; run(&v, &in, &o, 2.5f);
    CHECK(!(o.faults & F_THR_NOT_ZERO), "clears after throttle released");

    /* normal start */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f);
    CHECK(o.state == ST_PARK, "starts in park");
    in.throttle_v = 3.0f; run(&v, &in, &o, 0.2f);
    CHECK(o.iq_ref == 0.0f, "no torque in park");
    in.throttle_v = 0.85f; press_park(&v, &in, &o);
    CHECK(o.state == ST_READY, "park button -> ready");
    in.throttle_v = THR_FULL_V; in.speed_kmh = 10; run(&v, &in, &o, 1.0f);
    CHECK(fabsf(o.iq_ref - PHASE_I_MAX_A) < 1.0f, "full torque in sport: %f", o.iq_ref);

    /* brake overrides throttle and gives regen */
    in.brake = true; in.speed_kmh = 30; run(&v, &in, &o, 0.2f);
    CHECK(o.iq_ref < 0 && o.regen_active, "brake -> regen, iq %f", o.iq_ref);
    in.vbus = 89.6f; run(&v, &in, &o, 0.2f);
    CHECK(fabsf(o.iq_ref) < 1.0f, "regen tapers to zero at high bus voltage: %f", o.iq_ref);
    in.vbus = 78.0f; in.brake = false;

    /* speed limit fade */
    in.speed_kmh = TOP_SPEED_KMH; run(&v, &in, &o, 0.5f);
    CHECK(fabsf(o.iq_ref) < 1.0f, "zero drive torque at top speed: %f", o.iq_ref);
    in.speed_mode = 1; in.speed_kmh = 36; run(&v, &in, &o, 0.5f);
    CHECK(fabsf(o.iq_ref) < 1.0f, "eco mode limit 35 km/h");
    in.speed_mode = 3;

    /* throttle wire break while riding: immediate zero torque */
    in.speed_kmh = 20; in.throttle_v = THR_FULL_V; run(&v, &in, &o, 0.5f);
    in.throttle_v = 0.0f; run(&v, &in, &o, 0.05f);
    CHECK(!o.pwm_enable && (o.faults & F_THROTTLE), "throttle fault cuts drive");
    in.throttle_v = 0.85f; run(&v, &in, &o, 0.1f);
    CHECK(o.state == ST_PARK || o.state == ST_FAULT, "after throttle fault the rider must re-arm");

    /* side stand forces park */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.sidestand_down = true; run(&v, &in, &o, 0.05f);
    CHECK(o.state == ST_PARK && !o.pwm_enable, "side stand -> park");
    in.sidestand_down = false;

    /* reverse limited */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.reverse_sw = true; in.throttle_v = THR_FULL_V; in.speed_kmh = 0; run(&v, &in, &o, 0.2f);
    CHECK(!o.reverse_active, "reverse does not engage with throttle open");
    in.throttle_v = 0.85f; run(&v, &in, &o, 0.1f);
    in.throttle_v = THR_FULL_V; run(&v, &in, &o, 1.0f);
    CHECK(o.reverse_active && o.iq_ref < 0 && o.iq_ref >= -60.5f, "reverse torque limited: %f", o.iq_ref);
    in.speed_kmh = -6.0f; run(&v, &in, &o, 0.5f);
    CHECK(fabsf(o.iq_ref) < 1.0f, "reverse speed limit 6 km/h: %f", o.iq_ref);
    in.reverse_sw = false; in.throttle_v = 0.85f; in.speed_kmh = 0;

    /* battery current regulator */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.throttle_v = THR_FULL_V; in.speed_kmh = 30; in.ibatt_est = 80.0f; run(&v, &in, &o, 1.0f);
    CHECK(o.iq_ref < 0.5f * PHASE_I_MAX_A, "battery over-current reduces torque: %f", o.iq_ref);

    /* stall */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.throttle_v = THR_FULL_V; in.speed_kmh = 0; run(&v, &in, &o, 3.0f);
    CHECK((o.faults & F_STALL) && o.iq_ref <= 80.5f, "stall limit after 1 s: %f", o.iq_ref);

    /* hardware overcurrent latches and needs throttle closed + 2 s */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.hw_break = true; run(&v, &in, &o, 0.01f); in.hw_break = false;
    CHECK(o.state == ST_FAULT && !o.pwm_enable, "OC -> fault");
    in.throttle_v = THR_FULL_V; run(&v, &in, &o, 3.0f);
    CHECK(o.faults & F_OC_HW, "OC stays latched while throttle open");
    in.throttle_v = 0.85f; run(&v, &in, &o, 2.5f);
    CHECK(!(o.faults & F_OC_HW) && o.state == ST_PARK, "OC clears after 2 s closed throttle, back to park");

    /* motor over-temperature derate */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.throttle_v = THR_FULL_V; in.speed_kmh = 30; in.t_motor_ntc = 150.0f; run(&v, &in, &o, 1.0f);
    CHECK(o.iq_ref < 0.6f * PHASE_I_MAX_A && o.iq_ref > 25.0f, "motor 150 C derates: %f", o.iq_ref);
    in.t_motor_ntc = 175.0f; run(&v, &in, &o, 0.1f);
    CHECK(!o.pwm_enable && (o.faults & F_MOTOR_OT), "motor 175 C stops");

    /* single throttle glitch must not stop the bike; 20 ms of fault must */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.throttle_v = THR_FULL_V; in.speed_kmh = 30; run(&v, &in, &o, 0.5f);
    in.throttle_v = 0.0f; run(&v, &in, &o, 0.004f); in.throttle_v = THR_FULL_V; run(&v, &in, &o, 0.05f);
    CHECK(o.pwm_enable && !(o.faults & F_THROTTLE), "4 ms throttle glitch ignored");
    in.throttle_v = 0.0f; run(&v, &in, &o, 0.03f);
    CHECK(!o.pwm_enable && (o.faults & F_THROTTLE), "30 ms throttle fault stops drive");

    /* regen battery-current regulator */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.brake = true; in.speed_kmh = 40; in.ibatt_est = -25.0f; run(&v, &in, &o, 0.5f);
    CHECK(fabsf(o.iq_ref) < 5.0f, "regen cut when charge current exceeds 15 A: %f", o.iq_ref);
    in.ibatt_est = -5.0f; run(&v, &in, &o, 2.5f);
    CHECK(o.iq_ref < -20.0f, "regen recovers when charge current is low: %f", o.iq_ref);

    /* FET sensor open -> 50 % derate warning, not unprotected */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.t_fet = -40.0f; in.throttle_v = THR_FULL_V; in.speed_kmh = 20; run(&v, &in, &o, 1.0f);
    CHECK((o.faults & F_FET_SENSOR) && o.iq_ref <= 0.51f * PHASE_I_MAX_A, "open FET NTC derates to 50 %%: %f", o.iq_ref);

    /* FET over-temperature has 10 K hysteresis (review 3: chattering wore out the flash) */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f);
    in.t_fet = FET_T_CUT_C + 1.0f; run(&v, &in, &o, 0.05f);
    CHECK(o.faults & F_FET_OT, "FET OT set above the cut");
    in.t_fet = FET_T_CUT_C - 5.0f; run(&v, &in, &o, 0.05f);
    CHECK(o.faults & F_FET_OT, "FET OT held 5 K below the cut (hysteresis)");
    in.t_fet = FET_T_CUT_C - 11.0f; run(&v, &in, &o, 0.05f);
    CHECK(!(o.faults & F_FET_OT), "FET OT released 11 K below the cut");

    /* NTC beta conversion against the exact equation, -20..220 C */
    {
        double worst = 0;
        for (int a = 20; a < 4080; a += 7) {
            double r = 10000.0 * a / (4095.0 - a);
            double t = 1.0 / (1.0 / 298.15 + log(r / 10000.0) / 3950.0) - 273.15;
            if (t < -20 || t > 220) continue;
            double e = fabs(ntc_temp_c((uint16_t)a, 3950.0f, 10000.0f, 10000.0f) - t);
            if (e > worst) worst = e;
        }
        CHECK(worst < 0.05, "NTC conversion error %.3f K (limit 0.05)", worst);
    }

    /* commissioning: halls not learned -> stays in PARK (CLI usable), cannot arm */
    vehicle_init(&v); in = base_in(); in.params_ok = false; run(&v, &in, &o, 0.5f);
    CHECK(o.state == ST_PARK && (o.faults & F_PARAM), "commissioning: halls not learned keeps PARK, not FAULT (state %d)", o.state);
    press_park(&v, &in, &o);
    CHECK(o.state == ST_PARK && !o.pwm_enable, "cannot arm without learned halls");

    /* break latch held by main until released: raw input gone -> fault clears, back to PARK */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f); press_park(&v, &in, &o);
    in.hw_break = true; in.hw_break_active = true; run(&v, &in, &o, 0.01f);
    in.hw_break_active = false; run_latched(&v, &in, &o, 2.5f);  /* latch held until the supervisor clears */
    CHECK(!(o.faults & F_OC_HW) && o.state == ST_PARK, "OC clears on the raw condition while the latch is held (faults 0x%x)", o.faults);
    in.hw_break = false;

    /* hall fault while raw hall still bad must stay; clears when raw is good */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f);
    in.hall_fault = true; in.hall_ok_now = false; run(&v, &in, &o, 3.0f);
    CHECK((o.faults & F_HALL) && o.state == ST_FAULT, "hall fault shown in PARK and held while the cable is unplugged");
    in.hall_ok_now = true; run_latched(&v, &in, &o, 2.5f);
    CHECK(!(o.faults & F_HALL), "hall fault clears once halls are good");
    in.hall_fault = false;

    /* no undervoltage at power-up before the bus filter settles */
    vehicle_init(&v); in = base_in(); in.vbus = 0.0f; run(&v, &in, &o, 0.2f);
    CHECK(!(o.faults & F_UV), "no UV logged during INIT");

    /* anti-theft lock */
    vehicle_init(&v); in = base_in(); run(&v, &in, &o, 0.5f);
    in.antitheft = true; run(&v, &in, &o, 0.1f);
    CHECK(o.state == ST_LOCK && o.lock_zero_vector && !o.pwm_enable, "anti-theft lock");
}

int main(void)
{
    test_sincos(); test_atan2(); test_transforms(); test_svpwm(); test_pi(); test_hall(); test_vehicle();
    printf("%d checks, %d failures\n", checks, fails);
    return fails ? 1 : 0;
}
