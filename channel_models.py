# channel_models.py
import numpy as np

def add_awgn(signal, snr_db):
    """
    Adds Additive White Gaussian Noise (AWGN) to a complex signal.
    """
    sig_power = np.mean(np.abs(signal)**2)
    snr_linear = 10 ** (snr_db / 10.0)
    noise_power = sig_power / snr_linear
    noise = np.sqrt(noise_power / 2) * (np.random.randn(len(signal)) + 1j * np.random.randn(len(signal)))
    return signal + noise, noise_power

def apply_multipath_channel(signal, power_delay_profile_db, delay_taps):
    """
    Applies a static multipath Rayleigh fading channel (Doppler = 0).
    """
    pdp_linear = 10 ** (np.array(power_delay_profile_db) / 10.0)
    tap_amplitudes = np.sqrt(pdp_linear)
    h = (np.random.randn(len(delay_taps)) + 1j * np.random.randn(len(delay_taps))) / np.sqrt(2)
    h = h * tap_amplitudes
    
    max_delay = max(delay_taps)
    impulse_response = np.zeros(max_delay + 1, dtype=complex)
    for i, delay in enumerate(delay_taps):
        impulse_response[delay] = h[i]
        
    rx_signal = np.convolve(signal, impulse_response, mode='full')
    return rx_signal, impulse_response

def apply_doubly_dispersive_channel(signal, pdp_db, delays, dopplers, N_subcarriers):
    """
    Applies Delay (Multipath) + Doppler shift to a signal.
    """
    pdp_linear = 10 ** (np.array(pdp_db) / 10.0)
    tap_amplitudes = np.sqrt(pdp_linear)
    
    h_paths = (np.random.randn(len(delays)) + 1j * np.random.randn(len(delays))) / np.sqrt(2)
    h_paths = h_paths * tap_amplitudes
    
    N_sig = len(signal)
    max_delay = max(delays)
    rx_len = N_sig + max_delay
    rx_signal = np.zeros(rx_len, dtype=complex)
    n_idx = np.arange(rx_len)
    
    h_impulse_static = np.zeros(max_delay + 1, dtype=complex)
    
    for i, delay in enumerate(delays):
        shifted_signal = np.zeros(rx_len, dtype=complex)
        shifted_signal[delay:delay+N_sig] = signal
        
        doppler_phase = np.exp(1j * 2 * np.pi * (dopplers[i] / N_subcarriers) * n_idx)
        rx_signal += h_paths[i] * shifted_signal * doppler_phase
        
        h_impulse_static[delay] = h_paths[i]
        
    return rx_signal, h_paths, h_impulse_static