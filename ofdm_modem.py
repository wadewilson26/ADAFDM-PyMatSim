# ofdm_modem.py
import numpy as np
from config import N, CP_LEN

# QPSK Mapping Table (Normalized to unit power)
QPSK_MAP = {
    0: (1 + 1j) / np.sqrt(2),
    1: (-1 + 1j) / np.sqrt(2),
    2: (-1 - 1j) / np.sqrt(2),
    3: (1 - 1j) / np.sqrt(2)
}

def generate_qpsk_symbols(num_symbols):
    """Generates random QPSK symbols."""
    data_ints = np.random.randint(0, 4, num_symbols)
    symbols = np.array([QPSK_MAP[val] for val in data_ints])
    return data_ints, symbols

def demap_qpsk(rx_symbols):
    """Demaps received complex symbols to the closest QPSK constellation point."""
    constellation = np.array(list(QPSK_MAP.values()))
    data_ints = []
    for sym in rx_symbols:
        # Calculate Euclidean distance to all 4 points and pick the closest
        distances = np.abs(constellation - sym)
        data_ints.append(np.argmin(distances))
    return np.array(data_ints)

def ofdm_modulate(symbols):
    """Applies IFFT and adds the Cyclic Prefix."""
    # 1. IFFT (scaled by sqrt(N) to maintain signal power)
    time_signal = np.fft.ifft(symbols) * np.sqrt(N)
    
    # 2. Add Cyclic Prefix (copy the end of the block to the front)
    cp = time_signal[-CP_LEN:]
    tx_signal = np.concatenate([cp, time_signal])
    
    return tx_signal

def ofdm_demodulate_lmmse(rx_signal, h_impulse, snr_db):
    rx_block = rx_signal[CP_LEN : CP_LEN + N]
    Y = np.fft.fft(rx_block) / np.sqrt(N)
    H = np.fft.fft(h_impulse, N)
    
    # Match the noise variance to the simulated channel
    snr_linear = 10**(snr_db / 10.0)
    noise_var = 1.0 / snr_linear 
    
    # Per-subcarrier LMMSE weight: W = H* / (|H|^2 + noise_var)
    H_conj = np.conj(H)
    denom = (np.abs(H)**2) + noise_var
    W = H_conj / denom          
    
    X_hat = W * Y
    return X_hat