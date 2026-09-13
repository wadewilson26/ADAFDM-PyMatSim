# Adaptive ADAFDM: A Computationally Efficient Hybrid Multicarrier Architecture

## Overview
This repository contains a complete, cross-platform Software-Defined Radio (SDR) simulation suite developed for advanced digital signal processing research. It models a closed-loop adaptive communication system designed for high-mobility environments, such as autonomous UAVs, low-earth orbit (LEO) satellites, and high-speed vehicular networks.

The architecture dynamically toggles between standard **OFDM** (Orthogonal Frequency Division Multiplexing) and **AFDM** (Affine Frequency Division Multiplexing) to optimize the trade-off between link reliability under severe Doppler spread and baseband computational load. 

This suite features a unified state machine, cross-language Python-to-MATLAB bridging, and an advanced **Acoustic Hardware-in-the-Loop (HITL) network** that uses live UDP socket programming and smartphone hardware to physically demonstrate the adaptive algorithm in real-time.

---

## The Problem & Proposed Solution

### The Mathematical Bottleneck
Standard OFDM is computationally lightweight ($\mathcal{O}(N \log N)$ via the FFT). However, in doubly-dispersive channels (where signals suffer from both multipath delay and severe Doppler shifts), OFDM subcarriers lose orthogonality, resulting in catastrophic Inter-Carrier Interference (ICI). 

AFDM solves this by utilizing the Discrete Affine Fourier Transform (DAFT). By modulating data onto discrete linear chirps defined by parameters $c_1$ and $c_2$, AFDM achieves full delay-Doppler diversity, maintaining a robust link. However, this resilience requires heavy $\mathcal{O}(N^3)$ matrix inversions for Linear Minimum Mean Square Error (LMMSE) equalization at the receiver. Running AFDM continuously on embedded hardware drains battery and causes processing bottlenecks.

### The Hybrid Gearbox Architecture
This project implements an Adaptive ADAFDM Controller that acts as a physical layer "gearbox." 
* A custom zero-padded FFT Doppler estimator evaluates the channel's mobility in real-time.
* A mathematically derived switching threshold ($\gamma_{doppler}$) routes low-mobility bursts to the standard OFDM pipeline.
* The system reserves the heavy AFDM LMMSE equalizer exclusively for high-mobility transit bursts, drastically reducing total CPU load while maintaining zero-error communication.

---

## 🏗️ System Architecture: The Three Pillars

| Pillar | Environment | Technical Execution |
| :--- | :--- | :--- |
| **1. Theoretical Baseline** | Pure Python | Executes Monte Carlo simulations across AWGN and Rayleigh fading channels. Generates theoretical Bit Error Rate (BER) curves, derives the $\gamma_{doppler}$ threshold, and logs baseline baseband CPU execution times. |
| **2. Co-Simulation** | Python $\rightarrow$ MATLAB | A high-fidelity physics engine. Python generates logical QPSK payloads; MATLAB dynamically constructs the True DAFT Effective Channel matrix ($H_{eff}$) and applies LMMSE equalization. Renders a live 6-panel telemetry dashboard (Constellations, Channel Impulse Responses, and Spectrograms). |
| **3. Acoustic HITL** | Airwaves & UDP | Transmits a $4000\text{ Hz}$ QPSK-modulated acoustic waveform alongside a continuous $4800\text{ Hz}$ radar beacon. The receiver calculates physical Doppler shifts from a walking subject and triggers asynchronous UDP packets to swap the transmitter's mode. |

---

## ⚙️ Installation & Setup

### Laptop Prerequisites
1. **Python 3.8+** installed.
2. **MATLAB** (R2021a or newer recommended) installed and added to your system PATH.
3. **MATLAB Engine API for Python:**
   * *For MATLAB R2022b and newer:* Run `python -m pip install matlabengine` in your terminal.
   * *For older versions:* Navigate to your MATLAB `/extern/engines/python` folder and run `python setup.py install`.
4. **Required libraries:** `pip install numpy scipy matplotlib sounddevice`

### Phone Transmitter Setup (Pillar 3)
To run the live walking demonstration, an Android device is required to act as the transmitting node.
1. Install **Pydroid 3** from the Google Play Store.
2. Ensure both the phone and laptop are connected to the same Local Area Network (Wi-Fi).
3. Transfer the `live_tx_phone.py` script and the generated `_loop.wav` files to the phone's storage.
4. Update the IP address in `live_control_plane.py` to match your phone's local IP.

---

## 🚀 Deployment & Operation
The entire project is unified under a single terminal interface. Do not run individual scripts directly; use the master controller to ensure all modules inherit the same variables from `config.json`.

```bash
python adafdm_run_all.py
```

### Hardware Demonstration Modes (Pillar 3)
Selecting **Option 3** opens the hardware presentation menu:
*   **A. Demo 1 (Live Control Plane):** Launches the asynchronous tracking radar. Requires a 3-second stationary calibration period to lock the baseline frequency, after which physical walking triggers UDP state changes to the phone. Auto-saves timestamped spectrograms to `graphs/live_demo/`.
*   **B. Demo 2 (Static BER Validation):** Demodulates the physical acoustic recording, equalizes the channel, and compares the recovered bits against the `hitl_payload_ints.npy` ground-truth matrix to validate real-world BER.
*   **C. Utility (File Generation):** Synthesizes baseband symbols, upconverts to passband audio, injects the $4800\text{ Hz}$ beacon, and strips the sync headers to create seamless `.wav` loop files.

### Global Configuration (`config.json`)
Core parameters are managed centrally to prevent matrix dimension mismatches between Python and MATLAB.

```json
{
    "N": 256,
    "CP_LEN": 16,
    "SNR_DB": 20,
    "DOPPLER_MAX": 0.1
}
```

---

## 📂 Repository Structure
* **`adafdm_run_all.py`**: Master CLI dashboard and process manager.
* **`config.json`**: Central state machine.
* **`run_experiments.py`**: Core logic for Pillar 1 theoretical bounds.
* **`simulate_mission.m`**: Core logic for Pillar 2 MATLAB engine.
* **`live_control_plane.py`**: The live UDP microphone radar and decision engine.
* **`acoustic_tx_hitl.py`**: Automated physical waveform upconverter and stripper.
* **`live_tx_phone.py`**: Pydroid UI and threaded audio engine.
* **`hitl_payload_ints.npy`**: Shared mathematical ground-truth.
* **`modems/`**: Contains `afdm_modem.py` (DAFT) and `ofdm_modem.py` (FFT).
* **`graphs/`**: Auto-generated outputs (includes `.gitkeep` for directory structure preservation).

---

## 📊 Key Simulation Results
Tested over a 200-frame UAV mission profile (70% hover, 30% high-speed transit) over a doubly-dispersive acoustic channel:

* **Computational Efficiency:** Reduced total baseband processing time by 65.0% compared to an Always-AFDM baseline.
* **Link Reliability:** Yielded a 23x improvement in link reliability compared to an Always-OFDM baseline, preventing ICI-induced data loss during high-mobility bursts.
* **Hardware Validation:** Successfully demonstrated sub-second remote gearbox switching using physical acoustic Doppler shifts, proving the algorithm's viability for real-world SDR integration.