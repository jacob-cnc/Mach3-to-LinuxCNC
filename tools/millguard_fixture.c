/* Standalone offline harness. Compile with the function body after the .comp delimiter. */
#include <assert.h>
#include <math.h>
#include <stdlib.h>
#define FUNCTION(name) static void tick(void)
#define active(i) a[i]
#define bound(i) bnd[i]
#define measured(i) enc[i]
#define pulse(i) step[i]
#define residual(i) diff[i]
static int qualified, a[3], permit, fault, armed, tracking[3];
static unsigned reason, channel;
static double enc[3], step[3], bnd[3], diff[3], initial_pulse[3], initial_scale[3], threshold[3];
static void tick(void);
int main(int argc, char **argv) {
    assert(argc == 2);
    int mode = atoi(argv[1]);
    tick();
    assert(!permit && !fault);
    qualified = 1;
    bnd[0] = bnd[1] = bnd[2] = 0.25; /* Synthetic units only */
    if (mode == 2) bnd[0] = 0;
    if (mode == 5) a[2] = 1;
    tick();
    if (mode != 2 && mode != 5) {
        assert(permit && !fault);
        a[1] = 1;
        step[1] = 100;
        enc[1] = -20;
        tick();
        step[1] += 2;
        enc[1] += 2;
        tick();
        assert(permit && diff[1] == 0);
        if (mode == 1) qualified = 0;
        if (mode == 3) enc[1] = NAN;
        if (mode == 4) step[1] += 1;
        if (mode == 6) {step[1] += 1; enc[1] -= 1;}
        if (mode == 7) bnd[1] *= 2;
        tick();
    }
    assert(!permit && fault);
    assert(reason == (mode == 6 ? 4 : mode == 7 ? 2 : mode));
    assert(channel == (mode == 1 ? 0 : mode == 2 ? 1 : mode == 5 ? 3 : 2));
    qualified = 1;
    enc[1] = -17;
    a[1] = a[2] = 0;
    bnd[0] = bnd[1] = 0.25;
    tick();
    assert(fault && !permit);
    return 0;
}
