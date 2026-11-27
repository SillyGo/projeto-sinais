import numpy as np
import pandas as pd
from scipy.io import loadmat

def load_record(path):
    acc = loadmat(path, simplify_cells=True)["AccData"]
    signal = np.asarray(acc["Vib_Data"], dtype=float).squeeze()
    timestamps = np.asarray(acc["t"], dtype=float).squeeze()
    fs = float(acc["samplingRate"])
    return signal, timestamps, fs

def fft_feature(signal, fs=10000):
    signal = np.asarray(signal, dtype=float).squeeze()
    n = len(signal)
    centered = signal - np.mean(signal)
    window = np.hanning(n)
    fft = np.fft.rfft(centered * window)
    freqs = np.fft.rfftfreq(n, d=1/fs)
    amplitude = np.abs(fft) / np.sum(window)
    if n % 2 == 0:
        amplitude[1:-1] *= 2
    else:
        amplitude[1:] *= 2
    return freqs, amplitude

def spectral_metrics(signal, fs=10000):
    freqs, amp = fft_feature(signal, fs)

    positive = np.arange(1, len(freqs))
    kdom = positive[np.argmax(amp[positive])]
    freq_dom = freqs[kdom]
    mag_dom = amp[kdom]

    amp_no_dc = amp.copy()
    amp_no_dc[0] = 0
    centroid = np.sum(freqs * amp_no_dc) / np.sum(amp_no_dc)

    probability = amp_no_dc[positive] ** 2
    probability = probability / np.sum(probability)
    probability = probability[probability > 0]
    entropy = -np.sum(probability * np.log2(probability))

    return freqs, amp, freq_dom, mag_dom, centroid, entropy

FS = 10000
WINDOW_S = 0.2

def time_features(signal, fs=FS):
    signal = np.asarray(signal, dtype=float).squeeze()
    mean = np.mean(signal)
    rms = np.sqrt(np.mean(signal ** 2))
    std = np.std(signal)
    peak = np.max(np.abs(signal))
    pp = np.ptp(signal)
    crest = peak / rms if rms > 0 else np.nan
    duration = len(signal) / fs
    trapz = getattr(np, "trapezoid", None) or np.trapz
    power = trapz(signal ** 2, dx=1/fs) / duration
    return mean, rms, std, peak, pp, crest, power

bands = [(0, 500), (500, 2000), (2000, 5000)]

def window_features(signal, condition, source_file, fs=FS, window_s=WINDOW_S):
    n_window = int(round(fs * window_s))
    rows = []
    signal = np.asarray(signal, dtype=float).squeeze()

    for window_index, start in enumerate(range(0, len(signal) - n_window + 1, n_window)):
        segment = signal[start:start + n_window]
        mean, rms, std, peak, pp, crest, power = time_features(segment, fs)

        freqs, amp, freq_dom, mag_dom, centroid, entropy = spectral_metrics(segment, fs)

        window = np.hanning(len(segment))
        centered = segment - np.mean(segment)
        fft = np.fft.rfft(centered * window)
        psd = np.abs(fft) ** 2
        psd = psd / (fs * np.sum(window ** 2))
        if len(segment) % 2 == 0:
            psd[1:-1] *= 2
        else:
            psd[1:] *= 2

        band_powers = {}
        df = freqs[1] - freqs[0]
        for low, high in bands:
            mask = (freqs >= low) & (freqs <= high)
            band_powers[f"P_{low}_{high}"] = np.sum(psd[mask] * df)

        rows.append({
            "Condicao": condition,
            "Arquivo": source_file,
            "Janela": window_index,
            "Tempo_inicio_s": start / fs,
            "Media": mean,
            "RMS": rms,
            "Desvio_padrao": std,
            "Pico_absoluto": peak,
            "Pico_a_pico": pp,
            "Fator_de_crista": crest,
            "Potencia_media": power,
            "Freq_dominante_Hz": freq_dom,
            "Magnitude_pico": mag_dom,
            "Centroide_Hz": centroid,
            "Entropia_bits": entropy,
            **band_powers,
        })
    return pd.DataFrame(rows)
