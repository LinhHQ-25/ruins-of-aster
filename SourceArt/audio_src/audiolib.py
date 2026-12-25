"""
audiolib.py - core DSP helpers for the "Ruins of Aster" procedural audio.

Everything in this project is synthesized from scratch with numpy/scipy:
noise generators, oscillators, filters, envelopes, modal synthesis and
synthetic (noise based) reverb impulse responses. No samples are used.

Conventions
-----------
* Sample rate SR = 44100.
* Mono signals are 1-D arrays, stereo signals are (n, 2) arrays.
* "circular" processing treats the buffer as a loop: filters are applied in
  the frequency domain (zero phase, wrap around), reverb tails and events that
  run past the end are wrapped to the start. Loops built this way are
  seamless by construction.
"""
import json
import os
import subprocess
import tempfile

import numpy as np
import scipy.signal as sps
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.io import wavfile

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "audio_out")
CHECK_DIR = os.path.join(OUT_DIR, "check")
META_PATH = os.path.join(CHECK_DIR, "_meta.json")
FFMPEG = "/usr/local/bin/ffmpeg" if os.path.exists("/usr/local/bin/ffmpeg") else "ffmpeg"


# --------------------------------------------------------------------------
# basic helpers
# --------------------------------------------------------------------------
def N(sec):
    return int(round(sec * SR))


def loop_len(sec, block=1024):
    """Loop length in samples, rounded to a multiple of `block`."""
    return int(round(sec * SR / block)) * block


def tvec(n):
    return np.arange(n) / SR


def db2a(db):
    return 10.0 ** (db / 20.0)


def a2db(a):
    return 20.0 * np.log10(max(float(a), 1e-12))


def midi2hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=float) - 69.0) / 12.0)


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)) + 1e-20))


def smoothstep(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def mono(x):
    return x if x.ndim == 1 else x.mean(axis=1)


# --------------------------------------------------------------------------
# noise (periodic -> seamless when looped)
# --------------------------------------------------------------------------
def shaped_noise(n, rng, shape, channels=1):
    """Noise with magnitude response shape(f) (f in Hz). Periodic over n."""
    f = np.fft.rfftfreq(n, 1.0 / SR)
    H = shape(f)
    out = []
    for _ in range(channels):
        X = (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))) * H
        X[0] = 0.0
        x = np.fft.irfft(X, n)
        out.append(x / (np.std(x) + 1e-12))
    return out[0] if channels == 1 else np.stack(out, axis=1)


def white(n, rng, channels=1):
    if channels == 1:
        return rng.standard_normal(n)
    return rng.standard_normal((n, channels))


def pink(n, rng, channels=1, fmin=15.0):
    return shaped_noise(n, rng, lambda f: 1.0 / np.sqrt(np.maximum(f, fmin)), channels)


def brown(n, rng, channels=1, fmin=15.0):
    return shaped_noise(n, rng, lambda f: 1.0 / np.maximum(f, fmin), channels)


def smooth_noise(n, rng, cutoff):
    """Smooth periodic random curve (zero mean, unit std), bandwidth ~cutoff Hz."""
    f = np.fft.rfftfreq(n, 1.0 / SR)
    H = np.exp(-0.5 * (f / cutoff) ** 2)
    X = (rng.standard_normal(len(f)) + 1j * rng.standard_normal(len(f))) * H
    X[0] = 0
    x = np.fft.irfft(X, n)
    return x / (np.std(x) + 1e-12)


def unit_curve(x, lo=0.0, hi=1.0):
    """Map an arbitrary curve to [lo, hi]."""
    x = (x - x.min()) / (x.max() - x.min() + 1e-12)
    return lo + (hi - lo) * x


# --------------------------------------------------------------------------
# magnitude responses for frequency-domain (circular, zero-phase) filtering
# --------------------------------------------------------------------------
def mag_lp(f, fc, order=2):
    return 1.0 / np.sqrt(1.0 + (f / fc) ** (2 * order))


def mag_hp(f, fc, order=2):
    return 1.0 / np.sqrt(1.0 + (fc / np.maximum(f, 1e-3)) ** (2 * order))


def mag_bp(f, lo, hi, order=2):
    return mag_hp(f, lo, order) * mag_lp(f, hi, order)


def mag_res(f, fc, q):
    """Resonant band-pass magnitude, 0 dB at fc."""
    ff = np.maximum(f, 1e-3)
    return 1.0 / np.sqrt(1.0 + (q * (ff / fc - fc / ff)) ** 2)


def mag_shelf_hi(f, fc, gain_db):
    g = db2a(gain_db)
    return 1.0 + (g - 1.0) * (1.0 - mag_lp(f, fc, 1))


def fft_filter(x, H_fn):
    """Circular zero-phase filter with magnitude function H_fn(f)."""
    n = x.shape[0]
    f = np.fft.rfftfreq(n, 1.0 / SR)
    H = H_fn(f)
    X = np.fft.rfft(x, axis=0)
    if x.ndim == 2:
        H = H[:, None]
    return np.fft.irfft(X * H, n, axis=0)


# --------------------------------------------------------------------------
# causal filters (for one-shots; keep transients sharp)
# --------------------------------------------------------------------------
def _sos(btype, f, order):
    return sps.butter(order, f, btype=btype, fs=SR, output="sos")


def lowpass(x, fc, order=2):
    return sps.sosfilt(_sos("lowpass", min(fc, SR * 0.45), order), x, axis=0)


def highpass(x, fc, order=2):
    return sps.sosfilt(_sos("highpass", fc, order), x, axis=0)


def bandpass(x, lo, hi, order=2):
    return sps.sosfilt(_sos("bandpass", [lo, min(hi, SR * 0.45)], order), x, axis=0)


def _biquad_bp(fc, q):
    w0 = 2 * np.pi * fc / SR
    alpha = np.sin(w0) / (2 * q)
    a0 = 1 + alpha
    b = np.array([alpha, 0.0, -alpha]) / a0
    a = np.array([1.0, -2 * np.cos(w0) / a0, (1 - alpha) / a0])
    return b, a


def _biquad_lp(fc, q):
    w0 = 2 * np.pi * fc / SR
    alpha = np.sin(w0) / (2 * q)
    cw = np.cos(w0)
    a0 = 1 + alpha
    b = np.array([(1 - cw) / 2, 1 - cw, (1 - cw) / 2]) / a0
    a = np.array([1.0, -2 * cw / a0, (1 - alpha) / a0])
    return b, a


def resonator(x, fc, q):
    """Constant 0 dB peak band-pass resonator (RBJ)."""
    b, a = _biquad_bp(fc, q)
    return sps.lfilter(b, a, x, axis=0)


def res_bank(x, freqs, qs, gains):
    y = np.zeros_like(x, dtype=float)
    for f, q, g in zip(freqs, qs, gains):
        if f < SR * 0.45:
            y += g * resonator(x, f, q)
    return y


def tv_filter(x, fc_curve, q=0.707, kind="bp", block=64):
    """Time-varying biquad (block-wise coefficient update). Mono only."""
    y = np.zeros(len(x))
    zi = np.zeros(2)
    for i in range(0, len(x), block):
        fc = float(np.clip(fc_curve[min(i, len(fc_curve) - 1)], 20, SR * 0.45))
        b, a = _biquad_bp(fc, q) if kind == "bp" else _biquad_lp(fc, q)
        y[i:i + block], zi = sps.lfilter(b, a, x[i:i + block], zi=zi)
    return y


# --------------------------------------------------------------------------
# STFT noise synthesis: noise with an arbitrary time-varying spectrum
# --------------------------------------------------------------------------
def stft_noise(n, rng, mag_fn, frame=2048, circular=True):
    """
    Synthesize noise whose magnitude spectrum follows mag_fn(times, freqs)
    -> array (frames, bins). Uses random-phase frames overlap-added with a
    Hann window at 75 % overlap. If circular the result loops seamlessly
    (n must be a multiple of frame // 4).
    """
    hop = frame // 4
    if circular:
        assert n % hop == 0, "circular stft_noise needs n multiple of hop"
        n_pad = n
    else:
        n_pad = int(np.ceil((n + frame) / hop)) * hop
    nfr = n_pad // hop
    times = ((np.arange(nfr) * hop + frame / 2) % n_pad) / SR
    if not circular:
        times = (np.arange(nfr) * hop + frame / 2 - frame) / SR
    freqs = np.fft.rfftfreq(frame, 1.0 / SR)
    win = np.hanning(frame + 1)[:-1]
    out = np.zeros(n_pad)
    step = 512  # process frames in batches to bound memory
    for s0 in range(0, nfr, step):
        idx = np.arange(s0, min(nfr, s0 + step))
        M = mag_fn(times[idx], freqs)
        ph = rng.uniform(0, 2 * np.pi, M.shape)
        fr = np.fft.irfft(M * np.exp(1j * ph), frame, axis=1) * win[None, :]
        for j, i in enumerate(idx):
            st = i * hop
            if circular:
                end = st + frame
                if end <= n_pad:
                    out[st:end] += fr[j]
                else:
                    k = n_pad - st
                    out[st:] += fr[j, :k]
                    out[:frame - k] += fr[j, k:]
            else:
                st2 = st - frame  # first frames centred before t=0
                a, b = max(st2, 0), min(st2 + frame, n_pad)
                if b > a:
                    out[a:b] += fr[j, a - st2:b - st2]
    out *= np.sqrt(frame) / np.sqrt(1.5)
    return out[:n]


# --------------------------------------------------------------------------
# envelopes & oscillators
# --------------------------------------------------------------------------
def env_exp(n, tau):
    return np.exp(-np.arange(n) / (tau * SR))


def env_ar(n, attack, release, curve=2.0):
    """Attack (s) then release over the rest, smooth shapes."""
    a = max(1, min(n - 1, N(attack)))
    e = np.ones(n)
    e[:a] = np.sin(0.5 * np.pi * np.linspace(0, 1, a)) ** curve
    r = n - a
    e[a:] = (1 - np.linspace(0, 1, r)) ** curve
    return e


def env_adsr(n, a, d, s, r):
    e = np.zeros(n)
    na, nd, nr = N(a), N(d), N(r)
    na = max(na, 1)
    ns = max(0, n - na - nd - nr)
    seg = [np.linspace(0, 1, na, endpoint=False) ** 1.5,
           1 - (1 - s) * (np.linspace(0, 1, nd, endpoint=False)),
           np.full(ns, s),
           s * (1 - np.linspace(0, 1, nr)) ** 2]
    e2 = np.concatenate(seg)[:n]
    e[:len(e2)] = e2
    return e


def fade(x, fin=0.0, fout=0.0):
    x = x.copy()
    if fin > 0:
        k = min(N(fin), len(x))
        w = np.sin(0.5 * np.pi * np.linspace(0, 1, k)) ** 2
        x[:k] = (x[:k].T * w).T
    if fout > 0:
        k = min(N(fout), len(x))
        w = np.cos(0.5 * np.pi * np.linspace(0, 1, k)) ** 2
        x[-k:] = (x[-k:].T * w).T
    return x


def phase_from_freq(f):
    return 2 * np.pi * np.cumsum(f) / SR


def damped_modes(freqs, amps, decays, dur, rng=None, attack=0.0008, detune=None):
    """Sum of exponentially decaying sinusoids (modal synthesis)."""
    n = N(dur)
    t = tvec(n)
    y = np.zeros(n)
    for i, (f, a, d) in enumerate(zip(freqs, amps, decays)):
        if f >= SR * 0.45 or a == 0:
            continue
        ph = rng.uniform(0, 2 * np.pi) if rng is not None else 0.0
        y += a * np.sin(2 * np.pi * f * t + ph) * np.exp(-t / d)
    na = max(2, N(attack))
    y[:na] *= np.linspace(0, 1, na)
    k = min(n // 4, N(0.01))
    if k > 1:
        y[-k:] *= np.cos(0.5 * np.pi * np.linspace(0, 1, k)) ** 2
    return y


def pan_mono(x, p):
    """Equal-power pan, p in [-1, 1]."""
    th = (np.clip(p, -1, 1) + 1) * np.pi / 4
    return np.stack([x * np.cos(th), x * np.sin(th)], axis=1)


def stereo_width(x, w):
    m = x.mean(axis=1, keepdims=True)
    return m + (x - m) * w


# --------------------------------------------------------------------------
# timeline with optional wrap-around (circular) placement
# --------------------------------------------------------------------------
class Timeline:
    def __init__(self, n, channels=1, circular=False):
        self.n = n
        self.ch = channels
        self.circular = circular
        self.buf = np.zeros((n, channels)) if channels > 1 else np.zeros(n)

    def add(self, sig, t, gain=1.0, pan=0.0):
        if self.ch == 2 and sig.ndim == 1:
            sig = pan_mono(sig, pan)
        if self.ch == 1 and sig.ndim == 2:
            sig = sig.mean(axis=1)
        sig = sig * gain
        start = int(round(t * SR)) if isinstance(t, float) else int(t)
        L = len(sig)
        if self.circular:
            pos = start % self.n
            k = 0
            while k < L:
                c = min(self.n - pos, L - k)
                self.buf[pos:pos + c] += sig[k:k + c]
                k += c
                pos = 0
        else:
            a = max(start, 0)
            b = min(start + L, self.n)
            if b > a:
                self.buf[a:b] += sig[a - start:b - start]
        return self


# --------------------------------------------------------------------------
# synthetic reverb
# --------------------------------------------------------------------------
def make_ir(rt60, rng, dur=None, predelay=0.012, bright=0.5, lf=1.1, stereo=True,
            early=10, er_span=0.06, er_gain=0.6, hicut=9000.0):
    """Noise based multi-band decaying impulse response (unity gain 200 Hz-2 kHz)."""
    dur = dur or min(rt60 * 1.25, 8.0)
    n = N(dur)
    t = tvec(n)
    centers = np.array([90, 180, 360, 720, 1440, 2880, 5760, 11520.0])
    fac = np.where(centers < 300, lf, 1.0 - (1.0 - bright) *
                   np.clip(np.log2(centers / 600.0) / 4.0, 0, 1))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    lf_ = np.log2(np.maximum(f, 10.0))
    W = np.stack([np.exp(-0.5 * ((lf_ - np.log2(c)) / 0.7) ** 2) for c in centers])
    W /= np.sqrt((W ** 2).sum(axis=0, keepdims=True)) + 1e-9
    W *= mag_lp(f, hicut, 2)[None, :]
    chans = []
    for c in range(2 if stereo else 1):
        X = np.fft.rfft(rng.standard_normal(n))
        ir = np.zeros(n)
        for k in range(len(centers)):
            band = np.fft.irfft(X * W[k], n)
            ir += band * np.exp(-6.91 * t / (rt60 * fac[k]))
        # early reflections (sparse, low-passed taps)
        if early > 0:
            er = np.zeros(n)
            for _ in range(early):
                d = rng.uniform(0.004, er_span)
                i = N(d)
                if i < n:
                    er[i] += rng.choice([-1, 1]) * (1 - 0.7 * d / er_span)
            er = fft_filter(er, lambda f: mag_lp(f, 4500, 2))
            k = N(er_span)
            er *= er_gain * np.sqrt(np.mean(ir[:k] ** 2)) / (np.sqrt(np.mean(er[:k] ** 2)) + 1e-12)
            ir += er
        ramp = N(0.004)
        ir[:ramp] *= np.linspace(0, 1, ramp) ** 2
        ir = np.concatenate([np.zeros(N(predelay)), ir])
        # unity average power gain in the 200 Hz - 2 kHz band
        H = np.abs(np.fft.rfft(ir))
        fb = np.fft.rfftfreq(len(ir), 1.0 / SR)
        band = (fb > 200) & (fb < 2000)
        ir /= np.sqrt(np.mean(H[band] ** 2)) + 1e-12
        chans.append(ir)
    return np.stack(chans, axis=1) if stereo else chans[0]


def _conv(x, h, circular, n_out=None):
    y = sps.fftconvolve(x, h)
    n = len(x)
    if circular:
        out = y[:n].copy()
        k = n
        while k < len(y):
            c = min(n, len(y) - k)
            out[:c] += y[k:k + c]
            k += c
        return out
    return y[:n_out] if n_out else y


def reverb(x, ir, wet=0.3, dry=1.0, circular=False, tail=True):
    """
    Convolution reverb. x mono or stereo; ir mono or stereo.
    Returns stereo if ir is stereo, else mono. Non-circular output is
    extended by the IR length when tail=True.
    """
    n = x.shape[0]
    n_out = n + (ir.shape[0] if (tail and not circular) else 0)
    if ir.ndim == 1:
        src = mono(x)
        w = _conv(src, ir, circular)
        w = w[:n_out] if not circular else w
        out = np.zeros(len(w))
        out[:n] += dry * src
        return out + wet * w
    if x.ndim == 1:
        xl = xr = x
        dl = dr = x * 0.7071
    else:
        xl = 0.8 * x[:, 0] + 0.2 * x[:, 1]
        xr = 0.8 * x[:, 1] + 0.2 * x[:, 0]
        dl, dr = x[:, 0], x[:, 1]
    wl = _conv(xl, ir[:, 0], circular)
    wr = _conv(xr, ir[:, 1], circular)
    if not circular:
        wl, wr = wl[:n_out], wr[:n_out]
    out = np.zeros((len(wl), 2))
    out[:n, 0] += dry * dl
    out[:n, 1] += dry * dr
    out[:, 0] += wet * wl
    out[:, 1] += wet * wr
    return out


# --------------------------------------------------------------------------
# dynamics & mastering
# --------------------------------------------------------------------------
def limiter(x, ceiling_db=-1.5, look=0.003, release=0.06, circular=False):
    """Transparent look-ahead peak limiter (gain envelope; never exceeds ceiling)."""
    c = db2a(ceiling_db)
    pk = np.abs(x) if x.ndim == 1 else np.max(np.abs(x), axis=1)
    g = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    if g.min() >= 1.0:
        return x
    w = max(1, N(look))
    r = max(1, N(release))
    mode = "wrap" if circular else "nearest"
    g = minimum_filter1d(g, size=2 * (w + r) + 1, mode=mode)
    g = uniform_filter1d(g, size=2 * w + 1, mode=mode)
    g = np.minimum(g, 1.0)
    out = x * (g if x.ndim == 1 else g[:, None])
    # numerical safety
    m = np.max(np.abs(out))
    if m > c:
        out *= c / m
    return out


def remove_dc(x, circular=False, fc=18.0):
    if circular:
        return fft_filter(x, lambda f: mag_hp(f, fc, 2))
    y = highpass(x, fc, 2)
    return y


def master(x, loop=False, rms_db=None, peak_db=None, ceiling_db=-2.2, fade_out=0.0,
           fade_in=0.0):
    """DC removal, level normalisation (RMS or peak) and limiting."""
    x = np.nan_to_num(np.asarray(x, dtype=float))
    x = remove_dc(x, circular=loop)
    if not loop:
        x = fade(x, fade_in, max(fade_out, 0.004))
    if rms_db is not None:
        for _ in range(3):
            x = x * db2a(rms_db) / rms(x)
            x = limiter(x, ceiling_db, circular=loop)
    elif peak_db is not None:
        x = x * db2a(peak_db) / (np.max(np.abs(x)) + 1e-12)
    x = limiter(x, ceiling_db, circular=loop)
    if not loop:
        x[:1] = 0.0
    return x


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------
def _load_meta():
    if os.path.exists(META_PATH):
        with open(META_PATH) as fh:
            return json.load(fh)
    return {}


def save(name, x, loop, description, volume, quality=5):
    """Write OGG Vorbis (q5, 44.1 kHz) and register metadata for the manifest."""
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(CHECK_DIR, exist_ok=True)
    x = np.asarray(x, dtype=np.float32)
    assert np.all(np.isfinite(x)), name
    path = os.path.join(OUT_DIR, name)
    with tempfile.NamedTemporaryFile(suffix=".wav", dir=CHECK_DIR, delete=False) as tf:
        tmp = tf.name
    try:
        wavfile.write(tmp, SR, x)
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", tmp, "-c:a", "libvorbis",
                        "-q:a", str(quality), "-ar", str(SR), path], check=True)
    finally:
        os.remove(tmp)
    meta = _load_meta()
    meta[name] = {"loop": bool(loop), "description": description,
                  "suggested_volume": float(volume), "samples": int(x.shape[0]),
                  "channels": 1 if x.ndim == 1 else int(x.shape[1])}
    with open(META_PATH, "w") as fh:
        json.dump(meta, fh, indent=1)
    pk = a2db(np.max(np.abs(x)))
    print(f"  wrote {name:28s} {x.shape[0] / SR:7.2f}s ch={1 if x.ndim == 1 else 2} "
          f"peak={pk:6.1f} dB rms={a2db(rms(x)):6.1f} dB")
    return path


def decode(path):
    """
    Decode an audio file to a float array (n,) or (n, ch). Prefers libsndfile
    (python-soundfile, reference libvorbisfile decoding that honours the final
    Ogg granule position, i.e. sample-exact length); falls back to ffmpeg,
    whose Ogg demuxer can be off by a few hundred samples at the very end of
    short files.
    """
    try:
        import soundfile as sf
        x, sr = sf.read(path, dtype="float64", always_2d=False)
        return sr, x
    except ImportError:
        pass
    with tempfile.NamedTemporaryFile(suffix=".wav", dir=CHECK_DIR, delete=False) as tf:
        tmp = tf.name
    try:
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", path, "-c:a", "pcm_f32le",
                        tmp], check=True)
        sr, x = wavfile.read(tmp)
    finally:
        os.remove(tmp)
    return sr, x.astype(np.float64)


# --------------------------------------------------------------------------
# loop seam utilities
# --------------------------------------------------------------------------
def seam_metrics(x, win=0.05):
    """Compare the first and last `win` seconds and the boundary step."""
    k = N(win)
    rh, rt = a2db(rms(x[:k])), a2db(rms(x[-k:]))
    d = np.abs(np.diff(x, axis=0))
    if d.ndim == 2:
        d = d.max(axis=1)
    jump = float(np.max(np.abs(x[0] - x[-1])))
    local = float(np.max(np.concatenate([d[:k], d[-k:]])))
    p999 = float(np.percentile(d, 99.9))
    return {"rms_head_db": round(rh, 2), "rms_tail_db": round(rt, 2),
            "rms_diff_db": round(abs(rh - rt), 2), "boundary_step": round(jump, 5),
            "max_step_near_seam": round(local, 5), "p99_9_step": round(p999, 5),
            "ok": bool(abs(rh - rt) <= 1.5 and jump <= max(local, p999))}


def rotate_for_seam(x, busy=None, win=0.05, guard=0.3):
    """
    Circularly rotate a seamless loop so that its start lands where the
    50 ms RMS before/after the cut match best and the waveform is small
    there, avoiding `busy` regions (bool mask of event activity) when given.
    Rotation keeps the loop seamless (content is circular).
    """
    n = x.shape[0]
    k = N(win)
    m = mono(x) if x.ndim == 2 else x
    sq = np.concatenate([m[-k:], m, m[:k]]) ** 2
    cs = np.concatenate([[0.0], np.cumsum(sq)])
    idx = np.arange(n)
    pre = (cs[idx + k] - cs[idx]) / k
    post = (cs[idx + 2 * k] - cs[idx + k]) / k
    d = np.abs(10 * np.log10((pre + 1e-20) / (post + 1e-20)))
    score = d + 0.5 * np.abs(m) / (rms(m) + 1e-12)
    if busy is not None:
        g = N(guard)
        b = np.convolve(busy.astype(float), np.ones(2 * g + 1), mode="same") > 0
        score = score + 100.0 * b
    best = int(np.argmin(score))
    return np.roll(x, -best, axis=0), best
