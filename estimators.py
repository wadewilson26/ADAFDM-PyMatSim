# estimators.py
import numpy as np
from config import N

def estimate_normalized_doppler(tx_pilot, rx_pilot):
    """
    Upgraded Frequency-Domain (FFT) Estimator.
    Isolates the dominant Doppler shift even in doubly-dispersive
    multipath channels by finding the peak in the frequency spectrum.
    """
    min_len = min(len(tx_pilot), len(rx_pilot))
    tx_trunc = tx_pilot[:min_len]
    rx_trunc = rx_pilot[:min_len]
    
    # Isolate phase rotation
    phase_rotation = rx_trunc * np.conj(tx_trunc)
    
    # Zero-pad the FFT for high-resolution frequency binning
    # A pad factor of 8 gives the fractional Doppler resolution needed for our tight threshold
    fft_len = min_len * 8 
    freq_domain = np.fft.fft(phase_rotation, n=fft_len)
    
    # Find the strongest frequency bin (dominant Doppler path)
    max_bin = np.argmax(np.abs(freq_domain))
    
    # Account for negative frequencies (FFT shift logic)
    if max_bin > fft_len // 2:
        max_bin -= fft_len
        
    # Convert FFT bin index back to normalized Doppler shift
    estimated_nu = max_bin * N / fft_len
    
    return np.abs(estimated_nu)