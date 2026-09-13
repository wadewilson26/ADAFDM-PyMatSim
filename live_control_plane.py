import socket
import numpy as np
import sounddevice as sd
import matplotlib.pyplot as plt
from scipy.signal import spectrogram
import queue
import sys
import os
from datetime import datetime

# --- System Parameters ---
fs_audio = 44100
chunk_duration = 0.5  
PHONE_IP = "10.68.48.137" 
UDP_PORT = 5005
DOPPLER_THRESHOLD = 0.5  

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print("--- LIVE ADAFDM CONTROL PLANE DEMONSTRATION ---")
print("1. Hit PLAY on your phone.")
print("2. Hold the phone COMPLETELY STILL for the first 3 seconds.")
print("3. Wait for the 'BASELINE LOCKED' message, then pace the room.\n")

current_mode = 0 
is_calibrated = False
calibration_chunks = 6 
calibrated_freqs = []
baseline_freq = 4800.0  
max_measured_doppler = 0.0

recorded_chunks = []
audio_queue = queue.Queue() # The bridge between the microphone and the brain

# This function runs continuously in the background!
def audio_callback(indata, frames, time, status):
    if status:
        print(status, file=sys.stderr)
    # Toss the seamless audio chunk into the queue
    audio_queue.put(indata.copy().flatten())

print("🎙️ Listening to seamless physical airwaves... (Press Ctrl+C to stop)")

try:
    chunk_counter = 1
    # Start the continuous background microphone stream
    with sd.InputStream(samplerate=fs_audio, channels=1, 
                        blocksize=int(chunk_duration * fs_audio), 
                        callback=audio_callback):
        while True:
            # The main loop waits for the background thread to hand it a chunk
            chunk = audio_queue.get()
            recorded_chunks.append(chunk) 

            # Fast Frequency Analysis (Runs in parallel while the mic keeps recording)
            N_fft = len(chunk)
            freq_domain = np.fft.fft(chunk, n=N_fft)
            freqs = np.fft.fftfreq(N_fft, 1/fs_audio)
            freq_mags = np.abs(freq_domain)

            wide_window = np.where((freqs > 4500) & (freqs < 5000))[0]
            noise_floor = np.median(freq_mags[wide_window])
            
            search_window = np.where((freqs > 4750) & (freqs < 4850))[0]
            peak_idx = search_window[np.argmax(freq_mags[search_window])]
            beacon_peak_amp = freq_mags[peak_idx]
            
            snr = beacon_peak_amp / (noise_floor + 1e-10)

            if snr > 5.0:
                f_received = freqs[peak_idx]
                
                if not is_calibrated:
                    calibrated_freqs.append(f_received)
                    print(f"[{chunk_counter}] 🔧 Calibrating hardware... hold still (SNR: {snr:.1f}x)")
                    
                    if len(calibrated_freqs) >= calibration_chunks:
                        baseline_freq = np.mean(calibrated_freqs)
                        is_calibrated = True
                        print(f"\n🎯 BASELINE LOCKED at {baseline_freq:.2f} Hz!")
                        print(f"🏃 You may now start walking.\n")
                else:
                    doppler = f_received - baseline_freq
                    
                    if abs(doppler) > abs(max_measured_doppler):
                        max_measured_doppler = doppler
                        
                    if abs(doppler) > DOPPLER_THRESHOLD:
                        desired_mode = 1
                        action = "🏃 MOTION DETECTED -> Triggering AFDM"
                    else:
                        desired_mode = 0
                        action = "🛑 STATIONARY -> Triggering OFDM"
                        
                    print(f"[{chunk_counter}] Doppler: {doppler:+.2f} Hz | {action}")

                    if desired_mode != current_mode:
                        msg = f"MODE:{desired_mode}".encode()
                        sock.sendto(msg, (PHONE_IP, UDP_PORT))
                        current_mode = desired_mode
            else:
                print(f"[{chunk_counter}] 🔇 Waiting for valid tone (SNR: {snr:.1f}x)...")
                
            chunk_counter += 1

except KeyboardInterrupt:
    print("\n🛑 Live demonstration stopped.")
    print("⏳ Stitching seamless audio and generating proof spectrogram...")
    
    rx_audio = np.concatenate(recorded_chunks)
    
    plt.figure(figsize=(12, 6))
    f_spec, t_spec, Sxx = spectrogram(rx_audio, fs=fs_audio, nperseg=2048, noverlap=1024)
    plt.pcolormesh(t_spec, f_spec, 10 * np.log10(Sxx + 1e-10), shading='gouraud', cmap='magma')
    plt.ylim(3000, 5000)
    plt.title(f'Continuous Airwaves History (Max Measured Doppler: {max_measured_doppler:.2f} Hz)')
    plt.ylabel('Frequency (Hz)')
    plt.xlabel('Time (s)')
    plt.colorbar(label='Power (dB)')
    plt.tight_layout()
    
    # --- AUTO-SAVE GRAPH FEATURE ---
    # 1. Create the graphs folder and live_demo subfolder if they don't exist
    save_dir = os.path.join("graphs", "live_demo")
    os.makedirs(save_dir, exist_ok=True)
    
    # 2. Determine the next sequential number (1, 2, 3...)
    existing_files = [f for f in os.listdir(save_dir) if f.startswith("doppler_spectrogram_") and f.endswith(".png")]
    next_index = 1
    
    if existing_files:
        indices = []
        for f in existing_files:
            try:
                # Extract the number from 'doppler_spectrogram_X.png'
                idx = int(f.split('_')[-1].split('.')[0])
                indices.append(idx)
            except ValueError:
                pass
        if indices:
            next_index = max(indices) + 1
            
    # 3. Generate the clean filename and save
    filename = f"doppler_spectrogram_{next_index}.png"
    filepath = os.path.join(save_dir, filename)
    
    plt.savefig(filepath, dpi=300, bbox_inches='tight')
    print(f"📁 Graph automatically saved to: {filepath}")
    
    print("✅ Spectrogram ready! Close the image window to exit.")
    plt.show()