import numpy as np
from scipy.io import wavfile
import os

def remove_beep(input_filename, output_filename, cutoff_seconds=0.3):
    try:
        # 1. Read the original audio
        fs, data = wavfile.read(input_filename)
        
        # 2. Calculate the exact number of samples to cut
        cutoff_samples = int(cutoff_seconds * fs)
        
        # 3. Slice the array to completely remove the sync header
        clean_data = data[cutoff_samples:]
        
        # 4. Save the new silent-start file
        wavfile.write(output_filename, fs, clean_data)
        print(f"✅ Created '{output_filename}' (Stripped first {cutoff_seconds} seconds)")
        
    except FileNotFoundError:
        print(f"⚠️ ERROR: Could not find '{input_filename}'. Make sure it is in this folder.")

print("--- ADAFDM SILENT LOOP GENERATOR ---")
remove_beep("ofdm_tx.wav", "ofdm_loop.wav")
remove_beep("afdm_tx.wav", "afdm_loop.wav")
print("------------------------------------")
print("Done! You can now move the new '_loop.wav' files to your phone.")