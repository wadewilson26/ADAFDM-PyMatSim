import numpy as np
import scipy.io.wavfile as wav
from config import SystemConfig
from ofdm_modem import OFDMModem
from afdm_modem import AFDMModem

cfg = SystemConfig()
np.random.seed(42)

# Generate identical random payload bits for fair comparison
data_bits = np.random.randint(0, 2, cfg.NUM_DATA_BITS)

# --- 1. Build OFDM Frame (Mode 0) ---
print("⚙️ Generating OFDM Frame...")
ofdm = OFDMModem(cfg)
ofdm_signal = ofdm.modulate_frame(data_bits)
# Normalize to 16-bit PCM
ofdm_signal = ofdm_signal / np.max(np.abs(ofdm_signal))
wav.write("ofdm_tx.wav", cfg.FS, (ofdm_signal * 32767).astype(np.int16))
print(" Saved ofdm_tx.wav")

# --- 2. Build AFDM Frame (Mode 1) ---
print("⚙️ Generating AFDM Frame...")
afdm = AFDMModem(cfg)
afdm_signal = afdm.modulate_frame(data_bits)
afdm_signal = afdm_signal / np.max(np.abs(afdm_signal))
wav.write("afdm_tx.wav", cfg.FS, (afdm_signal * 32767).astype(np.int16))
print(" Saved afdm_tx.wav")

print("\n Waveforms ready for phone deployment!")