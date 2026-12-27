#!/usr/bin/env python3
"""Puente evdev (OpenTabletDriver) -> archivo de estado para wintab32.dll en Wine."""
import os, sys, time, struct, glob, select, argparse, signal

HDR_SIZE = 64
SLOT_SIZE = 40
SLOTS = 256
MAGIC = 0x3153544B  # 'KTS1'

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
SYN_REPORT = 0
ABS_X, ABS_Y, ABS_PRESSURE = 0, 1, 24
ABS_TILT_X, ABS_TILT_Y = 26, 27
BTN_TOOL_PEN, BTN_TOOL_RUBBER = 0x140, 0x141
BTN_TOUCH, BTN_STYLUS, BTN_STYLUS2 = 0x14a, 0x14b, 0x14c
EVENT_FMT = 'qqHHi'
EVENT_SIZE = struct.calcsize(EVENT_FMT)


def find_device():
    candidates = []
    for name_path in sorted(glob.glob('/sys/class/input/event*/device/name')):
        try:
            name = open(name_path).read().strip()
        except Exception:
            continue
        dev = '/dev/input/' + name_path.split('/')[-3]
        if 'OpenTabletDriver' in name or 'Virtual Artist Tablet' in name:
            candidates.append((0, dev, name))
        elif 'HUION' in name.upper() or 'Tablet' in name and 'Stylus' in name:
            candidates.append((1, dev, name))
    if not candidates:
        return None, None
    candidates.sort()
    return candidates[0][1], candidates[0][2]


def read_abs_range(fd, code):
    import fcntl
    b = bytearray(24)
    try:
        fcntl.ioctl(fd, 0x80184540 + code, b)
        v, mn, mx, fz, fl, res = struct.unpack('iiiiii', b)
        return mn, mx
    except Exception:
        return 0, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state', default=os.path.expanduser('~/.local/share/kromo-studio-linux/prefix/drive_c/kromo_tablet_state.bin'))
    ap.add_argument('--device', default=None)
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dev = args.device
    name = None
    if not dev:
        dev, name = find_device()
    if not dev:
        print('kromo-tablet-bridge: no se encontró tableta', file=sys.stderr)
        return 1
    fd = os.open(dev, os.O_RDONLY | os.O_NONBLOCK)
    name = name or open(f'/sys/class/input/{os.path.basename(dev)}/device/name').read().strip()
    xmin, xmax = read_abs_range(fd, ABS_X)
    ymin, ymax = read_abs_range(fd, ABS_Y)
    pmin, pmax = read_abs_range(fd, ABS_PRESSURE)
    if xmax <= xmin: xmin, xmax = 0, 3456000
    if ymax <= ymin: ymin, ymax = 0, 1080000
    if pmax <= pmin: pmin, pmax = 0, 65535

    st = dict(x=0, y=0, pressure=0, tiltx=0, tilty=0,
              tip=0, stylus=0, stylus2=0, prox=1, cursor=1)
    seq = 0

    # initialize state file
    os.makedirs(os.path.dirname(args.state), exist_ok=True)
    out_fd = os.open(args.state, os.O_RDWR | os.O_CREAT, 0o644)
    os.ftruncate(out_fd, HDR_SIZE + SLOT_SIZE * SLOTS)
    hdr = struct.pack('<II', MAGIC, 0)
    os.pwrite(out_fd, hdr, 0)
    last_written = None

    def write_state():
        nonlocal seq, last_written
        x = max(0, min(262143, round((st['x'] - xmin) * 262143 / (xmax - xmin))))
        y = max(0, min(262143, round((st['y'] - ymin) * 262143 / (ymax - ymin))))
        p = max(0, min(65535, st['pressure']))
        buttons = (1 if st['tip'] else 0) | (2 if st['stylus'] else 0) | (4 if st['stylus2'] else 0)
        key = (x, y, p, st['tiltx'], st['tilty'], buttons, st['prox'], st['cursor'])
        if key == last_written:
            return
        last_written = key
        seq += 1
        slot = struct.pack('<IIIIiiIIII', seq, x, y, p, st['tiltx'], st['tilty'],
                           buttons, st['prox'], st['cursor'], 0)
        off = HDR_SIZE + (seq % SLOTS) * SLOT_SIZE
        os.pwrite(out_fd, slot, off)
        os.pwrite(out_fd, struct.pack('<II', MAGIC, seq), 0)
        if args.verbose:
            print(f'seq={seq} x={x} y={y} p={p} btn={buttons} prox={st["prox"]} cur={st["cursor"]}', flush=True)

    print(f'kromo-tablet-bridge: {dev} "{name}" X[{xmin},{xmax}] Y[{ymin},{ymax}] P[{pmin},{pmax}] -> {args.state}', flush=True)
    write_state()

    stop = False
    def onterm(*_):
        nonlocal stop
        stop = True
    signal.signal(signal.SIGTERM, onterm)
    signal.signal(signal.SIGINT, onterm)

    while not stop:
        try:
            r, _, _ = select.select([fd], [], [], 0.5)
        except InterruptedError:
            continue
        if not r:
            continue
        try:
            data = os.read(fd, EVENT_SIZE * 64)
        except BlockingIOError:
            continue
        except OSError:
            break
        for off in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
            _, _, etype, code, value = struct.unpack_from(EVENT_FMT, data, off)
            if etype == EV_ABS:
                if code == ABS_X: st['x'] = value
                elif code == ABS_Y: st['y'] = value
                elif code == ABS_PRESSURE:
                    st['pressure'] = round(max(0, min(pmax, value)) * 65535 / pmax) if pmax else value
                elif code == ABS_TILT_X: st['tiltx'] = value
                elif code == ABS_TILT_Y: st['tilty'] = value
            elif etype == EV_KEY:
                if code == BTN_TOUCH:
                    st['tip'] = 1 if value else 0
                    if not value: st['pressure'] = 0
                elif code == BTN_STYLUS: st['stylus'] = 1 if value else 0
                elif code == BTN_STYLUS2: st['stylus2'] = 1 if value else 0
                elif code == BTN_TOOL_PEN:
                    st['prox'] = 1
                    if value: st['cursor'] = 1
                elif code == BTN_TOOL_RUBBER:
                    st['prox'] = 1
                    if value: st['cursor'] = 2
            elif etype == EV_SYN and code == SYN_REPORT:
                write_state()
    return 0


if __name__ == '__main__':
    sys.exit(main())
