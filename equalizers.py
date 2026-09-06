# equalizers.py
import numpy as np
from config import N, CP_LEN

def build_afdm_effective_channel(h_paths, path_delays, path_dopplers, N, c1, c2):
    """
    Vectorized construction of the ADAFDM Effective Channel matrix (H_eff).
    """
    m = np.arange(N).reshape(-1, 1)  # Column vector (N, 1)
    n = np.arange(N).reshape(1, -1)  # Row vector (1, N)
    
    # 1. Correct Vectorized DAFT Matrix (A)
    # Demodulation must perfectly mirror modulation: -j for c2, -j for FFT, -j for c1
    phase_matrix = 2 * np.pi * (c2 * (m**2) + (m * n)/N + c1 * (n**2))
    A = (1 / np.sqrt(N)) * np.exp(-1j * phase_matrix)
    
    # 2. Build the Time-Domain Channel Matrix (H_t)
    H_t = np.zeros((N, N), dtype=complex)
    
    for i in range(len(h_paths)):
        delay = int(path_delays[i])
        doppler = path_dopplers[i]
        
        # Doppler phase synced with the Cyclic Prefix offset
        doppler_phase = np.exp(1j * 2 * np.pi * doppler * (np.arange(N) + CP_LEN) / N)
        
        # True physical delay (shift rows DOWN along axis=0)
        shifted_path = np.roll(np.eye(N), delay, axis=0) * h_paths[i]
        H_t += np.diag(doppler_phase) @ shifted_path
        
    # 3. Compute Effective Channel: H_eff = A * H_t * A^H
    H_eff = A @ H_t @ A.conj().T
    
    return H_eff

def lmmse_equalize(rx_symbols, H_eff, snr_db):
    """
    Applies an O(N^3) dense LMMSE equalizer to recover the symbols.
    """
    snr_linear = 10**(snr_db / 10.0)
    noise_var = 1.0 / snr_linear  # Assuming transmitted signal power is 1
    
    # W = (H_eff^H * H_eff + noise_var * I)^-1 * H_eff^H
    I = np.eye(N)
    matrix_to_inv = H_eff.conj().T @ H_eff + noise_var * I
    W = np.linalg.inv(matrix_to_inv) @ H_eff.conj().T
    
    x_hat = W @ rx_symbols
    return x_hat