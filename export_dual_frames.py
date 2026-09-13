import numpy as np
import scipy.io.wavfile as wavfile
from scipy.signal import resample
import os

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

print("--- AUTOMATED DUAL-WAVEFORM EXPORTER ---")

# 1. Generate Shared Ground Truth (Used for BOTH waveforms)
_, pilot_syms = generate_qpsk_symbols(N)
np.save("hitl_pilot_symbols.npy", pilot_syms)

payload_ints_list = []
payload_syms_list = []
for _ in range(num_payload_blocks):
    ints, syms = generate_qpsk_symbols(N)
    payload_ints_list.extend(ints)
    payload_syms_list.extend(syms)

# Save exact integer sequence for BER checking at the receiver
np.save("hitl_payload_ints.npy", np.array(payload_ints_list))
print(f"✅ Shared Ground truth data saved (Total payload bits: {num_payload_blocks * N * 2}).")

# Helper function to upconvert and assemble the physical acoustic frame
def assemble_acoustic_frame(tx_bb, filename):
    # Baseband to Passband Upconversion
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
    print(f"✅ Generated: {filename}")

# 2. AFDM Baseband Modulation
print("\n⚙️ Modulating AFDM (High Mobility)...")
c1 = 3.0 / (2 * N)
c2 = 1.0 / (2 * N)
tx_bb_afdm = np.array([], dtype=complex)

tx_bb_afdm = np.concatenate([tx_bb_afdm, afdm_modulate(pilot_syms, c1, c2)])
for i in range(num_payload_blocks):
    block_syms = payload_syms_list[i*N : (i+1)*N]
    tx_bb_afdm = np.concatenate([tx_bb_afdm, afdm_modulate(block_syms, c1, c2)])

assemble_acoustic_frame(tx_bb_afdm, "afdm_tx.wav")

# 3. OFDM Baseband Modulation
print("⚙️ Modulating OFDM (Low Mobility)...")
tx_bb_ofdm = np.array([], dtype=complex)

tx_bb_ofdm = np.concatenate([tx_bb_ofdm, ofdm_modulate(pilot_syms)])
for i in range(num_payload_blocks):
    block_syms = payload_syms_list[i*N : (i+1)*N]
    tx_bb_ofdm = np.concatenate([tx_bb_ofdm, ofdm_modulate(block_syms)])

assemble_acoustic_frame(tx_bb_ofdm, "ofdm_tx.wav")

print("\n🚀 DONE! Transfer 'afdm_tx.wav' and 'ofdm_tx.wav' to your phone.")