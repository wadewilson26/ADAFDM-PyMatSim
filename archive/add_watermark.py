import numpy as np
from scipy.io import wavfile

def inject_watermark(input_file, output_file, watermark_freq, volume=0.15):
    try:
        # 1. Read the original data payload file
        fs, data = wavfile.read(input_file)
        
        # 2. Calculate the exact duration of the file
        t = np.arange(len(data)) / fs
        
        # 3. Generate the watermark tone
        watermark = np.sin(2 * np.pi * watermark_freq * t)
        
        # Scale the watermark to be quiet (15% of max 16-bit volume)
        watermark_scaled = watermark * (32767 * volume)
        
        # 4. Add the watermark to the original audio
        combined_data = data + watermark_scaled
        
        # 5. Prevent audio clipping (ensure it stays within 16-bit limits)
        combined_data = np.clip(combined_data, -32768, 32767)
        
        # 6. Save as the new file
        wavfile.write(output_file, fs, np.int16(combined_data))
        print(f"✅ Created '{output_file}' with a {watermark_freq:.0f} Hz watermark.")
        
    except FileNotFoundError:
        print(f"⚠️ ERROR: Could not find '{input_file}'.")

print("--- ADAFDM WATERMARK INJECTOR ---")
# If you are using the beep-less loop files, change these to "ofdm_loop.wav", etc.
inject_watermark("ofdm_tx.wav", "ofdm_watermarked.wav", watermark_freq=15000.0)
inject_watermark("afdm_tx.wav", "afdm_watermarked.wav", watermark_freq=17000.0)
print("---------------------------------")
print("Done! Move these watermarked files to your phone.")