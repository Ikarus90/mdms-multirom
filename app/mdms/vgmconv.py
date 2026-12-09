"""VGM (YM2612 + SN76489) -> compact tick stream played by the menu's 68000 sound engine.

Stream format (1 tick = 1/60 s):
  0x00            end (loop / stop)
  0x01..0x3F      wait n ticks
  0x40..0x7F      (n+1) raw PSG bytes follow            (n = cmd & 0x3F)
  0x80..0xBF      (n+1) YM2612 port-0 (reg,val) pairs
  0xC0..0xFF      (n+1) YM2612 port-1 (reg,val) pairs
"""
import gzip, struct

TICK = 44100 / 60.0
MAX_PER_TICK = 24


class VgmError(Exception):
    pass


def ym_channel(part, reg, val):
    if reg < 0x30:
        if reg == 0x28:
            c = val & 7
            return None if (c & 3) == 3 else (c & 3) + (c >> 2) * 3
        return None
    if 0xA8 <= reg <= 0xAE or (reg & 3) == 3:
        return None
    return (reg & 3) + part * 3


def parse_vgm(data):
    if data[:2] == b'\x1f\x8b':
        data = gzip.decompress(data)
    if data[:4] != b'Vgm ':
        raise VgmError('arquivo não é VGM/VGZ')
    ver, = struct.unpack_from('<I', data, 8)
    total, = struct.unpack_from('<I', data, 0x18)
    loop_rel, = struct.unpack_from('<I', data, 0x1C)
    if ver >= 0x150:
        off_rel, = struct.unpack_from('<I', data, 0x34)
        start = 0x34 + off_rel if off_rel else 0x40
    else:
        start = 0x40
    ym_clk = struct.unpack_from('<I', data, 0x2C)[0] if len(data) > 0x30 else 0
    psg_clk = struct.unpack_from('<I', data, 0x0C)[0]
    if not (ym_clk & 0x3FFFFFFF):
        raise VgmError('o VGM não usa YM2612 (Mega Drive). Chips suportados: YM2612 + SN76489.')
    loop_abs = 0x1C + loop_rel if loop_rel else None
    events, warn = [], []          # (sample, kind, a, b)
    pos, t, i_dac = start, 0, 0
    loop_event = None
    n = len(data)
    while pos < n:
        if loop_abs is not None and pos == loop_abs and loop_event is None:
            loop_event = len(events)
        c = data[pos]
        if c == 0x52 or c == 0x53:
            events.append((t, 'ym', c & 1, data[pos+1], data[pos+2])); pos += 3
        elif c == 0x50:
            events.append((t, 'psg', data[pos+1], 0, 0)); pos += 2
        elif c == 0x61:
            t += struct.unpack_from('<H', data, pos+1)[0]; pos += 3
        elif c == 0x62: t += 735; pos += 1
        elif c == 0x63: t += 882; pos += 1
        elif c == 0x66: break
        elif 0x70 <= c <= 0x7F: t += (c & 15) + 1; pos += 1
        elif 0x80 <= c <= 0x8F: t += c & 15; pos += 1; i_dac += 1     # DAC sample + wait
        elif c == 0x67:
            sz, = struct.unpack_from('<I', data, pos+3); pos += 7 + sz
        elif c == 0xE0: pos += 5
        elif c in (0x4F, 0x30): pos += 2
        elif 0x30 <= c <= 0x3F or c == 0x4F: pos += 2
        elif 0x40 <= c <= 0x4E: pos += 3
        elif 0x51 <= c <= 0x5F: pos += 3
        elif 0xA0 <= c <= 0xBF: pos += 3
        elif 0xC0 <= c <= 0xDF: pos += 4
        elif 0xE1 <= c <= 0xFF: pos += 5
        else: raise VgmError('comando VGM desconhecido 0x%02x em 0x%x' % (c, pos))
    if i_dac:
        warn.append('O VGM usa amostras PCM (DAC) em %d pontos; elas são ignoradas (percussão digital ficará muda).' % i_dac)
    return events, t, loop_event, warn


def build_stream(events, total_samples, loop_event, loop=True, min_ticks=0):
    """Returns (bytes, loop_offset_or_None, ym_mask, psg_mask, n_ticks, warnings)"""
    warn = []
    # quantise to ticks (drop DAC writes), dedupe redundant YM writes (state reset at loop point)
    tev = []
    last = {}
    ym_mask = psg_mask = 0
    latch = 0
    dropped = 0
    for idx, (s, kind, a, b, c) in enumerate(events):
        if idx == loop_event:
            last = {}
        tick = int(round(s / TICK))
        if kind == 'ym':
            part, reg, val = a, b, c
            if reg in (0x2A, 0x2B):
                continue
            if reg >= 0x30 and last.get((part, reg)) == val:
                dropped += 1; continue
            last[(part, reg)] = val
            ch = ym_channel(part, reg, val)
            if ch is not None: ym_mask |= 1 << ch
            tev.append((tick, 'ym', part, reg, val, idx))
        else:
            v = a
            if v & 0x80: latch = (v >> 4) & 7
            psg_mask |= 1 << (latch >> 1)
            tev.append((tick, 'psg', v, 0, 0, idx))
    end_tick = int(round(total_samples / TICK))
    out = bytearray()
    loop_off = None
    ot = 0
    budget = 0
    run = None            # (kind, part, [bytes])
    delayed = 0

    def flush():
        nonlocal run
        if not run: return
        kind, part, bs = run
        if kind == 'ym':
            pairs = len(bs) // 2
            for i in range(0, pairs, 64):
                k = min(64, pairs - i)
                out.append(0x80 | (part << 6) | (k - 1)); out.extend(bs[i*2:(i+k)*2])
        else:
            for i in range(0, len(bs), 64):
                k = min(64, len(bs) - i)
                out.append(0x40 | (k - 1)); out.extend(bs[i:i+k])
        run = None

    def wait(n):
        flush()
        while n > 0:
            k = min(63, n); out.append(k); n -= k

    for tick, kind, a, b, c, idx in tev:
        if loop_event is not None and loop and idx >= loop_event and loop_off is None:
            flush(); loop_off = len(out)
            if tick > ot: wait(tick - ot); ot = tick; budget = 0
            elif False: pass
        if tick > ot:
            wait(tick - ot); ot = tick; budget = 0
        elif budget >= MAX_PER_TICK:
            wait(1); ot += 1; budget = 0; delayed += 1
        if budget >= MAX_PER_TICK:
            wait(1); ot += 1; budget = 0; delayed += 1
        if kind == 'ym':
            if run is None or run[0] != 'ym' or run[1] != a:
                flush(); run = ['ym', a, bytearray()]
            run[2] += bytes((b, c))
        else:
            if run is None or run[0] != 'psg':
                flush(); run = ['psg', 0, bytearray()]
            run[2].append(a)
        budget += 1
    if end_tick > ot: wait(end_tick - ot)
    flush()
    if loop_event is not None and loop and loop_off is None:
        loop_off = len(out)
    out.append(0)
    if delayed > max(20, len(tev) // 50): warn.append('%d escritas foram adiadas 1 tick (limite de %d por tick).' % (delayed, MAX_PER_TICK))
    return bytes(out), loop_off, ym_mask, psg_mask, end_tick, warn


def convert(data, loop_from_start=True, loop=True, trim_end=False, max_seconds=None):
    events, total, loop_event, w1 = parse_vgm(data)
    if trim_end and events: total = events[-1][0] + 6 * 735
    if max_seconds and total > max_seconds * 44100:
        total = int(max_seconds * 44100); events = [e for e in events if e[0] <= total]
        if loop_event is not None and loop_event > len(events): loop_event = None
    if loop and loop_event is None and loop_from_start:
        loop_event = 0
    s, loop_off, ymm, psgm, ticks, w2 = build_stream(events, total, loop_event, loop)
    return dict(stream=s, loop_off=loop_off, ym_mask=ymm, psg_mask=psgm, ticks=ticks, seconds=ticks / 60.0,
                warnings=w1 + w2, nevents=len(events))
