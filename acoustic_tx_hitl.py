import numpy as np
import scipy.io.wavfile as wavfile
from scipy.signal import resample
import os

from ofdm_modem import generate_qpsk_symbols
from afdm_modem import afdm_modulate
from config import N, CP_LEN

# --- System Parameters ---
fs_audio = 44100
bb_sample_rate = 1000.0  
f_carrier = 4000.0
sync_freq = 2000.0
beacon_freq = 4800.0

# --- CRITICAL ALIGNMENT ALIGNMENT ---
# Must exactly match acoustic_rx_hitl_graphs.py (1 pilot + 50 payload = 51 blocks)
num_payload_blocks = 50 

print("--- ACOUSTIC HITL TRANSMITTER ---")
print(f"Generating physical waveform with 1 Pilot Block + {num_payload_blocks} Payload Blocks...")

# 1. Generate Ground Truth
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
print(f"✅ Ground truth data saved (Total payload bits: {num_payload_blocks * N * 2}).")

# 2. AFDM Baseband Modulation
c1 = 3.0 / (2 * N)
c2 = 1.0 / (2 * N)

tx_bb = np.array([], dtype=complex)

# Modulate and append Pilot (afdm_modulate already applies the CPP internally)
pilot_afdm = afdm_modulate(pilot_syms, c1, c2)
tx_bb = np.concatenate([tx_bb, pilot_afdm])

# Modulate and append Payload (afdm_modulate already applies the CPP internally)
for i in range(num_payload_blocks):
    block_syms = payload_syms_list[i*N : (i+1)*N]
    block_afdm = afdm_modulate(block_syms, c1, c2)
    tx_bb = np.concatenate([tx_bb, block_afdm])

# 3. Baseband to Passband Upconversion
num_audio_samples = int(len(tx_bb) * (fs_audio / bb_sample_rate))
tx_bb_up = resample(tx_bb, num_audio_samples)

t_tx = np.arange(num_audio_samples) / fs_audio
tx_passband = np.real(tx_bb_up * np.exp(1j * 2 * np.pi * f_carrier * t_tx))

# 4. Assembly: Sync + Silence + Payload + Beacon
t_sync = np.arange(int(0.2 * fs_audio)) / fs_audio
sync_tone = 0.5 * np.sin(2 * np.pi * sync_freq * t_sync)
silence = np.zeros(int(0.1 * fs_audio))

tx_full = np.concatenate([sync_tone, silence, tx_passband])

# Superimpose the continuous Doppler beacon (4800 Hz) over the entire transmission
t_full = np.arange(len(tx_full)) / fs_audio
beacon = 0.3 * np.sin(2 * np.pi * beacon_freq * t_full)
tx_final = tx_full + beacon

# 5. Normalize and Export
tx_final = tx_final / np.max(np.abs(tx_final))
wavfile.write("adafdm_hitl_tx.wav", fs_audio, np.float32(tx_final))

print("✅ 'adafdm_hitl_tx.wav' successfully generated.")
print("Transfer this file to your phone and play it when prompted by the RX script.")