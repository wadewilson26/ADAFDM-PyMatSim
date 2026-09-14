"""
ADAFDM Gearbox — Phone-Side Transmitter (Pydroid 3)
=====================================================
Runs on an Android device via Pydroid 3. Listens for UDP "MODE:0" / "MODE:1"
commands from the laptop-side control plane and instantly switches which
acoustic waveform loop is playing, while displaying the current mode on screen.

SETUP INSTRUCTIONS:
1. Install Pydroid 3 from the Google Play Store on your Android device.
2. Generate your OFDM/AFDM loop .wav files (see export_dual_frames.py / strip_beep.py
   in the main repo) and transfer them to your phone's storage.
3. Update the CONFIG section below with your own file paths and port.
4. Run this script in Pydroid 3, then run live_control_plane.py on your laptop
   (update PHONE_IP there to match this device's local IP address).
5. Both devices must be on the same Wi-Fi network.

DEPENDENCIES (install via Pydroid 3's pip):
    pip install pygame
"""

import socket
import threading
import time
import pygame
import sys

# =========================================================
# CONFIG — Edit these values for your own setup
# =========================================================

# Path to your two acoustic loop files on the phone's storage.
# On most Android/Pydroid setups this will look like:
#   /sdcard/<your_folder>/<filename>.wav
AUDIO_PATH_MODE_0 = "/sdcard/<YOUR_FOLDER>/ofdm_loop.wav"  # Low-mobility waveform
AUDIO_PATH_MODE_1 = "/sdcard/<YOUR_FOLDER>/afdm_loop.wav"  # High-mobility waveform

# UDP port this device listens on. Must match UDP_PORT in live_control_plane.py.
LISTEN_PORT = 5005

# Sample rate of your generated .wav files (must match your transmitter's fs_audio).
AUDIO_SAMPLE_RATE = 44100

# Display labels/colors for each mode — customize for your own project's naming.
MODE_LABELS = {
    0: {"name": "MODE_0", "subtitle": "Low Mobility Active", "color": (0, 120, 0)},
    1: {"name": "MODE_1", "subtitle": "High Mobility Active", "color": (180, 0, 0)},
}

# =========================================================
# 1. Pygame Graphics & Audio Initialization
# =========================================================
pygame.init()
pygame.mixer.init(frequency=AUDIO_SAMPLE_RATE, size=-16, channels=1, buffer=1024)

screen = pygame.display.set_mode((0, 0))
pygame.display.set_caption("Adaptive Waveform Gearbox")

font_large = pygame.font.SysFont(None, 120)
font_small = pygame.font.SysFont(None, 50)

print("⏳ Loading acoustic waveform files...")
try:
    sound_mode_0 = pygame.mixer.Sound(AUDIO_PATH_MODE_0)
    sound_mode_1 = pygame.mixer.Sound(AUDIO_PATH_MODE_1)
except Exception as e:
    screen.fill((255, 0, 0))
    error_txt = font_small.render("⚠️ ERROR: Audio files not found! Check CONFIG paths.", True, (255, 255, 255))
    screen.blit(error_txt, (50, 100))
    pygame.display.flip()
    time.sleep(5)
    sys.exit()

current_mode = 0
running = True

# =========================================================
# 2. Threaded UDP Listener
# =========================================================
def udp_listener():
    """
    Listens for 'MODE:<int>' UDP packets on LISTEN_PORT and updates current_mode.
    Runs in a background thread so it never blocks the audio/UI loop.
    """
    global current_mode, running
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", LISTEN_PORT))
    sock.settimeout(0.5)

    while running:
        try:
            data, addr = sock.recvfrom(1024)
            msg = data.decode().strip()
            if msg.startswith("MODE:"):
                new_mode = int(msg.split(":")[1])
                if new_mode != current_mode:
                    current_mode = new_mode
        except socket.timeout:
            continue
        except Exception:
            pass

net_thread = threading.Thread(target=udp_listener, daemon=True)
net_thread.start()

# =========================================================
# 3. Main Audio & UI Loop
# =========================================================
channel = pygame.mixer.Channel(0)
screen_w, screen_h = screen.get_size()

# Track which file is physically playing right now, separate from current_mode,
# so we only interrupt playback when the mode has actually changed.
playing_mode = -1

# NOTE: channel.stop() interrupts playback at an arbitrary point in the waveform,
# not at a zero-crossing or block boundary — this can cause an audible click and
# a brief discontinuity in whatever signal you're transmitting at the switch
# instant. If your receiver measures something (e.g. a continuous beacon tone)
# from the same audio stream, that measurement can glitch briefly at transitions.
# TODO (optional): if this matters for your application, play a continuous
# reference/beacon tone on a separate, always-running pygame.mixer.Channel that
# is never stopped, and only swap the payload on this channel.

try:
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        # --- UPDATE SCREEN VISUALS ---
        label = MODE_LABELS.get(current_mode, MODE_LABELS[0])
        screen.fill(label["color"])

        text_mode = font_large.render(label["name"], True, (255, 255, 255))
        text_sub = font_small.render(label["subtitle"], True, (255, 255, 255))

        screen.blit(text_mode, (screen_w // 2 - text_mode.get_width() // 2, screen_h // 2 - 100))
        screen.blit(text_sub, (screen_w // 2 - text_sub.get_width() // 2, screen_h // 2 + 50))

        pygame.display.flip()

        # --- INSTANT AUDIO SWITCHING LOGIC ---
        if current_mode != playing_mode:
            channel.stop()
            active_sound = sound_mode_1 if current_mode == 1 else sound_mode_0
            channel.play(active_sound, loops=-1)
            playing_mode = current_mode

        time.sleep(0.05)

except KeyboardInterrupt:
    running = False
    pygame.quit()