/* Fake hardware layer + scenario tests for the REAL firmware main.c (state machine, CLI, fault latches, flash use).
   Build/run: make -C firmware hosttest */
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#undef main   /* the build renames the firmware main() to fw_main */
#include "stm32g431xx.h"
#include "../../src/hw.h"
#include "../../src/vehicle.h"
#include "../../src/params_default.h"
#include "../../src/store.h"

GPIO_TypeDef fakeA, fakeB, fakeC;
int fw_main(void);

/* ---------------- simulated hardware state */
static uint32_t t_ms, t_end;
static bool isr_alive = true, bkin_low, brk_latched, pwm_on;
static uint8_t hall = 1;
static bool thr_open_now; static uint16_t fet_adc_override;
static uint8_t flash_pages[2][2048];
static int flash_writes, wd_kicks;
static char cli_in[256]; static int cli_pos;
static char cli_out[8192]; static int out_len;
static bool input_active[3][16];   /* [port][pin] switch closed */

bool host_keep_running(void) { return t_ms < t_end; }
void app_current_loop(void);
void app_hall_edge(uint32_t t_us, uint8_t state);

void hw_init(void) {}
static void events(void);
uint32_t hw_millis(void)
{
    t_ms++;
    events();
    for (int k = 0; k < 16; k++) {
        if (bkin_low) { brk_latched = true; pwm_on = false; }
        if (isr_alive) app_current_loop();
    }
    return t_ms;
}
uint32_t hw_micros(void) { return t_ms * 1000u; }
uint8_t hw_hall_read(void) { return hall; }
void hw_pwm_set(float a, float b, float c) { (void)a; (void)b; (void)c; }
void hw_pwm_enable(bool on) { pwm_on = on && !brk_latched; }
bool hw_pwm_enabled(void) { return pwm_on; }
bool hw_break_latched(void) { return brk_latched; }
bool hw_break_input_active(void) { return bkin_low; }
void hw_break_clear(void) { if (!bkin_low) brk_latched = false; }
void hw_fast_read(hw_fast_samples_t *s) { s->iu = s->iv = s->iw = 2048; s->vbus = (uint16_t)(78.0f / VBUS_PER_COUNT); }
uint16_t hw_adc_regular(uint8_t adc, uint8_t ch)
{
    (void)adc;
    if (ch == 4) return thr_open_now ? 0 : (uint16_t)(0.85f / THR_VOLTS_PER_COUNT);   /* throttle closed, or wire off */
    if (ch == 17 && fet_adc_override) return (uint16_t)(fet_adc_override + (t_ms & 3u));   /* noisy FET NTC */
    if (ch == 12) return 4095;                                     /* speed selector open: mode 2 */
    return 2048;                                                    /* NTCs about 25 C */
}
bool hw_input(void *port, int pin)
{
    int p = (port == (void *)GPIOA) ? 0 : (port == (void *)GPIOB) ? 1 : 2;
    return input_active[p][pin];
}
void hw_output(void *port, int pin, bool high) { (void)port; (void)pin; (void)high; }
void hw_watchdog_kick(void) { wd_kicks++; }
bool hw_reset_was_watchdog(void) { return false; }
void hw_uart_config_write(const char *s) { while (*s && out_len < (int)sizeof cli_out - 1) cli_out[out_len++] = *s++; cli_out[out_len] = 0; }
int hw_uart_config_getc(void) { return cli_in[cli_pos] ? cli_in[cli_pos++] : -1; }
void hw_uart_display_write(const uint8_t *b, int n) { (void)b; (void)n; }
int hw_uart_display_getc(void) { return -1; }
void hw_uart_poll(void) {}
uint32_t hw_irq_lock(void) { return 0; }
void hw_irq_unlock(uint32_t k) { (void)k; }
const void *hw_flash_page(int page) { return flash_pages[page]; }
bool hw_flash_write_page(int page, const void *d, uint32_t n) { memcpy(flash_pages[page], d, n); flash_writes++; return true; }
void hw_flash_ecc_clear(void) {}
bool hw_flash_ecc_error(void) { return false; }

/* ---------------- scenario runner: one scenario per process run (main.c statics start fresh) */
static int fails, checks, scen;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("  FAIL: "); } else printf("  ok:   "); \
                           printf(__VA_ARGS__); printf("\n"); } while (0)
static void cli(const char *cmd) { size_t n = strlen(cli_in); snprintf(cli_in + n, sizeof cli_in - n, "%s\n", cmd); }
static int st_now(void) { char *p = strrchr(cli_out, '='); (void)p; return 0; }
static int status_state(void)  /* last "state=N" in the output */
{
    const char *p = cli_out, *q = NULL;
    while ((p = strstr(p, "state=")) != NULL) { q = p; p += 6; }
    return q ? q[6] - '0' : -1;
}
static int status_faults(void)
{
    const char *p = cli_out, *q = NULL;
    while ((p = strstr(p, "faults=")) != NULL) { q = p; p += 7; }
    return q ? atoi(q + 7) : -1;
}

/* events, called once per simulated ms from hw_millis */
static void events(void)
{
    if (scen == 1 && t_ms == 2000) { cli("status"); cli("learn"); }
    if (scen == 2) {
        if (t_ms == 2000) { cli("status"); }
        if (t_ms == 3000) bkin_low = true;            /* 1 ms break pulse */
        if (t_ms == 3001) bkin_low = false;
        if (t_ms == 3200) cli("status");
        if (t_ms == 7000) cli("status");
    }
    if (scen == 4) {
        if (t_ms == 1000) hall = 0;                    /* hall cable unplugged in PARK */
        if (t_ms == 2000) cli("status");
        if (t_ms == 3000) hall = 1;                    /* plugged back */
        if (t_ms == 7000) cli("status");
    }
    if (scen == 3 && t_ms == 1000) isr_alive = false;
    if ((scen == 6 || scen == 7) && t_ms % 60000u == 30000u) cli("diag");
    if ((scen == 6 || scen == 7) && t_ms % 60000u == 30001u) cli("status");
    if (scen == 6 && t_ms == 1000) fet_adc_override = 337;      /* about 105 C: FET at the cut, ADC noise */
    if (scen == 7 && t_ms > 4000) thr_open_now = (t_ms % 200u) < 50u;   /* loose throttle connector */
    if (scen == 5 && (t_ms == 4000 || t_ms == 5000 || t_ms == 6000)) cli("save");
}
static void reset_hw(void)
{
    t_ms = 0; isr_alive = true; bkin_low = false; brk_latched = false; pwm_on = false; hall = 1;
    flash_writes = 0; wd_kicks = 0; cli_pos = 0; cli_in[0] = 0; out_len = 0; cli_out[0] = 0;
    memset(input_active, 0, sizeof input_active);
    memset(flash_pages, 0xFF, sizeof flash_pages);
}

int main(int argc, char **argv)
{
    scen = argc > 1 ? atoi(argv[1]) : 0;
    reset_hw();
    (void)st_now;
    if (scen == 1) {
        printf("1. Blank controller: commissioning possible, no flash writes at boot\n");
        t_end = 6000; fw_main();
        CHECK(status_state() == 1, "state is PARK (1) on a blank board (got %d)", status_state());
        CHECK(strstr(cli_out, "only in PARK") == NULL, "learn command not refused");
        CHECK(flash_writes == 0, "no flash write during a 6 s boot (writes %d)", flash_writes);
    } else if (scen == 2) {
        printf("2. A 1 ms break event clears after release\n");
        t_end = 8000; fw_main();
        const char *p2 = strstr(cli_out, "faults="); p2 = p2 ? strstr(p2 + 7, "faults=") : NULL;
        CHECK(p2 && (atoi(p2 + 7) & 1), "OC fault reported right after the break (faults %d)", p2 ? atoi(p2 + 7) : -1);
        CHECK(status_faults() == 2048 || status_faults() == 0, "OC fault cleared after release (faults %d, state %d)", status_faults(), status_state());
        CHECK(!brk_latched, "break latch released");
    } else if (scen == 3) {
        printf("3. Current loop stops: watchdog starved\n");
        t_end = 3000; fw_main();
        int k = wd_kicks; t_end = 4000; fw_main();
        CHECK(wd_kicks - k < 5, "watchdog not fed after the 16 kHz loop stopped (kicks %d)", wd_kicks - k);
    } else if (scen == 4) {
        printf("4. Hall cable unplugged in PARK is reported, and clears when replugged\n");
        t_end = 8000; fw_main();
        const char *first = strstr(cli_out, "faults=");
        int f1 = first ? atoi(first + 7) : -1;
        CHECK(f1 >= 0 && (f1 & 0x8), "hall fault shown while unplugged (faults %d)", f1);
        CHECK(!(status_faults() & 0x8), "hall fault clears after replug (faults %d)", status_faults());
    }
    else if (scen == 5) {
        printf("5. A/B parameter pages: a torn write never loses the last good copy\n");
        t_end = 7000; fw_main();
        CHECK(flash_writes == 3, "three saves written (writes %d)", flash_writes);
        const store_t *a = (const store_t *)flash_pages[0], *b = (const store_t *)flash_pages[1];
        uint32_t newest = a->seq > b->seq ? a->seq : b->seq;
        int newer = a->seq > b->seq ? 0 : 1;
        CHECK(a->seq != b->seq && (a->seq == newest - 1 || b->seq == newest - 1), "pages alternate (seq %u / %u)", (unsigned)a->seq, (unsigned)b->seq);
        memset(flash_pages[newer] + 100, 0xFF, 200);     /* power lost while programming the newer page */
        bool ok = store_load();
        CHECK(ok && g_store.seq == newest - 1, "load falls back to the older good page (seq %u)", (unsigned)g_store.seq);
        memset(flash_pages[newer ^ 1], 0xFF, 2048);
        ok = store_load();
        CHECK(!ok && g_store.hall.valid == 0, "both pages bad: defaults, halls not valid (drive blocked)");
    }
    else if (scen == 6) {
        printf("6. Hot FET NTC chattering at the cut while parked: flash writes stay bounded\n");
        t_end = 600000; fw_main();
        CHECK(flash_writes <= 2, "flash writes in 10 min: %d (limit 2)", flash_writes);
        CHECK(strstr(cli_out, "tfet=105") || strstr(cli_out, "tfet=104"), "FET reads about 105 C: %.60s", strstr(cli_out, "tfet="));
        CHECK(status_faults() & 0x40, "FET over-temperature fault present (faults %d)", status_faults());
    } else if (scen == 7) {
        printf("7. Loose throttle connector (50 ms dropouts every 200 ms): flash writes stay bounded\n");
        t_end = 600000; fw_main();
        CHECK(flash_writes <= 2, "flash writes in 10 min: %d (limit 2)", flash_writes);
    }
    printf("%d checks, %d failures\n", checks, fails);
    return fails ? 1 : 0;
}
