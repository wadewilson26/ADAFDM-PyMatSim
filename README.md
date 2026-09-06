# Adaptive ADAFDM: A Computationally Efficient Hybrid Multicarrier Architecture

## Overview
This repository contains a complete, cross-platform Software-Defined Radio (SDR) simulation suite developed for advanced digital signal processing research. It models a closed-loop adaptive communication system designed for high-mobility environments, such as autonomous UAVs and high-speed vehicular networks.

The architecture dynamically toggles between standard **OFDM** (Orthogonal Frequency Division Multiplexing) and **AFDM** (Affine Frequency Division Multiplexing) to optimize the trade-off between link reliability under severe Doppler spread and baseband computational load. 

This suite features a unified state machine, cross-language Python-to-MATLAB bridging, and a physical Acoustic Hardware-in-the-Loop (HITL) radar for real-world environmental testing.

---

## The Problem & Proposed Solution
While OFDM is computationally lightweight ($\mathcal{O}(N \log N)$), it suffers catastrophic Inter-Carrier Interference (ICI) in doubly-dispersive channels caused by high-speed movement. AFDM utilizes discrete linear chirps ($\Lambda_{c1}, \Lambda_{c2}$) to achieve full delay-Doppler diversity, maintaining a robust link, but requires heavy $\mathcal{O}(N^3)$ matrix inversions for LMMSE equalization. Running AFDM continuously on embedded hardware is often computationally prohibitive.

**The Hybrid Gearbox:** This project implements an Adaptive ADAFDM Controller that acts as a physical layer "gearbox." 
* A custom FFT-based Doppler estimator evaluates the channel's mobility using a 1-symbol pilot sequence.
* A mathematically derived switching threshold ($\gamma_{doppler} = 0.0479$) routes low-mobility frames to the OFDM pipeline and reserves the heavy AFDM equalizer exclusively for high-mobility transit bursts.

---

## 🏗️ System Architecture: The Three Pillars

| Pillar | Environment | Description |
| :--- | :--- | :--- |
| **1. Theoretical Baseline** | Pure Python | Monte Carlo simulations deriving theoretical Bit Error Rate (BER) curves, threshold derivation, and baseband CPU execution benchmarks. |
| **2. Co-Simulation Dashboard** | Python $\rightarrow$ MATLAB | A high-fidelity physics engine. Python generates the logical data payload; MATLAB dynamically constructs the True DAFT Effective Channel ($H_{eff}$) and applies LMMSE equalization, rendering a live 6-panel telemetry dashboard. |
| **3. Acoustic HITL Radar** | Python + Air | Physical validation. Transmits a modulated acoustic waveform + 4.8 kHz radar beacon through computer speakers. The receiver uses a microphone to calculate real-world Doppler shifts from a walking subject to trigger adaptive algorithm switching. |

---

## ⚙️ Installation & Setup

### Prerequisites
1. **Python 3.8+** installed.
2. **MATLAB** (R2021a or newer recommended) installed and added to your system PATH.
3. A working microphone and speaker (for the Acoustic HITL module).

### Required Python Libraries
Open your terminal and install the required dependencies:
```bash
pip install numpy scipy matplotlib sounddevice
```

### MATLAB Engine Setup (For Pillar 2)
To allow Python to communicate with MATLAB seamlessly, ensure you have the MATLAB Engine API for Python installed.

1. Open your terminal/command prompt.
2. Navigate to your MATLAB installation folder, e.g., `cd "C:\Program Files\MATLAB\R2023a\extern\engines\python"`
3. Run: `python setup.py install`

---

## 🚀 How to Run the Simulation
The entire project is unified under a single terminal interface. Do not run the individual scripts directly; always use the master controller.

1. Clone the repository and navigate to the folder.
2. Run the master controller:

```bash
python adafdm_run_all.py
```

You will be greeted by the deployment menu:

```text
 ============================================================
  🚀 ADAFDM MASTER CONTROL DASHBOARD
 ============================================================
  1. [Pillar 1] Theoretical Baseline (Python BER & Mission)
  2. [Pillar 2] Adaptive Mission Co-Simulation (MATLAB Dashboard)
  3. [Pillar 3] Physical Acoustic HITL Radar (Audio/Airwaves)
  4. Exit
 ============================================================
```

### Modifying System Parameters
To change core variables like subcarrier count ($N$), Cyclic Prefix length, or signal-to-noise ratio, **do not edit the code**. Open `config.json` and change the parameters there. Both Python and MATLAB are hard-coded to read from this central state machine to prevent matrix dimension mismatches.

---

## 📂 Repository Structure
* `adafdm_run_all.py`: The master terminal interface.
* `config.json`: The central configuration state machine.
* `run_experiments.py` (Pillar 1): Orchestrates the theoretical bounds and threshold derivation.
* `simulate_mission.m` (Pillar 2): MATLAB engine executing genuine DAFT math and rendering the telemetry dashboard.
* `acoustic_tx_hitl.py` & `acoustic_rx_hitl_graphs.py` (Pillar 3): Generates passband audio files and runs the live microphone radar.
* `afdm_modem.py` / `ofdm_modem.py`: Modulation pipelines (IDAFT/CPP and IFFT/CP).
* `equalizers.py`: Matched LMMSE receivers and Effective Channel matrix construction.
* `estimators.py`: Zero-padded FFT frequency-domain estimator for extracting Doppler shifts.
* `graphs/`: Auto-generated high-resolution PNG outputs, perfectly sorted into subdirectories.
* `archive/`: Deprecated prototype scripts.

---

## Key Simulation Results
Tested over a 200-frame mission profile (70% hover, 30% high-speed transit) over a doubly-dispersive channel with AWGN:

* **Compute Savings:** Reduced total baseband processing time by 65.0% compared to an Always-AFDM baseline.
* **Link Reliability:** Maintained a robust overall BER, yielding a 23x improvement in link reliability compared to an Always-OFDM baseline.
* **Empirical Validation:** Demonstrated the real-world $\mathcal{O}(N^3)$ computational spike on local hardware using MATLAB's `tic`/`toc` benchmarking.

## Future Scope: Hardware Deployment
This cross-platform simulation serves as the algorithmic validation phase for physical deployment. Future work includes porting the core logic to embedded microcontrollers or FPGA hardware (such as the Sipeed Tang Primer 20K or Tang Nano 20K) to evaluate fixed-point quantization effects, continuous real-time execution limits, and multi-sensor autonomous drone integration.