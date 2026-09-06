import numpy as np
import sounddevice as sd
import matplotlib.pyplot as plt
from scipy.signal import spectrogram
import scipy.signal as signal
import os

from afdm_modem import afdm_demodulate
from ofdm_modem import demap_qpsk
from config import N, CP_LEN

# --- System Parameters ---
fs_audio = 44100
f_carrier = 4000.0
sync_freq = 2000.0
duration = 20.0  

print("--- TRUE HARDWARE-IN-THE-LOOP CONTROLLER ---")
print("1. Get your phone ready with the 14-second audio file.")
print("2. When recording starts, hit PLAY.")
print("3. Hold phone STILL for the first 3 seconds (Calibration).")
print("4. Then WALK smoothly towards/away from the laptop.")
print("---------------------------------------------------\n")

# --- 1. MAIN RECORDING (No more pre-recording delay!) ---
print(f"🎙️ Recording for {duration} seconds... GO! (Hit play now)")
rx_audio = sd.rec(int(duration * fs_audio), samplerate=fs_audio, channels=1, blocking=True, dtype='float32')
rx_audio = rx_audio.flatten()
print("✅ Recording complete. Processing physical physics...\n")

# --- 2. SYNCHRONIZATION LOCK ---
t_sync = np.arange(int(0.2 * fs_audio)) / fs_audio
template_sync = 0.5 * np.sin(2 * np.pi * sync_freq * t_sync)
correlation = np.correlate(rx_audio, template_sync, mode='valid')
sync_start_idx = np.argmax(correlation)

# --- 3. SPECTRAL SQUELCH & BASELINE (Tone Detection Only) ---
cal_start = sync_start_idx + len(template_sync) + int(0.1 * fs_audio)
cal_samples = int(1.0 * fs_audio)
cal_audio = rx_audio[cal_start : cal_start + cal_samples]

N_cal = len(cal_audio)
freqs_cal = np.fft.fftfreq(N_cal, 1/fs_audio)
freq_domain_cal = np.fft.fft(cal_audio, n=N_cal)

# Measure broadband noise floor
wide_window = np.where((freqs_cal > 4500) & (freqs_cal < 5000))[0]
noise_floor_amp = np.median(np.abs(freq_domain_cal[wide_window]))

# Measure narrow beacon peak
search_window_cal = np.where((freqs_cal > 4770) & (freqs_cal < 4830))[0]
beacon_idx = search_window_cal[np.argmax(np.abs(freq_domain_cal[search_window_cal]))]
beacon_peak_amp = np.abs(freq_domain_cal[beacon_idx])
baseline_freq = freqs_cal[beacon_idx]

# Calculate Spectral SNR
snr = beacon_peak_amp / (noise_floor_amp + 1e-10)

# The Ultimate Gate: Is the 4800 Hz tone actually there?
if snr < 5.0:
    print(f"⚠️ ERROR: SPECTRAL GATE FAILED!")
    print(f"   -> Signal SNR: {snr:.2f}x (Needs to be > 5.0x)")
    print("The script only heard silence, clapping, or room noise. No 4800 Hz beacon detected.")
    exit()

print(f"🎯 SNR Check Passed: Beacon is {snr:.2f}x louder than room noise!")
print(f"🔧 Hardware Baseline locked onto beacon at: {baseline_freq:.2f} Hz\n")

# --- 4. THE MOTION SNAPSHOT ---
data_start_idx = cal_start + cal_samples + int(0.1 * fs_audio)
walking_start_idx = data_start_idx + int(4.0 * fs_audio)
walking_samples = int(2.0 * fs_audio)

if walking_start_idx + walking_samples > len(rx_audio):
    rx_payload = rx_audio[-walking_samples:] 
else:
    rx_payload = rx_audio[walking_start_idx : walking_start_idx + walking_samples]

N_fft = len(rx_payload)
freq_domain = np.fft.fft(rx_payload, n=N_fft)
freqs = np.fft.fftfreq(N_fft, 1/fs_audio)

search_window = np.where((freqs > 4770) & (freqs < 4830))[0]
peak_idx = search_window[np.argmax(np.abs(freq_domain[search_window]))]
f_received = freqs[peak_idx]

measured_doppler = f_received - baseline_freq
speed_mps = 343.0 * (measured_doppler / 4800.0) 

print(f"📡 Physical Channel Measured:")
print(f"   -> Payload Peak Freq : {f_received:.2f} Hz")
print(f"   -> True Doppler Shift: {measured_doppler:.2f} Hz")
print(f"   -> Walking Speed     : {speed_mps:.2f} m/s\n")

# ==========================================
# 5. CLOSING THE LOOP: PHYSICAL AFDM DEMODULATION
# ==========================================
print("--- PHYSICAL BASEBAND DECODE PIPELINE ---")
try:
    pilot_symbols = np.load("hitl_pilot_symbols.npy")
    payload_ints = np.load("hitl_payload_ints.npy")
    print("✅ Ground truth '.npy' payload data loaded.")
except FileNotFoundError:
    print("⚠️ ERROR: Ground truth files not found. Run acoustic_tx_hitl.py first!")
    exit()

print("⏳ Downconverting acoustic passband back to baseband...")
bb_sample_rate = 1000.0

# Exact start of transmission (Sync pulse 0.2s + Silence 0.1s)
tx_start_idx = sync_start_idx + int(0.3 * fs_audio)

# Calculate exact duration of the 51 blocks (1 pilot + 50 payload)
num_blocks = 51
samples_per_block = N + CP_LEN
total_bb_samples = num_blocks * samples_per_block
tx_duration = total_bb_samples / bb_sample_rate
tx_audio_samples = int(tx_duration * fs_audio)

if tx_start_idx + tx_audio_samples > len(rx_audio):
    print("⚠️ Warning: Recording truncated. Using available data.")
    tx_audio_samples = len(rx_audio) - tx_start_idx
    num_blocks = int((tx_audio_samples / fs_audio) * bb_sample_rate) // samples_per_block

rx_passband = rx_audio[tx_start_idx : tx_start_idx + tx_audio_samples]

# Baseband Mixing
t_rx = np.arange(len(rx_passband)) / fs_audio
rx_bb_mix = rx_passband * np.exp(-1j * 2 * np.pi * f_carrier * t_rx)

# Low-pass filter (Cutoff at 500 Hz to remove the 4.8kHz beacon and 2x carrier)
sos = signal.butter(4, 500, 'low', fs=fs_audio, output='sos')
rx_bb_filt = signal.sosfiltfilt(sos, rx_bb_mix)

# Downsample back to 1000 Hz baseband
rx_bb = signal.resample(rx_bb_filt, total_bb_samples)

print("⏳ Running DAFT Demodulation & Acoustic Equalization...")
c1 = 3.0 / (2 * N)
c2 = 1.0 / (2 * N)

# Extract and demodulate Pilot Block
rx_pilot_bb = rx_bb[:samples_per_block]
rx_pilot_syms = afdm_demodulate(rx_pilot_bb, c1, c2)

# Simple 1-tap DAFT-domain channel estimation (Zero-Forcing)
H_est = rx_pilot_syms / (pilot_symbols + 1e-10)

# Demodulate Payload Blocks
recovered_ints = []
for b in range(1, num_blocks):
    block_bb = rx_bb[b * samples_per_block : (b + 1) * samples_per_block]
    rx_syms = afdm_demodulate(block_bb, c1, c2)
    
    # Equalize and Demap QPSK
    eq_syms = rx_syms / (H_est + 1e-10)
    recovered_ints.extend(demap_qpsk(eq_syms))

recovered_ints = np.array(recovered_ints)

# Calculate Real-World Physical BER
min_len = min(len(payload_ints), len(recovered_ints))
bit_errors = np.sum(payload_ints[:min_len] != recovered_ints[:min_len])
total_bits = min_len * 2  # 2 bits per QPSK symbol
physical_ber = bit_errors / total_bits

print(f"✅ Physical Demodulation Complete!")
print(f"   -> Total Payload Bits Decoded: {total_bits}")
print(f"   -> Hardware-in-the-Loop BER  : {physical_ber:.4f}\n")


# ==========================================
# PLOT: Separated Figures & 14-Second Spectrogram
# ==========================================
N_val = 256
ops_ON = N_val * np.log2(N_val)  
ops_ON3 = N_val ** 3             

if abs(measured_doppler) > 1.0:
    active_mode = "High-Mobility O(N^3)"
    active_ops = ops_ON3
    color_bar = 'red'
else:
    active_mode = "Low-Mobility O(N log N)"
    active_ops = ops_ON
    color_bar = 'green'

# --- Extract full 14 seconds for the visual plot ---
plot_start_idx = sync_start_idx
plot_samples = int(14.0 * fs_audio) 

if plot_start_idx + plot_samples > len(rx_audio):
    rx_full_plot = rx_audio[plot_start_idx:] 
else:
    rx_full_plot = rx_audio[plot_start_idx : plot_start_idx + plot_samples]

# --- FIGURE 1: The Full Transmission Spectrogram ---
plt.figure(1, figsize=(10, 6))
f, t, Sxx = spectrogram(rx_full_plot, fs=fs_audio, nperseg=1024, noverlap=512)
plt.pcolormesh(t, f, 10 * np.log10(Sxx + 1e-10), shading='gouraud', cmap='magma')
plt.ylim(3000, 5000)
plt.title(f'Physical Airwaves (Measured Doppler: {measured_doppler:.2f} Hz)')
plt.ylabel('Frequency (Hz)')
plt.xlabel('Time (s)')
plt.colorbar(label='Power (dB)')
plt.tight_layout()

# --- FIGURE 2: ADAFDM Real-Time Hardware Resource Allocation ---
plt.figure(2, figsize=(8, 6))
modes = ['Low Mobility\n$\\mathcal{O}(N \\log N)$', 'High Mobility\n$\\mathcal{O}(N^3)$']
ops = [ops_ON, ops_ON3]
bars = plt.bar(modes, ops, color=['green', 'red'], alpha=0.3)

if "High" in active_mode:
    bars[1].set_alpha(0.9)
else:
    bars[0].set_alpha(0.9)

plt.yscale('log')
plt.title('ADAFDM Hardware Resource Allocation')
plt.ylabel('Computational Operations (Log Scale)')
plt.grid(True, axis='y', linestyle='--')

trigger_text = f"Physical Doppler: {measured_doppler:.2f} Hz\nTriggered: {active_mode}"
plt.text(0.5, 10**5, trigger_text, ha='center', va='center', 
         bbox=dict(facecolor='white', alpha=1.0, edgecolor='black'), fontsize=12, fontweight='bold')
plt.tight_layout()

# --- AUTO-SAVE UNIQUE ACOUSTIC RUNS ---
save_dir = os.path.join('graphs', 'Acoustic_HITL')
os.makedirs(save_dir, exist_ok=True)

# 1. Find the next available integer for this specific run
counter = 1
while os.path.exists(os.path.join(save_dir, f"radar_spectrogram_{counter}.png")):
    counter += 1

# 2. Save Figure 1 (Spectrogram) and Figure 2 (Complexity)
plt.figure(1)
plt.savefig(os.path.join(save_dir, f"radar_spectrogram_{counter}.png"), dpi=300, bbox_inches='tight')

plt.figure(2)
plt.savefig(os.path.join(save_dir, f"radar_complexity_{counter}.png"), dpi=300, bbox_inches='tight')

print(f"\n💾 Physical radar log saved successfully:")
print(f"   -> Spectrogram: {save_dir}/radar_spectrogram_{counter}.png")
print(f"   -> Allocation : {save_dir}/radar_complexity_{counter}.png")

# Show both windows simultaneously
plt.show()