/* CD 70 hub-motor controller firmware: entry point, 16 kHz current loop, 1 kHz supervisor.
   STATUS: untested starting point. Must be bench-tested with a current-limited supply and a
   locked-rotor fixture before any road use (see docs/phase6-firmware.md). */
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include "board.h"
#include "stm32g431xx.h"     /* GPIO port pointers used in board.h pin macros */
#include "hw.h"
#include "foc.h"
#include "hall.h"
#include "vehicle.h"
#include "store.h"
#include "params_default.h"
#include "ctrl.h"
#include "learn.h"
#include "ntc.h"
#include "pack.h"
static inline float fabsf_(float x) { return x < 0 ? -x : x; }
#ifndef FW_FOREVER
#define FW_FOREVER for (;;)   /* the host test harness replaces this to run a bounded time */
#endif

/* ------------------------------------------------------------------ shared state (ISR <-> main) */
typedef struct {
    volatile float iq_ref, id_ref;
    volatile bool  enable, lock_zero;
    volatile bool  learn;
    /* measurements, filtered in ISR */
    volatile float iq, id, vd, vq, vbus, omega_e;
    volatile float i_ph_f[3];           /* filtered phase currents (about 10 ms), for 'diag' */
    volatile uint32_t isr_count;
    volatile bool  sw_overcurrent;
    volatile bool  gate_test;           /* bench: 50 % duty on all phases (zero line voltage) */
} ctrl_t;
static ctrl_t C;

static hall_t H;
static volatile uint8_t hall_raw_last;
static volatile uint32_t hall_bad_ms;

/* offsets */
static volatile bool offsets_done;
static volatile uint32_t off_n;
static volatile int32_t off_acc[3];
static float off[3];
static bool offsets_ok;
/* diagnostics for the CLI 'diag' command (bench and end-of-line tests) */
static uint16_t adc_fet, adc_mot;
static uint8_t inputs_raw;
static int32_t throttle_mv;
static float tfet_now, tmot_now;


static hl_t HL;                         /* hall learn state */


/* ------------------------------------------------------------------ hall edge ISR */
#define SPEED_PULSE_EDGES  48u      /* 96 hall edges per wheel revolution -> 1 output pulse per revolution */
static uint32_t speed_edge_cnt;
static bool speed_out;

void app_hall_edge(uint32_t t, uint8_t s)
{
    if (s == hall_raw_last) return;
    hall_raw_last = s;
    if (C.learn) hl_edge(&HL, s);
    uint32_t key = hw_irq_lock();                         /* the 16 kHz loop (higher priority) reads H */
    hall_edge(&H, &g_store.hall, s, t);
    hw_irq_unlock(key);
    if (++speed_edge_cnt >= SPEED_PULSE_EDGES) {
        speed_edge_cnt = 0; speed_out = !speed_out;
        hw_output(OUT_SPEED_PULSE, speed_out);
    }
}

/* ------------------------------------------------------------------ 16 kHz current loop */
static cc_t CC;

void app_current_loop(void)
{
    hw_fast_samples_t s;
    hw_fast_read(&s);
    C.isr_count++;

    if (!offsets_done) {
        off_acc[0] += s.iu; off_acc[1] += s.iv; off_acc[2] += s.iw;
        if (++off_n >= 2048u) offsets_done = true;
        return;
    }
    cc_in_t in;
    /* low-side shunt: positive phase current (into the motor) gives a negative shunt voltage */
    in.iu = -((float)s.iu - off[0]) * AMPS_PER_COUNT;
    in.iv = -((float)s.iv - off[1]) * AMPS_PER_COUNT;
    in.iw = -((float)s.iw - off[2]) * AMPS_PER_COUNT;
    if (g_store.phase_swap) { float t = in.iv; in.iv = in.iw; in.iw = t; }
    C.i_ph_f[0] += 0.006f * (in.iu - C.i_ph_f[0]); C.i_ph_f[1] += 0.006f * (in.iv - C.i_ph_f[1]);
    C.i_ph_f[2] += 0.006f * (in.iw - C.i_ph_f[2]);
    in.vbus = (float)s.vbus * VBUS_PER_COUNT;
    if (C.vbus == 0.0f) C.vbus = in.vbus;                 /* seed: no false undervoltage at power-up */
    else C.vbus += 0.01f * (in.vbus - C.vbus);

    uint32_t now = hw_micros();
    if (C.learn) {
        in.theta = hl_step(&HL, CTRL_TS); in.omega = 0;
    } else {
        in.theta = hall_angle(&H, &g_store.hall, now);
        in.omega = hall_omega(&H, now, 200000u);
    }
    C.omega_e = in.omega;
    in.id_ref = C.id_ref; in.iq_ref = C.iq_ref;
    in.enable = C.enable; in.lock_zero = C.lock_zero; in.learn = C.learn;

    if (C.gate_test) {                                    /* equal duty: no line voltage, no motor current */
        hw_pwm_set(0.5f, 0.5f, 0.5f); hw_pwm_enable(true); return;
    }
    cc_out_t o;
    cc_step(&CC, &in, &o);
    C.id = CC.id_f; C.iq = CC.iq_f; C.vd = CC.vd_f; C.vq = CC.vq_f;
    if (g_store.phase_swap) { float t = o.db; o.db = o.dc; o.dc = t; }
    hw_pwm_set(o.da, o.db, o.dc);
    hw_pwm_enable(o.pwm_on);
}

/* ------------------------------------------------------------------ helpers */
typedef struct { uint8_t cnt; bool state; } deb_t;
static bool debounce(deb_t *d, bool raw, uint32_t el)    /* 10 ms stable */
{
    if (raw != d->state) { d->cnt = (uint8_t)(d->cnt + el); if (d->cnt >= 10) { d->state = raw; d->cnt = 0; } }
    else d->cnt = 0;
    return d->state;
}

static void u32_to_str(uint32_t v, char *b)
{
    char t[11]; int n = 0;
    do { t[n++] = (char)('0' + v % 10u); v /= 10u; } while (v && n < 10);
    for (int i = 0; i < n; i++) b[i] = t[n - 1 - i];
    b[n] = 0;
}
static void put_kv(const char *k, int32_t v)
{
    char b[16];
    hw_uart_config_write(k);
    if (v < 0) { hw_uart_config_write("-"); v = -v; }
    u32_to_str((uint32_t)v, b);
    hw_uart_config_write(b);
    hw_uart_config_write(" ");
}

/* ------------------------------------------------------------------ display frame
   Generic 12-byte frame every 100 ms. Most Pakistani-market clusters use their own one-wire
   protocol: replace display_send() once the cluster is chosen (see docs/phase6-firmware.md). */
static void display_send(const veh_out_t *o, float speed, float vbus, float tf)
{
    uint8_t f[12];
    uint16_t sp = (uint16_t)(speed < 0 ? -speed * 10 : speed * 10);
    uint16_t vb = (uint16_t)(vbus * 10);
    f[0] = 0x3A; f[1] = 12; f[2] = o->mode;
    f[3] = (uint8_t)(sp >> 8); f[4] = (uint8_t)sp;
    f[5] = (uint8_t)(vb >> 8); f[6] = (uint8_t)vb;
    f[7] = (uint8_t)(o->faults & 0xFF);
    f[8] = (uint8_t)((o->state == ST_PARK) | (o->reverse_active << 1) | (o->cruise_active << 2) |
                     (o->regen_active << 3) | ((o->faults >> 8) & 0x0F) << 4);
    f[9] = (uint8_t)(o->t_motor_est > 0 ? o->t_motor_est : 0);
    f[10] = (uint8_t)(tf > 0 ? tf : 0);
    uint8_t x = 0; for (int i = 0; i < 11; i++) x ^= f[i];
    f[11] = x;
    hw_uart_display_write(f, 12);
}

/* ------------------------------------------------------------------ config CLI (115200 8N1) */
static char cli_buf[32];
static uint32_t spin_ms;          /* >0 while the direction test runs */
static uint32_t gate_ms;          /* >0 while the gate-drive test runs */
static float spin_max_kmh;
static bool spin_done_ok;
static int cli_n;

/* use the saved pack setting in both the supervisor and the 16 kHz loop (called with the PWM off) */
static void pack_apply(vehicle_t *v)
{
    vehicle_set_pack(v, pack_from_setting(g_store.pack_setting));
    CC.regen_zero_v = v->pack->regen_zero_v;
}

static void put_pack(const vehicle_t *v)
{
    put_kv("pack=", v->pack_unknown ? 0 : v->pack->name_v);      /* 0: stored setting not recognized */
    put_kv("pack_check=", v->pack_unknown ? (int32_t)PACK_IMPOSSIBLE : (int32_t)pack_check(v->pack, C.vbus));
}

/* "pack" shows the setting; "pack 60" / "pack 72" changes AND saves it, so a forgotten save cannot bring back wrong limits.
   Allowed in PARK, and in FAULT when bus voltage is the only fault: that is what the wrong setting looks like. */
static void cli_pack(const char *arg, const veh_out_t *o, float speed, vehicle_t *v)
{
    while (*arg && *arg != ' ') arg++;
    while (*arg == ' ') arg++;
    if (*arg) {
        const pack_t *p = NULL;
        if (arg[0] >= '0' && arg[0] <= '9' && arg[1] >= '0' && arg[1] <= '9' && !arg[2])
            p = pack_from_name((arg[0] - '0') * 10 + (arg[1] - '0'));
        bool parked = o->state == ST_PARK || (o->state == ST_FAULT && !(o->faults & F_TO_FAULT & ~(F_UV | F_OV)));
        if (!p) { hw_uart_config_write("pack: use pack 60 or pack 72\r\n"); return; }
        if (!parked || speed != 0.0f || C.learn || spin_ms || gate_ms || hw_pwm_enabled()) {
            hw_uart_config_write("pack: only in PARK at standstill\r\n"); return;
        }
        enum pack_fit fit = pack_check(p, C.vbus);
        if (fit == PACK_IMPOSSIBLE) {
            put_kv("pack: REFUSED, the bus voltage does not fit that pack. vbus_x10=", (int32_t)(C.vbus * 10));
            hw_uart_config_write("\r\n"); return;
        }
        uint8_t old = g_store.pack_setting;
        g_store.pack_setting = p->setting;
        if (!store_save()) { g_store.pack_setting = old; hw_uart_config_write("pack: save failed, not changed\r\n"); return; }
        pack_apply(v);
        hw_uart_config_write("pack saved. ");
        if (fit == PACK_FITS_BOTH) hw_uart_config_write("CHECK THE PACK LABEL: this voltage also fits the other pack. ");
    }
    put_pack(v);
    hw_uart_config_write("\r\n");
}

static void cli_poll(const veh_out_t *o, float speed, vehicle_t *v)
{
    int c;
    while ((c = hw_uart_config_getc()) >= 0) {
        if (c != '\r' && c != '\n') { if (cli_n < 31) cli_buf[cli_n++] = (char)c; continue; }
        cli_buf[cli_n] = 0; cli_n = 0;
        if (cli_buf[0] == 's' && cli_buf[1] == 't') {            /* status */
            put_kv("state=", o->state); put_kv("faults=", o->faults); put_kv("vbus_x10=", (int32_t)(C.vbus * 10));
            put_kv("kmh_x10=", (int32_t)(speed * 10)); put_kv("iq_x10=", (int32_t)(C.iq * 10));
            put_kv("tmot=", (int32_t)o->t_motor_est); put_kv("hall=", hall_raw_last); put_pack(v);
            hw_uart_config_write("\r\n");
        } else if (cli_buf[0] == 'l' && cli_buf[1] == 'e') {     /* learn */
            if (o->state == ST_PARK && speed == 0.0f) {
                hl_start(&HL); C.learn = true; g_store.dir_confirmed = 0; spin_done_ok = false;
                hw_uart_config_write("learn: wheel must be lifted. running\r\n");
            } else hw_uart_config_write("learn: only in PARK at standstill\r\n");
        } else if (cli_buf[0] == 's' && cli_buf[1] == 'a') {     /* save */
            if (o->state == ST_PARK && speed == 0.0f) hw_uart_config_write(store_save() ? "saved\r\n" : "save failed\r\n");
        } else if (cli_buf[0] == 'f') {                           /* fault log */
            for (int i = 0; i < FAULT_LOG_N; i++) {
                const fault_rec_t *r = &g_store.log[i];
                if (!r->code) continue;
                put_kv("code=", (int32_t)r->code); put_kv("t=", (int32_t)r->uptime_s); put_kv("v=", r->vbus_x10);
                put_kv("kmh=", r->speed_x10); hw_uart_config_write("\r\n");
            }
        } else if (cli_buf[0] == 's' && cli_buf[1] == 'w') {     /* swap phase order: forces re-learn */
            if (o->state == ST_PARK && speed == 0.0f) {
                g_store.phase_swap ^= 1u; g_store.hall.valid = 0; g_store.dir_confirmed = 0; spin_done_ok = false;
                hw_uart_config_write("phase order swapped: run learn, spin, confirm, save\r\n");
            } else hw_uart_config_write("swap: only in PARK at standstill\r\n");
        } else if (cli_buf[0] == 's' && cli_buf[1] == 'p') {     /* spin: direction test, wheel lifted */
            if (o->state == ST_PARK && speed == 0.0f && g_store.hall.valid) {
                spin_ms = 1; spin_max_kmh = 0;
                hw_uart_config_write("spin: wheel must be lifted; it should turn FORWARD slowly for 2 s\r\n");
            } else hw_uart_config_write("spin: needs learned halls, PARK, standstill\r\n");
        } else if (cli_buf[0] == 'c' && cli_buf[1] == 'o') {     /* confirm forward direction after spin */
            if (spin_done_ok) { g_store.dir_confirmed = 1; spin_done_ok = false;
                                hw_uart_config_write("direction confirmed: type save\r\n"); }
            else hw_uart_config_write("confirm: run spin first and watch the wheel\r\n");
        } else if (cli_buf[0] == 'd') {                           /* diag: any state */
            put_kv("off_u=", (int32_t)off[0]); put_kv("off_v=", (int32_t)off[1]); put_kv("off_w=", (int32_t)off[2]);
            put_kv("thr_mv=", throttle_mv); put_kv("in=", inputs_raw); put_kv("hall=", hall_raw_last);
            put_kv("tfet=", (int32_t)tfet_now); put_kv("adc_fet=", adc_fet); put_kv("tmot=", (int32_t)tmot_now);
            put_kv("adc_mot=", adc_mot); put_kv("vbus_x10=", (int32_t)(C.vbus * 10));
            put_kv("bkin=", hw_break_input_active()); put_kv("brk=", hw_break_latched());
            put_kv("iu_x10=", (int32_t)(C.i_ph_f[0] * 10)); put_kv("iv_x10=", (int32_t)(C.i_ph_f[1] * 10));
            put_kv("iw_x10=", (int32_t)(C.i_ph_f[2] * 10)); put_pack(v); hw_uart_config_write("\r\n");
        } else if (cli_buf[0] == 'g') {                           /* gate: 3 s of 50 % duty, all phases */
            if (speed == 0.0f && (o->state == ST_PARK || o->state == ST_FAULT) && !hw_break_latched() && !C.learn && !spin_ms) {
                gate_ms = 1; C.gate_test = true; hw_uart_config_write("gate test: 50 % duty on U V W for 3 s\r\n");
            } else hw_uart_config_write("gate: needs standstill, PARK or FAULT, no break\r\n");
        } else if (cli_buf[0] == 'p' && cli_buf[1] == 'a') {     /* pack: show or choose the battery pack */
            cli_pack(cli_buf, o, speed, v);
        } else hw_uart_config_write("cmds: status diag pack gate learn spin confirm swap save faults\r\n");
    }
}

/* ------------------------------------------------------------------ main */
int main(void)
{
    hw_init();
    bool wd_reset = hw_reset_was_watchdog();
    bool params_ok = store_load();
    hall_init(&H, hw_hall_read());
    hall_raw_last = hw_hall_read();
    cc_init(&CC);

    vehicle_t V; veh_in_t in = {0}; veh_out_t out = {0};
    vehicle_init(&V);
    pack_apply(&V);                                         /* before the 1 kHz loop starts */
    deb_t d_brake = {0}, d_cruise = {0}, d_stand = {0}, d_rev = {0}, d_park = {0}, d_theft = {0};
    uint32_t last_ms = 0, up_s = 0, learn_ms = 0;
    uint16_t last_faults = 0;
    bool log_dirty = false;
    uint32_t last_save_ms = 0, saves_auto = 0;
    float t_fet = 25, t_mot = 25, spd_sel_v = 3.3f;

    /* wait for current-sensor offsets (PWM is off) */
    uint32_t t_wait = hw_millis();
    while (!offsets_done && hw_millis() - t_wait < 500u) { hw_watchdog_kick(); }   /* no silent hang if the ADC never triggers */
    if (!offsets_done) off_n = 1;                          /* offsets_ok becomes false below -> F_OFFSET shown */
    for (int k = 0; k < 3; k++) off[k] = offsets_done ? (float)off_acc[k] / (float)off_n : 0.0f;
    offsets_ok = true;
    for (int k = 0; k < 3; k++) if (off[k] < 1810.0f || off[k] > 2210.0f) offsets_ok = false;   /* 1.62 V bias = 2010 counts, +-200 */
    if (wd_reset) store_log_fault(0x8000u, 0, 0, 0, 0, 0);    /* record watchdog resets */
    hw_break_clear();                                       /* drop a spurious break from power-up (only if BKIN released) */

    FW_FOREVER {
        hw_uart_poll();
        uint32_t now_ms = hw_millis();
        if (now_ms == last_ms) continue;
        uint32_t el = now_ms - last_ms;                    /* real elapsed time: loop overruns do not slow the timers */
        if (el > 50u) el = 50u;
        last_ms = now_ms;
        up_s = now_ms / 1000u;
        /* watchdog only while the 16 kHz current loop is alive; otherwise outputs off and let it reset */
        static uint32_t last_isr;
        if (C.isr_count != last_isr) { last_isr = C.isr_count; hw_watchdog_kick(); }
        else { hw_pwm_enable(false); if (!offsets_ok) hw_watchdog_kick(); }   /* ADC dead at start: report F_OFFSET */

        /* slow analog: one channel per ms in rotation */
        static uint8_t rot;
        switch (rot++ & 3u) {
        case 0: in.throttle_v = hw_adc_regular(1, ADC_CH_THROTTLE) * THR_VOLTS_PER_COUNT; break;
        case 1: adc_fet = hw_adc_regular(2, ADC_CH_NTC_FET);
                t_fet = ntc_temp_c(adc_fet, NTC_FET_BETA, NTC_FET_R25, NTC_FET_RPULL); break;
        case 2: { uint16_t a = hw_adc_regular(2, ADC_CH_NTC_MOT);
                  in.motor_ntc_ok = a > 20 && a < 4055;               /* open / short detection (250 C = about 33) */
                  adc_mot = a;
                  t_mot = ntc_temp_c(a, NTC_MOT_BETA, NTC_MOT_R25, NTC_MOT_RPULL); } break;
        default: spd_sel_v = hw_adc_regular(2, ADC_CH_SPEEDSEL) * (3.3f / 4095.0f); break;
        }
        /* hall validity: invalid state for more than 5 ms is a fault */
        if (!hall_state_valid(hw_hall_read())) hall_bad_ms += el; else hall_bad_ms = 0;

        float speed_kmh = C.omega_e / MOTOR_POLE_PAIRS * g_store.wheel_radius_m * 3.6f;
        float ibatt = (C.vbus > 10.0f) ? 1.5f * (C.vd * C.id + C.vq * C.iq) / C.vbus : 0.0f;

        in.dt = (float)el * 0.001f;
        in.vbus = C.vbus;
        in.speed_kmh = speed_kmh;
        in.iq_meas = C.iq; in.id_meas = C.id;
        in.ibatt_est = ibatt;
        in.t_fet = t_fet; in.t_motor_ntc = t_mot;
        in.brake = debounce(&d_brake, hw_input(IN_BRAKE), el);
        in.cruise_btn = debounce(&d_cruise, hw_input(IN_CRUISE), el);
        in.sidestand_down = debounce(&d_stand, hw_input(IN_SIDESTAND), el);
        in.reverse_sw = debounce(&d_rev, hw_input(IN_REVERSE), el);
        in.park_btn = debounce(&d_park, hw_input(IN_PARK), el);
        in.antitheft = debounce(&d_theft, hw_input(IN_ANTITHEFT), el);
        inputs_raw = (uint8_t)(in.brake | in.cruise_btn << 1 | in.sidestand_down << 2 | in.reverse_sw << 3 |
                               in.park_btn << 4 | in.antitheft << 5);
        throttle_mv = (int32_t)(in.throttle_v * 1000.0f); tfet_now = t_fet; tmot_now = t_mot;
        in.speed_mode = (spd_sel_v < 0.8f) ? 1 : (spd_sel_v < 2.4f ? 3 : 2);   /* L wire / H wire / open */
        bool brk_sampled = hw_break_latched();
        in.hw_break_active = hw_break_input_active();
        bool soc_sampled = CC.oc_latched;
        in.hw_break = brk_sampled || soc_sampled;
        /* hall plausibility: invalid states, or 4+ rejected transitions within 100 ms (stuck or noisy sensor) */
        static uint8_t seq_seen; static uint8_t seq_win; static uint16_t win_ms; static bool hall_latched;
        uint8_t se = H.seq_errors;
        seq_win = (uint8_t)(seq_win + (uint8_t)(se - seq_seen)); seq_seen = se;
        win_ms = (uint16_t)(win_ms + el);
        if (win_ms >= 100) { win_ms = 0; seq_win = 0; }
        if (hall_bad_ms > 5 || seq_win >= 4) hall_latched = true;
        bool hall_sampled = hall_latched;
        in.hall_fault = hall_latched;
        in.hall_ok_now = hall_bad_ms == 0 && seq_win < 2;
        in.offsets_ok = offsets_ok;
        in.params_ok = params_ok && g_store.hall.valid && g_store.dir_confirmed;

        if (gate_ms) {
            gate_ms += el;
            if (gate_ms > 3000u || hw_break_latched() || speed_kmh != 0.0f) {
                C.gate_test = false; gate_ms = 0; hw_pwm_enable(false);
                hw_uart_config_write("gate test done\r\n");
            }
        }
        if (gate_ms) {
            /* outputs held by the current loop; supervisor idle */
        } else if (spin_ms) {
            /* direction test: 15 A q-axis for 2 s, abort above 6 km/h; operator watches the wheel */
            out.state = ST_LEARN;
            C.enable = true; C.lock_zero = false; C.id_ref = 0; C.iq_ref = (fabsf_(speed_kmh) < 6.0f) ? 15.0f : 0.0f;
            if (speed_kmh > spin_max_kmh) spin_max_kmh = speed_kmh;
            spin_ms += el;
            if (spin_ms > 2000 || in.hw_break) {
                C.enable = false; C.iq_ref = 0; spin_ms = 0;
                spin_done_ok = spin_max_kmh > 1.0f && !in.hw_break;
                hw_uart_config_write(spin_done_ok ? "spin done: wheel turned (firmware forward). If it turned FORWARD type confirm, "
                                                    "if BACKWARD type swap\r\n" : "spin FAILED: no rotation detected\r\n");
            }
        } else if (C.learn) {
            out.state = ST_LEARN;
            learn_ms += el;
            if (learn_ms >= 4000u && HL.phase == 1) HL.phase = 2;    /* 4 s = 8 electrical revs forward */
            if (learn_ms >= 8000u || in.hw_break) {
                C.learn = false; learn_ms = 0;
                int ok = !in.hw_break && hl_finish(&HL, &g_store.hall);
                hw_uart_config_write(ok ? "learn ok, type save\r\n" : "learn FAILED\r\n");
            }
        } else {
            vehicle_step(&V, &in, &out);
            /* clear only the latches that were sampled this cycle, and only once the supervisor released the fault */
            if (!(out.faults & F_LATCHING)) {
                if (brk_sampled) hw_break_clear();
                if (soc_sampled) cc_clear_fault(&CC);
                if (hall_sampled) hall_latched = false;
            }
            C.iq_ref = out.iq_ref;
            C.id_ref = out.id_ref;
            C.lock_zero = out.lock_zero_vector;
            C.enable = out.pwm_enable;
        }

        /* fault logging on new latching faults; flash write only when parked and stopped */
        /* F_PARAM (not commissioned) and F_PACK (wrong setting) are not events; undervoltage is logged only while moving (sag under load),
           never at key-off, so a normal power-down does not write flash */
        uint16_t newf = out.faults & ~last_faults & (F_BLOCKING & ~(F_PARAM | F_PACK) & ~(speed_kmh > 1.0f ? 0u : F_UV));
        static uint16_t logged_mask;                       /* each fault code logged once per key cycle */
        newf &= (uint16_t)~logged_mask;
        if (newf) { logged_mask |= newf; store_log_fault(newf, up_s, C.vbus, speed_kmh, t_fet, out.t_motor_est); log_dirty = true; }
        last_faults = out.faults;
        /* flash write: stopped, PWM off, PARK or FAULT, not in the first 3 s after key-on (key bounce) */
        if (log_dirty && (out.state == ST_PARK || out.state == ST_FAULT) && speed_kmh == 0.0f && !hw_pwm_enabled() &&
            now_ms > 3000u && !(out.faults & F_UV) && C.vbus > V.pack->uv_v + 3.0f &&
            (saves_auto == 0 || now_ms - last_save_ms >= 60000u) && saves_auto < 8u) {
            store_save(); log_dirty = false; last_save_ms = now_ms; saves_auto++;
        }
        static uint32_t last_disp;
        if (now_ms - last_disp >= 100u) { last_disp = now_ms; display_send(&out, speed_kmh, C.vbus, t_fet); }
        cli_poll(&out, speed_kmh, &V);
    }
    return 0;
}
