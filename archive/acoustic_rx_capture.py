# acoustic_rx_capture.py
import numpy as np
import sounddevice as sd
import matplotlib.pyplot as plt

# --- System Parameters ---
fs_audio = 44100
duration = 8.0          # Listen for 8 seconds to give you plenty of time
sync_freq = 2000.0      # The frequency of our "Radar Lock" beep

print("--- ACOUSTIC RECEIVER: SYNC TEST ---")
print("1. Get your phone ready with the 'adafdm_transmission.wav' file.")
print("2. When the recording starts, hit PLAY on your phone and walk around.")
print("------------------------------------\n")

# 1. Record the Audio
print("🎙️ Recording for 8 seconds... Hit PLAY on your phone NOW!")
rx_audio = sd.rec(int(duration * fs_audio), samplerate=fs_audio, channels=1, blocking=True, dtype='float32')
rx_audio = rx_audio.flatten()
print("✅ Recording complete. Running synchronization algorithms...\n")

# 2. Recreate the exact Sync Pulse to use as a "Template"
t_sync = np.arange(int(0.2 * fs_audio)) / fs_audio 
template_sync = 0.5 * np.sin(2 * np.pi * sync_freq * t_sync)

# 3. Cross-Correlation (The DSP magic to find the beep in the noise)
# This slides the template across the recording until it finds a perfect match
correlation = np.correlate(rx_audio, template_sync, mode='valid')
sync_start_idx = np.argmax(correlation)
sync_end_idx = sync_start_idx + len(template_sync)

# 4. Calculate Data Start
# We know we put exactly 0.1 seconds of silence between the beep and the data
silence_samples = int(0.1 * fs_audio)
data_start_idx = sync_end_idx + silence_samples

print(f"🎯 Target Locked!")
print(f"Sync Beep detected at sample : {sync_start_idx}")
print(f"Data Burst begins at sample  : {data_start_idx}")

# 5. Visualization to verify the lock
t_axis = np.arange(len(rx_audio)) / fs_audio

plt.figure(figsize=(12, 6))
plt.plot(t_axis, rx_audio, 'b-', label='Received Raw Audio', alpha=0.7)

# Draw a massive red line exactly where the math thinks the data starts
plt.axvline(x=(data_start_idx / fs_audio), color='r', linestyle='--', linewidth=2, label='CALCULATED DATA START')

plt.title('Acoustic Synchronization (Cross-Correlation Lock)')
plt.xlabel('Time (seconds)')
plt.ylabel('Amplitude')
plt.legend(loc='upper right')
plt.grid(True)
plt.tight_layout()
plt.show()