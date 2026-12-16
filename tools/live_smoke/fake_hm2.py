# Stand-in for the Mesa 7I95T: a userspace HAL component named hm2_7i95.0
# with every pin the live candidate HAL names. Lets real LinuxCNC load the
# live candidate profile without a board (tools/live_candidate_smoke.sh).
import re, sys, time, hal
src = open(sys.argv[1]).read()
names = sorted(set(re.findall(r'hm2_7i95\.0\.([\w.\-]+)', src)) - {"read", "write"})
c = hal.component("hm2_7i95.0")
outs = set()
for line in src.splitlines():
    m = re.match(r'\s*net\s+\S+\s+hm2_7i95\.0\.([\w.\-]+)', line)
    if m: outs.add(m.group(1))
for n in names:
    if n == "watchdog.has_bit":
        c.newpin(n, hal.HAL_BIT, hal.HAL_IO)
    elif n in outs:
        typ = (hal.HAL_S32 if n.endswith(".rawcounts") else
               hal.HAL_FLOAT if "position" in n else hal.HAL_BIT)
        c.newpin(n, typ, hal.HAL_OUT)
    elif re.search(r'(control-type|counter-mode|filter|input|out-\d+|enable)$', n):
        c.newpin(n, hal.HAL_BIT, hal.HAL_IN)
    elif n.endswith(("timer-number", "output-type")):
        c.newpin(n, hal.HAL_S32, hal.HAL_IN)
    elif re.search(r'(dirsetup|dirhold|steplen|stepspace|timeout_ns|frequency|type)$', n):
        c.newpin(n, hal.HAL_U32, hal.HAL_IN)
    else:
        c.newpin(n, hal.HAL_FLOAT, hal.HAL_IN)
c.ready()
while True:
    time.sleep(1)
