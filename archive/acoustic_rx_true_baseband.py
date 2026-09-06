# acoustic_rx_true_baseband.py
import numpy as np
import sounddevice as sd
import matplotlib.pyplot as plt
from scipy.signal import butter, filtfilt, resample
from config import N, CP_LEN
from afdm_modem import afdm_demodulate 

# --- System Parameters ---
fs_audio = 44100
f_carrier = 4000.0
bb_sample_rate = 1000.0
sync_freq = 2000.0
duration = 8.0
num_payload_blocks = 15

print("--- TRUE BASEBAND PHYSICAL DEMODULATOR ---")
print("1. Hit PLAY on 'adafdm_hitl_tx.wav'.")
print("2. Keep the phone PERFECTLY STILL for this baseline test.")
print("------------------------------------------\n")

# 1. Record the Audio
print("🎙️ Recording for 8 seconds... GO!")
rx_audio = sd.rec(int(duration * fs_audio), samplerate=fs_audio, channels=1, blocking=True, dtype='float32')
rx_audio = rx_audio.flatten()
print("✅ Recording complete. Executing Physical DSP Pipeline...\n")

# 2. Synchronization Lock
t_sync = np.arange(int(0.2 * fs_audio)) / fs_audio
template_sync = 0.5 * np.sin(2 * np.pi * sync_freq * t_sync)
correlation = np.correlate(rx_audio, template_sync, mode='valid')
sync_start_idx = np.argmax(correlation)
data_start_idx = sync_start_idx + len(template_sync) + int(0.1 * fs_audio)

# The total number of baseband samples is (1 Pilot + 15 Payload blocks) * (N + CP_LEN)
sym_len = N + CP_LEN
total_bb_samples = (1 + num_payload_blocks) * sym_len
total_audio_samples = int((total_bb_samples / bb_sample_rate) * fs_audio)

# Extract exact payload audio
rx_passband = rx_audio[data_start_idx : data_start_idx + total_audio_samples]

# 3. Digital Downconversion (Passband to Baseband)
print("🔄 Downconverting from 4000 Hz to Baseband...")
t_rx = np.arange(len(rx_passband)) / fs_audio
carrier_rx = np.exp(-1j * 2 * np.pi * f_carrier * t_rx)
rx_bb_raw = rx_passband * carrier_rx

# 4. Low-Pass Filter (Remove the 8000 Hz image)
print("🎛️ Filtering out double-frequency image...")
nyq = 0.5 * fs_audio
cutoff = (bb_sample_rate / 2) / nyq
b, a = butter(4, cutoff, btype='low')
rx_bb_filtered = filtfilt(b, a, rx_bb_raw)

# 5. Decimation (Downsample to 1000 Hz baseband rate)
print("📉 Decimating to baseband sampling rate...")
rx_bb = resample(rx_bb_filtered, total_bb_samples)

# 6. CFO Estimation & Derotation (Fixing the Hardware Clock)
# We find the dominant frequency error in the baseband signal
freq_domain = np.fft.fft(rx_bb)
freqs = np.fft.fftfreq(len(rx_bb), 1/bb_sample_rate)
cfo_estimate = freqs[np.argmax(np.abs(freq_domain))]
print(f"⏱️ Hardware Clock Offset Detected: {cfo_estimate:.2f} Hz")

t_bb = np.arange(len(rx_bb)) / bb_sample_rate
cfo_correction = np.exp(-1j * 2 * np.pi * cfo_estimate * t_bb)
rx_bb_corrected = rx_bb * cfo_correction

# Normalize power
rx_bb_corrected = rx_bb_corrected / np.std(rx_bb_corrected)

# 7. True Physical BER Simulation Sweep
print("📊 Sweeping SNR over TRUE physical data...")
try:
    ground_truth_ints = np.load("hitl_payload_ints.npy")
except FileNotFoundError:
    print("❌ Error: 'hitl_payload_ints.npy' not found. Run the HITL TX generator first.")
    exit()

snr_db_range = np.arange(0, 31, 5)
ber_physical = []

c1 = 3.0 / (2 * N)
c2 = 1.0 / (2 * N)

# We sweep noise over the physical signal, extract blocks, and demodulate
for snr in snr_db_range:
    # Add synthetic AWGN to the true physical signal
    noise_power = 10 ** (-snr / 10)
    noise = np.sqrt(noise_power / 2) * (np.random.randn(len(rx_bb_corrected)) + 1j * np.random.randn(len(rx_bb_corrected)))
    rx_noisy = rx_bb_corrected + noise
    
    # Strip the pilot (first full symbol), keep the payload
    rx_payload_only = rx_noisy[sym_len:] 
    
    total_errors = 0
    total_bits = 0
    
    # Demodulate block by block
    for i in range(num_payload_blocks):
        block = rx_payload_only[i*sym_len : (i+1)*sym_len]
        # Decode the actual physical QPSK bits
        rx_syms = afdm_demodulate(block, c1, c2) 
        
        # Simple QPSK minimum distance mapping (Quadrant detection)
        rx_ints = np.zeros(N, dtype=int)
        for k in range(N):
            if np.real(rx_syms[k]) > 0 and np.imag(rx_syms[k]) > 0: rx_ints[k] = 0
            elif np.real(rx_syms[k]) < 0 and np.imag(rx_syms[k]) > 0: rx_ints[k] = 1
            elif np.real(rx_syms[k]) < 0 and np.imag(rx_syms[k]) < 0: rx_ints[k] = 2
            else: rx_ints[k] = 3
            
        gt_block = ground_truth_ints[i*N : (i+1)*N]
        total_errors += np.sum(rx_ints != gt_block)
        total_bits += N
        
    ber = total_errors / total_bits
    ber_physical.append(ber)

# ==========================================
# PLOT: True Physical BER Curve
# ==========================================
plt.figure(figsize=(8, 6))
plt.semilogy(snr_db_range, ber_physical, 'b-o', label='Physical ADAFDM Decoding', linewidth=2)
plt.title(f'True Physical BER vs. SNR (CFO Corrected: {cfo_estimate:.2f} Hz)')
plt.xlabel('Signal-to-Noise Ratio (dB)')
plt.ylabel('Bit Error Rate (BER)')
plt.grid(True, which='both', linestyle='--')
plt.legend()
plt.tight_layout()
plt.show()

print("\n🎯 DSP Pipeline Finished.")