import numpy as np
import sounddevice as sd

# --- Parameters ---
fs = 44100
duration = 4.0      
f_carrier = 4000.0
c_sound = 343.0     

print("\n--- ACOUSTIC PASSIVE RADAR ---")
print("1. Start playing a 4000 Hz tone on your smartphone.")
print("2. Stand a few feet away from the laptop.")
print("3. When the recording starts, walk smoothly TOWARD the laptop.")
print("------------------------------\n")

# 1. Listen Only (No transmitting)
print("🎙️ Recording... WALK NOW!")
rx_signal = sd.rec(int(duration * fs), samplerate=fs, channels=1, blocking=True, dtype='float32')
rx_signal = rx_signal.flatten()
print("✅ Recording complete. Calculating physics...\n")

# 2. High-Resolution FFT Estimator
N_fft = len(rx_signal) * 8 
freq_domain = np.fft.fft(rx_signal, n=N_fft)
freqs = np.fft.fftfreq(N_fft, 1/fs)

# Isolate the search area 
search_window = np.where((freqs > 3900) & (freqs < 4100))[0]
peak_idx = search_window[np.argmax(np.abs(freq_domain[search_window]))]
f_received = freqs[peak_idx]

# 3. Calculate Physics
doppler_shift = f_received - f_carrier
speed_mps = c_sound * (doppler_shift / f_carrier)

print(f"--- RESULTS ---")
print(f"Carrier Frequency  : {f_carrier} Hz")
print(f"Received Frequency : {f_received:.2f} Hz")
print(f"Doppler Shift      : {doppler_shift:.2f} Hz")
print(f"Estimated Speed    : {speed_mps:.2f} m/s")

print("\n--- MOVEMENT CLASSIFICATION ---")
if doppler_shift > 0.5:
    print("🚀 Direction: Moving TOWARD the receiver (Positive Doppler / Blue Shift)")
elif doppler_shift < -0.5:
    print("🚀 Direction: Moving AWAY from the receiver (Negative Doppler / Red Shift)")
else:
    print("🛑 Direction: STATIC (No significant movement detected)")