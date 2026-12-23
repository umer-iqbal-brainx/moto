/* Software-in-the-loop simulation: the REAL firmware modules (ctrl, hall, learn, vehicle, foc)
   drive a PMSM + inverter + battery + vehicle model at 16 kHz.

   Plant: dq PMSM (R, L, flux, pole pairs from calc/out via params or overrides below),
   averaged inverter (duty -> phase voltage), battery OCV + internal resistance,
   1-D vehicle (mass, rolling, aero, grade), hall sensors placed at an UNKNOWN offset with
   1.5 deg hysteresis, current-sensor noise and 12-bit quantisation, 1 sample delay.

   Build/run: make -C firmware sim
*/
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/foc.h"
#include "../src/hall.h"
#include "../src/learn.h"
#include "../src/ctrl.h"
#include "../src/vehicle.h"
#include "../src/pack.h"
#include "../src/params_default.h"

/* ---------------- plant parameters (true motor may differ from firmware constants) */
static double P_R = MOTOR_RS_OHM * 1.35;   /* hot winding */
static double P_L = MOTOR_LS_H;
static double P_FLUX = MOTOR_FLUX_WB;
static int    P_PP = MOTOR_POLE_PAIRS;
static double HALL_OFFSET = 0.65;          /* rad electrical, unknown to firmware */
static double MASS = 276.5 * 1.04, CRR = 0.015, CDA = 0.65, RHO = 1.2, RW = WHEEL_RADIUS_M;
static double OCV = 80.0, RBAT = 0.075;
static int REVERSED = 0;          /* motor phases V/W swapped in the plant (wiring mistake) */
static double GLITCH_AT = -1;     /* time of a one-sample hall glitch */
static double BMS_OPEN_AT = -1;   /* BMS opens (battery disconnects) at this time */
static const pack_t *PACK;         /* battery pack setting; NULL = leave the firmware default (72 V) */
#define TS (1.0 / 16000.0)
#define SUB 8

typedef struct {
    double id, iq, theta_m, omega_m, ibatt, vbus;
    double grade, v_kmh;
    uint8_t hall;
    double t;
    unsigned rng;
    int lifted;          /* wheel in the air (hall learn) */
} plant_t;

static double noise(plant_t *p) { p->rng = p->rng * 1103515245u + 12345u; return ((p->rng >> 8) & 0xFFFF) / 65535.0 - 0.5; }

static uint8_t hall_from_angle(double th_e, uint8_t prev)
{
    /* three sensors 120 deg apart, square waves; hysteresis +-1.5 deg */
    static const double H = 1.5 * M_PI / 180;
    uint8_t s = 0;
    for (int k = 0; k < 3; k++) {
        double a = sin(th_e - HALL_OFFSET - k * 2 * M_PI / 3);
        int was = (prev >> k) & 1;
        int now = was ? (a > -sin(H)) : (a > sin(H));
        s |= (uint8_t)(now << k);
    }
    return s;
}

/* one 16 kHz period of plant evolution with constant duties */
static void plant_step(plant_t *p, double da, double db, double dc, int pwm_on)
{
    for (int k = 0; k < SUB; k++) {
        double dt = TS / SUB;
        double th_e = p->theta_m * P_PP;
        double we = p->omega_m * P_PP;
        double vd = 0, vq = 0;
        if (pwm_on) {
            double avg = (da + db + dc) / 3.0;
            double va = (da - avg) * p->vbus, vb = (db - avg) * p->vbus, vc = (dc - avg) * p->vbus;
            if (REVERSED) { double tmp = vb; vb = vc; vc = tmp; }
            double al = (2 * va - vb - vc) / 3.0, be = (vb - vc) / sqrt(3.0);
            vd = al * cos(th_e) + be * sin(th_e);
            vq = -al * sin(th_e) + be * cos(th_e);
        } else {
            /* all switches off: diodes clamp only if back-EMF exceeds bus (not reached below 91 km/h) */
            if (fabs(p->id) + fabs(p->iq) < 0.5) { p->id = p->iq = 0; vd = 0; vq = we * P_FLUX; }
            else { vd = -p->id * 5.0; vq = -p->iq * 5.0 + we * P_FLUX; } /* decay through diodes */
        }
        double did = (vd - P_R * p->id + we * P_L * p->iq) / P_L;
        double diq = (vq - P_R * p->iq - we * P_L * p->id - we * P_FLUX) / P_L;
        p->id += did * dt; p->iq += diq * dt;
        /* torque with saturation fitted to FEA (calc/out/fea_results.json): Kt falls 3 % at 52 A, 7 % at 216 A */
        double aiq = fabs(p->iq);
        double ksat = aiq < 52 ? 1.0 - 0.03 * aiq / 52 : 0.97 - 0.04 * (aiq - 52) / (216 - 52);
        double torque = 1.5 * P_PP * P_FLUX * p->iq * ksat;
        double f_road;
        double v = p->omega_m * RW;
        if (p->lifted) {
            double J = 0.25;                                   /* wheel inertia, kg m2 */
            double tl = 2.0 * tanh(p->omega_m * 5) + 0.05 * p->omega_m;
            p->omega_m += (torque - tl) / J * dt;
        } else {
            double th = atan(p->grade);
            f_road = MASS / 1.04 * 9.81 * (CRR * cos(th) * tanh(v * 5) + sin(th)) + 0.5 * RHO * CDA * v * fabs(v);
            double f = torque / RW - f_road;
            if (fabs(v) < 0.01 && fabs(torque / RW) < MASS / 1.04 * 9.81 * (CRR + sin(th)) && torque / RW > -1e9) {
                /* static: held by brake/friction model only when pushing against grade is insufficient -> rolls back */
            }
            p->omega_m += f / (MASS * RW) * dt;
        }
        p->theta_m += p->omega_m * dt;
        /* battery: DC power = 1.5 (vd id + vq iq) */
        double pdc = pwm_on ? 1.5 * (vd * p->id + vq * p->iq) : 0;
        double i = pdc / (p->vbus > 1 ? p->vbus : 1);
        p->ibatt += (i - p->ibatt) * 0.05;
        if (BMS_OPEN_AT >= 0 && p->t >= BMS_OPEN_AT) {
            p->vbus += -i * dt / 0.60e-3;                       /* only the DC-link capacitance (6 x 100 uF film) is left */
        } else p->vbus = OCV - RBAT * p->ibatt;
        p->t += dt;
    }
    p->v_kmh = p->omega_m * RW * 3.6;
}

/* ---------------- controller wrapper mimicking main.c */
typedef struct {
    cc_t cc; hall_t h; hall_cal_t cal; hl_t hl; vehicle_t veh; veh_in_t vin; veh_out_t vout;
    int learning; double prev_cur[3];
} fw_t;

static void fw_init(fw_t *f, plant_t *p)
{
    memset(f, 0, sizeof *f);
    cc_init(&f->cc);
    hall_cal_default(&f->cal);
    hall_init(&f->h, p->hall);
    vehicle_init(&f->veh);
    f->vin.dt = 0.001f; f->vin.throttle_v = 0.85f; f->vin.t_fet = 45; f->vin.t_motor_ntc = 60;
    f->vin.motor_ntc_ok = true; f->vin.speed_mode = 3; f->vin.offsets_ok = true; f->vin.params_ok = true;
    f->vin.hall_ok_now = true;
    if (PACK) { vehicle_set_pack(&f->veh, PACK); f->cc.regen_zero_v = PACK->regen_zero_v; }   /* as pack_apply() in main.c */
}

typedef struct { double imax, ibmax, vbmax, vbmin, iq_err_rms, n, iq_err_sum2, ib_mean; } stats_t;

/* run for 'secs'; inputs set by callback every ms */
typedef void (*scen_fn)(fw_t *, plant_t *, double t);
static void run(fw_t *f, plant_t *p, double secs, scen_fn cb, stats_t *st, int verbose)
{
    long n = (long)(secs / TS);
    double ia = 0, ib = 0, ic = 0;
    for (long k = 0; k < n; k++) {
        /* sensors (previous plant state = 1 sample delay) */
        double th_e = p->theta_m * P_PP;
        double al = p->id * cos(th_e) - p->iq * sin(th_e);
        double be = p->id * sin(th_e) + p->iq * cos(th_e);
        ia = al; ib = -0.5 * al + 0.5 * sqrt(3.0) * be; ic = -ia - ib;
        if (REVERSED) { double tmp = ib; ib = ic; ic = tmp; }
        uint32_t t_us = (uint32_t)(p->t * 1e6) + 1;
        uint8_t hs = hall_from_angle(th_e, p->hall);
        if (GLITCH_AT >= 0 && p->t >= GLITCH_AT && p->t < GLITCH_AT + TS) {
            /* inject a short bounce to the next state and back, 2 us apart */
            uint8_t nxt = (uint8_t)f->cal.next_fwd[p->hall];
            hall_edge(&f->h, &f->cal, nxt, (uint32_t)(p->t * 1e6) + 1);
            hall_edge(&f->h, &f->cal, p->hall, (uint32_t)(p->t * 1e6) + 3);
        }
        if (hs != p->hall) {
            p->hall = hs;
            if (f->learning) hl_edge(&f->hl, hs);
            hall_edge(&f->h, &f->cal, hs, t_us);
        }
        cc_in_t ci;
        double q = AMPS_PER_COUNT;
        ci.iu = (float)(q * round((ia + 0.4 * noise(p)) / q));
        ci.iv = (float)(q * round((ib + 0.4 * noise(p)) / q));
        ci.iw = (float)(q * round((ic + 0.4 * noise(p)) / q));
        ci.vbus = (float)p->vbus;
        if (f->learning) { ci.theta = hl_step(&f->hl, (float)TS); ci.omega = 0; }
        else { ci.theta = hall_angle(&f->h, &f->cal, t_us); ci.omega = hall_omega(&f->h, t_us, 200000u); }
        ci.id_ref = f->vout.id_ref; ci.iq_ref = f->vout.iq_ref;
        ci.enable = f->vout.pwm_enable; ci.lock_zero = f->vout.lock_zero_vector; ci.learn = f->learning;
        cc_out_t co;
        cc_step(&f->cc, &ci, &co);
        if (co.overcurrent) f->vin.hw_break = true;
        plant_step(p, co.da, co.db, co.dc, co.pwm_on);

        double iabs = fmax(fabs(ia), fmax(fabs(ib), fabs(ic)));
        if (iabs > st->imax) st->imax = iabs;
        if (p->ibatt > st->ibmax) st->ibmax = p->ibatt;
        st->ib_mean += p->ibatt / (double)n;
        if (p->vbus > st->vbmax) st->vbmax = p->vbus;
        if (st->vbmin == 0 || p->vbus < st->vbmin) st->vbmin = p->vbus;
        if (co.pwm_on && !f->learning && fabs(f->vout.iq_ref) > 1) {
            double e = p->iq - f->vout.iq_ref; st->iq_err_sum2 += e * e; st->n++;
        }
        if (k % 16 == 0) {               /* 1 kHz supervisor */
            if (cb) cb(f, p, p->t);
            float spd = (float)(hall_omega(&f->h, t_us, 200000u) / MOTOR_POLE_PAIRS * WHEEL_RADIUS_M * 3.6);
            f->vin.speed_kmh = spd;
            f->vin.vbus = (float)p->vbus;
            f->vin.iq_meas = f->cc.iq_f; f->vin.id_meas = f->cc.id_f;
            f->vin.ibatt_est = (float)(1.5 * (f->cc.vd_f * f->cc.id_f + f->cc.vq_f * f->cc.iq_f) / p->vbus);
            f->vin.hall_fault = !hall_state_valid(p->hall);
            if (!f->learning) vehicle_step(&f->veh, &f->vin, &f->vout);
            else { f->vout.pwm_enable = false; f->vout.iq_ref = 0; }
            f->vin.hw_break = false;
            if (verbose && k % (16000 * 2) == 0)
                printf("    t %5.1f s  v %5.1f km/h  iq_ref %6.1f  iq %6.1f  Ibat %5.1f  Vbus %5.1f  state %d faults 0x%03x\n",
                       p->t, p->v_kmh, f->vout.iq_ref, p->iq, p->ibatt, p->vbus, f->vout.state, f->vout.faults);
        }
    }
    st->iq_err_rms = st->n ? sqrt(st->iq_err_sum2 / st->n) : 0;
}

/* ---------------- scenarios */
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { fails++; printf("  FAIL: "); printf(__VA_ARGS__); printf("\n"); } else { printf("  ok:   "); printf(__VA_ARGS__); printf("\n"); } } while (0)

static void arm(fw_t *f, plant_t *p)
{
    /* key on, park button pressed and released */
    stats_t s = {0};
    run(f, p, 0.5, NULL, &s, 0);
    f->vin.park_btn = true; run(f, p, 0.05, NULL, &s, 0); f->vin.park_btn = false; run(f, p, 0.05, NULL, &s, 0);
}

static void cb_full_throttle(fw_t *f, plant_t *p, double t) { (void)p; (void)t; f->vin.throttle_v = THR_FULL_V; }
static double brake_at;
static void cb_brake(fw_t *f, plant_t *p, double t)
{
    (void)p;
    if (t < brake_at) f->vin.throttle_v = THR_FULL_V;
    else { f->vin.throttle_v = 0.85f; f->vin.brake = true; }
}
static double break_at;
static void cb_wire_break(fw_t *f, plant_t *p, double t) { (void)p; f->vin.throttle_v = (t < break_at) ? THR_FULL_V : 0.0f; }

/* full throttle for 'secs' on a grade; the last second is averaged */
typedef struct { double v, ib, iq, id, vb, imax, ibmax, ib100, t40; int faults; } ride_t;   /* ib100: highest 0.1 s average */
static ride_t ride(const hall_cal_t *cal, double ocv, double grade, double secs)
{
    fw_t f; plant_t p; ride_t r; memset(&r, 0, sizeof r); r.t40 = -1;
    OCV = ocv; memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = *cal; arm(&f, &p); p.grade = grade;
    int steps = (int)(secs * 10);
    for (int i = 0; i < steps; i++) {
        stats_t s = {0}; run(&f, &p, 0.1, cb_full_throttle, &s, 0);
        if (s.imax > r.imax) r.imax = s.imax;
        if (s.ibmax > r.ibmax) r.ibmax = s.ibmax;
        if (s.ib_mean > r.ib100) r.ib100 = s.ib_mean;
        if (r.t40 < 0 && p.v_kmh >= 40) r.t40 = p.t - 0.6;
        r.faults |= f.vout.faults;
        if (i >= steps - 10) { r.v += p.v_kmh / 10; r.ib += p.ibatt / 10; r.iq += p.iq / 10; r.id += p.id / 10; r.vb += p.vbus / 10; }
    }
    return r;
}

int main(void)
{
    fw_t f; plant_t p;
    printf("SIL simulation of CD 70 controller firmware against PMSM + vehicle model\n");
    printf("Plant: R %.1f mOhm (hot), L %.0f uH, flux %.1f mWb, %d pole pairs; hall offset %.0f deg (unknown to firmware)\n",
           P_R * 1e3, P_L * 1e6, P_FLUX * 1e3, P_PP, HALL_OFFSET * 180 / M_PI);

    /* 1. hall learn, wheel lifted */
    printf("\n1. Hall learn with the wheel lifted\n");
    memset(&p, 0, sizeof p); p.vbus = OCV; p.lifted = 1; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.learning = 1; hl_start(&f.hl);
    stats_t s = {0};
    run(&f, &p, 4.0, NULL, &s, 0); f.hl.phase = 2; run(&f, &p, 4.0, NULL, &s, 0);
    int ok = hl_finish(&f.hl, &f.cal); f.learning = 0;
    CHECK(ok, "learn completed, all 6 states in both directions");
    double worst = 0;
    for (int st = 1; st <= 6 && ok; st++) {
        /* true forward edge angle for state st: solve by scanning */
        double best = 0;
        uint8_t prev = 0;
        for (int i = 0; i < 72000; i++) {
            double a = i * 2 * M_PI / 72000;
            uint8_t h = hall_from_angle(a, prev);
            if (h == st && prev != st && prev != 0) best = a;
            prev = h;
        }
        double e = fabs(remainder(f.cal.fwd[st] - best, 2 * M_PI));
        if (e > worst) worst = e;
    }
    CHECK(worst < 6 * M_PI / 180, "learned edge angles within 6 deg electrical of truth (worst %.1f deg)", worst * 180 / M_PI);
    hall_cal_t learned = f.cal;

    /* 2. full throttle 0 -> 60 km/h two up, flat */
    printf("\n2. Full throttle 0 to top speed, two riders, flat road, sport mode\n");
    memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    memset(&s, 0, sizeof s);
    double t40 = -1, t60 = -1;
    for (int i = 0; i < 400; i++) {
        stats_t s2 = {0};
        run(&f, &p, 0.1, cb_full_throttle, &s2, 0);
        if (s2.imax > s.imax) s.imax = s2.imax;
        if (s2.ibmax > s.ibmax) s.ibmax = s2.ibmax;
        s.iq_err_sum2 += s2.iq_err_sum2; s.n += s2.n;
        if (t40 < 0 && p.v_kmh >= 40) t40 = p.t;
        if (t60 < 0 && p.v_kmh >= 57.5) t60 = p.t;
    }
    double vtop = p.v_kmh;
    s.iq_err_rms = sqrt(s.iq_err_sum2 / (s.n > 0 ? s.n : 1));
    CHECK(f.vout.faults == 0, "no faults (0x%03x)", f.vout.faults);
    CHECK(t40 > 0 && t40 - 0.6 < 11.0, "0-40 km/h in %.1f s (calc 9.1 s)", t40 - 0.6);
    CHECK(vtop > 56.5 && vtop < 61.0, "top speed held at %.1f km/h (limit 60, fade over last 3 km/h)", vtop);
    CHECK(s.imax < PHASE_I_MAX_A * 1.12, "peak phase current %.0f A (limit %.0f)", s.imax, PHASE_I_MAX_A);
    CHECK(s.ibmax < BATT_I_MAX_A * 1.05, "peak battery current %.1f A (limit %.0f, 5 %% allowed)", s.ibmax, BATT_I_MAX_A);
    CHECK(s.iq_err_rms < 8.0, "current tracking error %.1f A rms", s.iq_err_rms);
    printf("  info: 0-57.5 km/h in %.1f s\n", t60 - 0.6);

    /* 3. hill start 15 % two up */
    printf("\n3. Start on a 15 %% grade, two riders\n");
    memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0); p.grade = 0.15;
    fw_init(&f, &p); f.cal = learned;
    /* hold still while arming (brake): */
    { stats_t a = {0}; double g = p.grade; p.grade = 0; arm(&f, &p); run(&f, &p, 0.01, NULL, &a, 0); p.grade = g; }
    memset(&s, 0, sizeof s);
    run(&f, &p, 6.0, cb_full_throttle, &s, 0);
    CHECK(p.v_kmh > 8.0, "climbs: %.1f km/h after 6 s", p.v_kmh);
    CHECK(f.vout.faults == 0 || f.vout.faults == F_STALL, "no blocking faults (0x%03x)", f.vout.faults);

    /* 4. regen from 50 km/h with a FULL battery */
    printf("\n4. Brake with regen from about 50 km/h, battery full (OCV 87.6 V)\n");
    memset(&p, 0, sizeof p); OCV = 87.6; p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    brake_at = 25.0; memset(&s, 0, sizeof s);
    run(&f, &p, 25.0, cb_brake, &s, 0);
    double v0 = p.v_kmh; memset(&s, 0, sizeof s);
    run(&f, &p, 3.0, cb_brake, &s, 0);
    CHECK(s.vbmax < VBUS_OV_FW_V, "bus voltage peak %.1f V during regen (firmware OV %.0f V, hardware 96 V)", s.vbmax, VBUS_OV_FW_V);
    CHECK(p.v_kmh < v0, "regen slows the bike: %.1f -> %.1f km/h in 3 s", v0, p.v_kmh);
    /* half-charged battery: regen should be effective */
    memset(&p, 0, sizeof p); OCV = 78.0; p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    memset(&s, 0, sizeof s); run(&f, &p, 25.0, cb_brake, &s, 0); v0 = p.v_kmh;
    stats_t sr = {0}; run(&f, &p, 3.0, cb_brake, &sr, 0);
    double ib_min = 0; (void)ib_min;
    CHECK(v0 - p.v_kmh > 5.0, "battery at 78 V: regen slows %.1f -> %.1f km/h in 3 s", v0, p.v_kmh);
    OCV = 80.0;

    /* 5. throttle wire break at speed */
    printf("\n5. Throttle wire break at speed\n");
    memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    break_at = 8.0; memset(&s, 0, sizeof s);
    run(&f, &p, 8.0, cb_wire_break, &s, 0);
    run(&f, &p, 0.02, cb_wire_break, &s, 0);
    CHECK(!f.vout.pwm_enable && fabs(p.iq) < 5.0, "drive cut within 20 ms (iq %.1f A, faults 0x%03x)", p.iq, f.vout.faults);

    /* 6. wrong hall table (not learned) must not drive */
    printf("\n6. Hall table not learned\n");
    memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.vin.params_ok = false; arm(&f, &p);
    memset(&s, 0, sizeof s); run(&f, &p, 2.0, cb_full_throttle, &s, 0);
    CHECK(fabs(p.v_kmh) < 0.5 && !f.vout.pwm_enable, "no drive without learned halls (state %d)", f.vout.state);

    /* 7. parameter mismatch: real motor flux 8 % lower and L 30 % higher than firmware constants */
    printf("\n7. Robustness: motor flux -8 %%, inductance +30 %% vs firmware constants\n");
    P_FLUX = MOTOR_FLUX_WB * 0.92; P_L = MOTOR_LS_H * 1.3;
    memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    memset(&s, 0, sizeof s); run(&f, &p, 30.0, cb_full_throttle, &s, 0);
    CHECK(f.vout.faults == 0 && p.v_kmh > 55.0, "still reaches %.1f km/h with no faults (0x%03x), tracking %.1f A rms",
          p.v_kmh, f.vout.faults, s.iq_err_rms);
    CHECK(s.imax < PHASE_I_MAX_A * 1.12, "peak phase current %.0f A", s.imax);

    P_FLUX = MOTOR_FLUX_WB; P_L = MOTOR_LS_H;

    /* 8. wrong wiring: plant phases swapped. Hall learn still succeeds, so the SPIN test must show it */
    printf("\n8. Wiring mistake (two motor phases swapped): direction test\n");
    REVERSED = 1;
    memset(&p, 0, sizeof p); p.vbus = OCV; p.lifted = 1; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.learning = 1; hl_start(&f.hl);
    memset(&s, 0, sizeof s); run(&f, &p, 4.0, NULL, &s, 0); f.hl.phase = 2; run(&f, &p, 4.0, NULL, &s, 0);
    ok = hl_finish(&f.hl, &f.cal); f.learning = 0;
    /* spin: 15 A q-axis for 2 s, as main.c does */
    f.vout.pwm_enable = true; f.vout.iq_ref = 15.0f; f.vout.id_ref = 0;
    { long n2 = (long)(2.0 / TS); double vmax_true = 0, vmax_fw = 0;
      for (long k = 0; k < n2; k++) {
        stats_t s3 = {0}; run(&f, &p, TS, NULL, &s3, 0); f.vout.pwm_enable = true;
        { double vfw0 = hall_omega(&f.h, (uint32_t)(p.t * 1e6) + 1, 200000u) / MOTOR_POLE_PAIRS * WHEEL_RADIUS_M * 3.6;
          f.vout.iq_ref = fabs(vfw0) < 6.0 ? 15.0f : 0.0f; }          /* main.c caps the spin at 6 km/h */
        double vfw = hall_omega(&f.h, (uint32_t)(p.t * 1e6) + 1, 200000u) / MOTOR_POLE_PAIRS * WHEEL_RADIUS_M * 3.6;
        if (fabs(p.v_kmh) > fabs(vmax_true)) vmax_true = p.v_kmh;
        if (fabs(vfw) > fabs(vmax_fw)) vmax_fw = vfw;
      }
      CHECK(ok && vmax_fw > 1.0 && vmax_true < -1.0, "spin test: firmware reports forward (%.1f km/h) but the wheel turns "
            "BACKWARD (%.1f km/h): visible to the operator, who types swap", vmax_fw, vmax_true);
    }
    REVERSED = 0;

    /* 9. hall glitch at 59 km/h: compare the current disturbance with an identical run without the glitch */
    printf("\n9. Hall glitch (2 us bounce) at top speed\n");
    { double dev[2] = {0, 0}, vmin = 1e9;
      for (int g = 0; g < 2; g++) {
        memset(&p, 0, sizeof p); p.vbus = OCV; p.hall = hall_from_angle(0, 0);
        fw_init(&f, &p); f.cal = learned; arm(&f, &p);
        memset(&s, 0, sizeof s); run(&f, &p, 30.0, cb_full_throttle, &s, 0);
        GLITCH_AT = g ? p.t + 0.01 : -1;
        double iqmin = 1e9, iqmax = -1e9;
        for (int k = 0; k < 800; k++) { stats_t s3 = {0}; run(&f, &p, TS, cb_full_throttle, &s3, 0);
          double e = p.iq - f.vout.iq_ref; if (e < iqmin) iqmin = e; if (e > iqmax) iqmax = e;
          double vfw = hall_omega(&f.h, (uint32_t)(p.t * 1e6) + 1, 200000u) / MOTOR_POLE_PAIRS * WHEEL_RADIUS_M * 3.6;
          if (g && vfw < vmin) vmin = vfw; }
        dev[g] = iqmax - iqmin;
      }
      CHECK(dev[1] < dev[0] + 10.0 && vmin > 50.0, "glitch rejected: iq error band %.1f A with glitch vs %.1f A without; "
            "speed estimate >= %.1f km/h", dev[1], dev[0], vmin);
    }
    GLITCH_AT = -1;

    /* 10. BMS opens while regen braking with a full pack */
    printf("\n10. BMS disconnects during regen (full pack)\n");
    memset(&p, 0, sizeof p); OCV = 86.0; p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    brake_at = 20.0; memset(&s, 0, sizeof s); run(&f, &p, 20.0, cb_brake, &s, 0);
    BMS_OPEN_AT = p.t + 0.2;
    stats_t sb = {0}; run(&f, &p, 1.0, cb_brake, &sb, 0);
    CHECK(sb.vbmax < 96.0, "bus peak %.1f V after BMS opens (hardware trip 96 V, film 450 V, FETs 150 V)", sb.vbmax);
    BMS_OPEN_AT = -1; OCV = 80.0;

    /* 11. the 60 V pack setting. OCV: 3.3 V per cell mid charge, 3.18 V nearly empty (3.0 V loaded), 3.65 V full */
    printf("\n11. 60 V pack (%u cells), two riders, same motor and controller\n", (unsigned)PACK60_SERIES);
    { const double n60 = PACK60_SERIES;
      PACK = pack_default(); ride_t a = ride(&learned, 24 * 3.3, 0, 40), ag = ride(&learned, 24 * 3.3, 0.10, 40);
      PACK = pack_from_name(60);
      ride_t b = ride(&learned, n60 * 3.3, 0, 40), bl = ride(&learned, n60 * 3.18, 0, 40), bg = ride(&learned, n60 * 3.3, 0.10, 40);
      ride_t bgl = ride(&learned, n60 * 3.18, 0.10, 40), bu = ride(&learned, PACK->uv_derate_v + 0.5, 0, 40);
      printf("  info:                       km/h   Ibat A   Vbus   iq A    id A   0-40 s\n");
      printf("  info: 72 V flat            %5.1f   %5.1f   %5.1f  %5.1f   %5.1f   %4.1f\n", a.v, a.ib, a.vb, a.iq, a.id, a.t40);
      printf("  info: 60 V flat            %5.1f   %5.1f   %5.1f  %5.1f   %5.1f   %4.1f\n", b.v, b.ib, b.vb, b.iq, b.id, b.t40);
      printf("  info: 60 V flat, low pack  %5.1f   %5.1f   %5.1f  %5.1f   %5.1f   %4.1f\n", bl.v, bl.ib, bl.vb, bl.iq, bl.id, bl.t40);
      printf("  info: 72 V 10 %% grade      %5.1f   %5.1f   %5.1f  %5.1f   %5.1f\n", ag.v, ag.ib, ag.vb, ag.iq, ag.id);
      printf("  info: 60 V 10 %% grade      %5.1f   %5.1f   %5.1f  %5.1f   %5.1f\n", bg.v, bg.ib, bg.vb, bg.iq, bg.id);
      printf("  info: 60 V 10 %% grade, low %5.1f   %5.1f   %5.1f  %5.1f   %5.1f\n", bgl.v, bgl.ib, bgl.vb, bgl.iq, bgl.id);
      printf("  info: 60 V at cutoff edge  %5.1f   %5.1f   %5.1f  %5.1f   %5.1f\n", bu.v, bu.ib, bu.vb, bu.iq, bu.id);
      CHECK(b.faults == 0 && bl.faults == 0 && bg.faults == 0 && bgl.faults == 0, "no faults at 60 V (0x%03x 0x%03x 0x%03x 0x%03x)",
            b.faults, bl.faults, bg.faults, bgl.faults);
      CHECK(b.v > 57.0 && bl.v > 56.5, "still reaches the speed limiter: %.1f km/h, low pack %.1f km/h (72 V: %.1f)", b.v, bl.v, a.v);
      CHECK(bg.v > 27.0 && bg.v < ag.v, "climbs a 10 %% grade at %.1f km/h (72 V: %.1f)", bg.v, ag.v);
      CHECK(b.imax < PHASE_I_MAX_A * 1.12 && bl.imax < PHASE_I_MAX_A * 1.12, "peak phase current %.0f A", b.imax > bl.imax ? b.imax : bl.imax);
      double ib100 = fmax(fmax(b.ib100, bl.ib100), fmax(bg.ib100, bgl.ib100)), ibpk = fmax(fmax(b.ibmax, bl.ibmax), fmax(bg.ibmax, bgl.ibmax));
      CHECK(ib100 < BATT_I_MAX_A * 1.05, "battery current held: highest 0.1 s average %.1f A (limit %.0f, 5 %% allowed)", ib100, BATT_I_MAX_A);
      /* pulling away uphill, the hall start-up angle step at about 1 km/h gives a pulse of 1 to 3 ms on BOTH packs (OI-38) */
      CHECK(ibpk < 90.0, "millisecond current peak %.1f A (BMS peak rating 90 A)", ibpk);
      CHECK(bu.vb > PACK->uv_v && !(bu.faults & F_UV), "nearly empty: the derate holds the bus at %.1f V, above the %.1f V cutoff", bu.vb, PACK->uv_v);
    }
    printf("\n12. 60 V pack: regen with a full pack, and BMS opening during regen\n");
    memset(&p, 0, sizeof p); OCV = PACK60_SERIES * 3.65; p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    brake_at = 25.0; memset(&s, 0, sizeof s); run(&f, &p, 25.0, cb_brake, &s, 0); v0 = p.v_kmh;
    memset(&s, 0, sizeof s); run(&f, &p, 3.0, cb_brake, &s, 0);
    CHECK(s.vbmax < PACK->ov_v && s.vbmax < PACK->regen_zero_v + 0.1, "full pack: bus peak %.1f V (regen off at %.1f V, firmware OV %.1f V)",
          s.vbmax, PACK->regen_zero_v, PACK->ov_v);
    memset(&p, 0, sizeof p); OCV = PACK60_SERIES * 3.3; p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p); run(&f, &p, 25.0, cb_brake, &s, 0); v0 = p.v_kmh;
    memset(&s, 0, sizeof s); run(&f, &p, 3.0, cb_brake, &s, 0);
    CHECK(v0 - p.v_kmh > 5.0 && s.vbmax < PACK->regen_zero_v, "half-charged pack: regen slows %.1f -> %.1f km/h in 3 s, bus peak %.1f V", v0, p.v_kmh, s.vbmax);
    memset(&p, 0, sizeof p); OCV = PACK->regen_taper_v; p.vbus = OCV; p.hall = hall_from_angle(0, 0);
    fw_init(&f, &p); f.cal = learned; arm(&f, &p);
    brake_at = 20.0; run(&f, &p, 20.0, cb_brake, &s, 0); BMS_OPEN_AT = p.t + 0.2;
    { stats_t sb6 = {0}; run(&f, &p, 1.0, cb_brake, &sb6, 0);
      CHECK(sb6.vbmax < 96.0, "BMS opens: bus peak %.1f V (hardware trip 96 V)", sb6.vbmax); }
    BMS_OPEN_AT = -1; OCV = 80.0; PACK = NULL;

    printf("\n%s: %d failure(s)\n", fails ? "SIL FAILED" : "SIL PASSED", fails);
    return fails ? 1 : 0;
}
