# acoustic_tx_generator.py
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample
from ofdm_modem import generate_qpsk_symbols
from afdm_modem import afdm_modulate
from config import N

# --- Acoustic System Parameters ---
fs_audio = 44100          
f_carrier = 4000.0        
bb_sample_rate = 1000.0   
sync_freq = 2000.0        

print("--- ACOUSTIC ADAFDM GENERATOR ---")

# 1. Generate ADAFDM Baseband Signal
print("1. Generating Baseband ADAFDM symbols...")
c1 = 3.0 / (2 * N)
c2 = 1.0 / (2 * N)
tx_ints, tx_symbols = generate_qpsk_symbols(N)

# Modulate a single block
tx_bb_single = afdm_modulate(tx_symbols, c1, c2)

# --- THE FIX: Repeat the block 15 times so you have time to walk! ---
num_blocks = 15
tx_bb = np.tile(tx_bb_single, num_blocks) 
print(f"   -> Repeated payload {num_blocks} times for a longer transmission.")
# -------------------------------------------------------------------

np.save("tx_ground_truth_bits.npy", tx_ints)

# 2. Resample to Audio Rate
print("2. Upsampling to audio rate (44.1 kHz)...")
duration = len(tx_bb) / bb_sample_rate
num_audio_samples = int(duration * fs_audio)
tx_bb_up = resample(tx_bb, num_audio_samples)

# 3. Upconvert to Passband (Shift to 4000 Hz)
print("3. Modulating onto 4000 Hz acoustic carrier...")
t_audio = np.arange(num_audio_samples) / fs_audio
carrier = np.exp(1j * 2 * np.pi * f_carrier * t_audio)
tx_passband = np.real(tx_bb_up * carrier)
tx_passband = 0.5 * (tx_passband / np.max(np.abs(tx_passband)))

# 4. Create the Synchronization Preamble
print("4. Adding Synchronization Preamble...")
t_sync = np.arange(int(0.2 * fs_audio)) / fs_audio 
sync_pulse = 0.5 * np.sin(2 * np.pi * sync_freq * t_sync)
silence = np.zeros(int(0.1 * fs_audio))            

# 5. Assemble Final Audio Packet
final_audio = np.concatenate([sync_pulse, silence, tx_passband])
total_time = len(final_audio) / fs_audio

wav_data = np.int16(final_audio * 32767)
wavfile.write("adafdm_transmission.wav", fs_audio, wav_data)

print(f"\n✅ SUCCESS: 'adafdm_transmission.wav' created! (Total Duration: {total_time:.2f} seconds)")
print("Next Step: Transfer this file to your phone so you can play it.")