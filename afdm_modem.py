import numpy as np
from config import N, CP_LEN

def afdm_modulate(symbols, c1, c2):
    """
    Applies the Inverse Discrete Affine Fourier Transform (IDAFT) and adds CPP.
    """
    m = np.arange(N)
    n_idx = np.arange(N)
    
    # 1. Pre-chirp
    pre_chirp = np.exp(1j * 2 * np.pi * c2 * (m**2))
    x_prime = symbols * pre_chirp
    
    # 2. IFFT
    x_double_prime = np.fft.ifft(x_prime) * np.sqrt(N)
    
    # 3. Post-chirp
    post_chirp = np.exp(1j * 2 * np.pi * c1 * (n_idx**2))
    time_signal = x_double_prime * post_chirp
    
    # 4. Add Chirp-Periodic Prefix (CPP)
    n_prefix = np.arange(-CP_LEN, 0)
    # The phase shift mandated by the CPP formula
    cpp_phase = np.exp(-1j * 2 * np.pi * c1 * (N**2 + 2 * N * n_prefix))
    
    # Grab the end of the signal and apply the phase shift
    s_end = time_signal[-CP_LEN:]
    cpp = s_end * cpp_phase
    
    tx_signal = np.concatenate([cpp, time_signal])
    
    return tx_signal

def afdm_demodulate(rx_signal, c1, c2):
    """
    Removes CPP and applies the Discrete Affine Fourier Transform (DAFT).
    """
    m = np.arange(N)
    n_idx = np.arange(N)
    
    # 1. Remove CPP
    rx_block = rx_signal[CP_LEN : CP_LEN + N]
    
    # 2. Post-chirp conjugate (remove post-chirp)
    post_chirp_conj = np.exp(-1j * 2 * np.pi * c1 * (n_idx**2))
    y_prime = rx_block * post_chirp_conj
    
    # 3. FFT
    y_double_prime = np.fft.fft(y_prime) / np.sqrt(N)
    
    # 4. Pre-chirp conjugate (remove pre-chirp)
    pre_chirp_conj = np.exp(-1j * 2 * np.pi * c2 * (m**2))
    rx_symbols = y_double_prime * pre_chirp_conj
    
    return rx_symbols

def generate_tx_signal(num_subcarriers):
    """
    Generates N random QPSK symbols and returns them as separated 
    contiguous real and imaginary arrays for MATLAB compatibility.
    """
    real_part = np.random.choice([-1.0, 1.0], size=num_subcarriers)
    imag_part = np.random.choice([-1.0, 1.0], size=num_subcarriers)
    
    # Normalize power
    real_part = real_part / np.sqrt(2)
    imag_part = imag_part / np.sqrt(2)
    
    # Return as a tuple of two strictly contiguous real arrays
    return (np.ascontiguousarray(real_part), np.ascontiguousarray(imag_part))