import numpy as np
import scipy.io.wavfile as wavfile
from scipy.signal import resample
import os
import shutil

from ofdm_modem import generate_qpsk_symbols, ofdm_modulate
from afdm_modem import afdm_modulate
from config import N, CP_LEN

# --- System Parameters ---
fs_audio = 44100
bb_sample_rate = 1000.0  
f_carrier = 4000.0
sync_freq = 2000.0
beacon_freq = 4800.0
num_payload_blocks = 50 

print("--- AUTOMATED MASTER AUDIO GENERATOR ---")
print(f"Generating physical waveforms with 1 Pilot Block + {num_payload_blocks} Payload Blocks...")

# ==========================================
# 1. GENERATE SHARED GROUND TRUTH
# ==========================================
_, pilot_syms = generate_qpsk_symbols(N)
np.save("hitl_pilot_symbols.npy", pilot_syms)

payload_ints_list = []
payload_syms_list = []
for _ in range(num_payload_blocks):
    ints, syms = generate_qpsk_symbols(N)
    payload_ints_list.extend(ints)
    payload_syms_list.extend(syms)

np.save("hitl_payload_ints.npy", np.array(payload_ints_list))
print(f"✅ Shared Ground truth data saved (Total payload bits: {num_payload_blocks * N * 2}).")

# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================
def assemble_acoustic_frame(tx_bb, filename):
    """Upconverts baseband to passband and adds the sync beep, silence, and Doppler beacon."""
    num_audio_samples = int(len(tx_bb) * (fs_audio / bb_sample_rate))
    tx_bb_up = resample(tx_bb, num_audio_samples)
    
    t_tx = np.arange(num_audio_samples) / fs_audio
    tx_passband = np.real(tx_bb_up * np.exp(1j * 2 * np.pi * f_carrier * t_tx))
    
    # Assembly: Sync + Silence + Payload + Beacon
    t_sync = np.arange(int(0.2 * fs_audio)) / fs_audio
    sync_tone = 0.5 * np.sin(2 * np.pi * sync_freq * t_sync)
    silence = np.zeros(int(0.1 * fs_audio))
    
    tx_full = np.concatenate([sync_tone, silence, tx_passband])
    
    # Superimpose the continuous Doppler beacon (4800 Hz)
    t_full = np.arange(len(tx_full)) / fs_audio
    beacon = 0.3 * np.sin(2 * np.pi * beacon_freq * t_full)
    tx_final = tx_full + beacon
    
    # Normalize to prevent speaker clipping
    tx_final = tx_final / np.max(np.abs(tx_final))
    wavfile.write(filename, fs_audio, np.float32(tx_final))
    print(f"✅ Generated Base File: {filename}")

def remove_beep(input_filename, output_filename, cutoff_seconds=0.3):
    """Slices the first 0.3 seconds off to create a seamless loop file."""
    try:
        fs, data = wavfile.read(input_filename)
        cutoff_samples = int(cutoff_seconds * fs)
        clean_data = data[cutoff_samples:]
        wavfile.write(output_filename, fs, clean_data)
        print(f"✅ Created Loop File: '{output_filename}' (Stripped first {cutoff_seconds}s)")
    except FileNotFoundError:
        print(f"⚠️ ERROR: Could not find '{input_filename}'.")

# ==========================================
# 3. BASEBAND MODULATION & EXPORT
# ==========================================
print("\n⚙️ Modulating AFDM (High Mobility)...")
c1 = 3.0 / (2 * N)
c2 = 1.0 / (2 * N)
tx_bb_afdm = np.array([], dtype=complex)

tx_bb_afdm = np.concatenate([tx_bb_afdm, afdm_modulate(pilot_syms, c1, c2)])
for i in range(num_payload_blocks):
    block_syms = payload_syms_list[i*N : (i+1)*N]
    tx_bb_afdm = np.concatenate([tx_bb_afdm, afdm_modulate(block_syms, c1, c2)])

assemble_acoustic_frame(tx_bb_afdm, "afdm_tx.wav")

print("⚙️ Modulating OFDM (Low Mobility)...")
tx_bb_ofdm = np.array([], dtype=complex)

tx_bb_ofdm = np.concatenate([tx_bb_ofdm, ofdm_modulate(pilot_syms)])
for i in range(num_payload_blocks):
    block_syms = payload_syms_list[i*N : (i+1)*N]
    tx_bb_ofdm = np.concatenate([tx_bb_ofdm, ofdm_modulate(block_syms)])

assemble_acoustic_frame(tx_bb_ofdm, "ofdm_tx.wav")

# ==========================================
# 4. GENERATE LEGACY & LOOP FILES
# ==========================================
print("\n✂️ Processing Utility Audio Files...")

# Support for your legacy receiver script
shutil.copy("afdm_tx.wav", "adafdm_hitl_tx.wav")
print("✅ Copied 'afdm_tx.wav' to 'adafdm_hitl_tx.wav' for legacy receiver compatibility.")

# Generate Beep-less Loop versions for the Live Demo
remove_beep("ofdm_tx.wav", "ofdm_loop.wav")
remove_beep("afdm_tx.wav", "afdm_loop.wav")

print("\n🚀 FULL GENERATION COMPLETE!")
print("-> Move 'ofdm_loop.wav' and 'afdm_loop.wav' to your phone for the Live Demo.")
print("-> Keep 'adafdm_hitl_tx.wav' on the phone if you want to run the older static BER test.")