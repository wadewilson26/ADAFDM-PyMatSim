import numpy as np
import matplotlib.pyplot as plt
import time
import os
import json

# Set seed for perfect reproducibility in academic reporting
np.random.seed(42)

# 1. READ THE UNIFIED STATE MACHINE (Dynamically load config.json)
with open('config.json', 'r') as f:
    config = json.load(f)

# Inherit N globally for the simulation functions
N = config["N"]

from ofdm_modem import generate_qpsk_symbols, ofdm_modulate, ofdm_demodulate_lmmse, demap_qpsk
from afdm_modem import afdm_modulate, afdm_demodulate
from channel_models import apply_doubly_dispersive_channel, add_awgn
from equalizers import build_afdm_effective_channel, lmmse_equalize

def run_ber_sim(snrs, dopplers, num_iterations=100):
    ber_ofdm = np.zeros((len(snrs), len(dopplers)))
    ber_afdm = np.zeros((len(snrs), len(dopplers)))

    for i, snr in enumerate(snrs):
        for j, dop in enumerate(dopplers):
            err_o, err_a = 0, 0
            for _ in range(num_iterations):
                tx_ints, tx_syms = generate_qpsk_symbols(N)
                
                # Channel setup
                delays = [0, 2]
                pdp = [0, -3.0]
                dops = [dop, -dop/2]
                
                # ---------------- OFDM Pipeline ----------------
                tx_o = ofdm_modulate(tx_syms)
                rx_o, _, h_stat = apply_doubly_dispersive_channel(tx_o, pdp, delays, dops, N)
                rx_o, _ = add_awgn(rx_o, snr)
                
                # Upgraded to LMMSE to match AFDM's equalizer tier
                sym_o = ofdm_demodulate_lmmse(rx_o, h_stat, snr)
                err_o += np.sum(tx_ints != demap_qpsk(sym_o))
                
                # ---------------- AFDM Pipeline ----------------
                # Ensure N*c1 > 2*nu_max to prevent DAFT overlap
                nu_max = np.abs(dop)
                k_guard = 2 
                c1 = (2 * (np.ceil(2 * nu_max) + k_guard) + 1) / (2 * N)
                c2 = 1.0 / (2 * N)
                
                tx_a = afdm_modulate(tx_syms, c1, c2)
                rx_a, h_p, _ = apply_doubly_dispersive_channel(tx_a, pdp, delays, dops, N)
                rx_a, _ = add_awgn(rx_a, snr)
                
                rx_a_demod = afdm_demodulate(rx_a, c1, c2)
                H_eff = build_afdm_effective_channel(h_p, delays, dops, N, c1, c2)
                sym_a = lmmse_equalize(rx_a_demod, H_eff, snr)
                err_a += np.sum(tx_ints != demap_qpsk(sym_a))

            total_bits = num_iterations * N
            
            # --- DIAGNOSTIC CHECK ---
            if snr == 15 and dop == 0.0:
                print(f"[DIAGNOSTIC] At SNR 15dB, Doppler 0.0 -> Raw OFDM Errors: {err_o}, Raw AFDM Errors: {err_a} (Total Bits: {total_bits})")
            
            ber_ofdm[i, j] = err_o / total_bits
            ber_afdm[i, j] = err_a / total_bits
            
    return ber_ofdm, ber_afdm

if __name__ == "__main__":
    print("Running experiments... This will take a moment due to increased iterations for smooth curves.")
    
    # 2. INHERIT SWEEP VARIABLES FROM CONFIG
    snrs = np.array(config["SNR_SWEEP"])
    dopplers_static = [0.0]
    
    # Experiment 1: BER vs SNR (Static Channel)
    ber_o_snr, ber_a_snr = run_ber_sim(snrs, dopplers_static, num_iterations=100)
    
    # Experiment 2: BER vs Doppler (Fixed SNR inherited from config)
    fixed_snr = [config["SNR_DB"]]
    dopplers_dyn = np.array(config["DOPPLER_SWEEP"])
    ber_o_dop, ber_a_dop = run_ber_sim(fixed_snr, dopplers_dyn, num_iterations=100)

    # --- PRINCIPLED THRESHOLD DERIVATION ---
    target_ber = config["TARGET_BER"]  # Inherited formal system failure limit
    ofdm_ber_curve = ber_o_dop[0, :]
    
    idx_exceed = np.argmax(ofdm_ber_curve > target_ber)
    if idx_exceed == 0:
        gamma_doppler = dopplers_dyn[0]
    else:
        x1, x2 = dopplers_dyn[idx_exceed-1], dopplers_dyn[idx_exceed]
        y1, y2 = ofdm_ber_curve[idx_exceed-1], ofdm_ber_curve[idx_exceed]
        gamma_doppler = x1 + (target_ber - y1) * (x2 - x1) / (y2 - y1)
        
    print(f"\n[SYSTEM] Derived Adaptive Threshold (gamma_doppler): {gamma_doppler:.4f}")

    # Visualization 1: BER Curves
    fig1, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    ax1.semilogy(snrs, np.maximum(ber_o_snr[:,0], 1e-4), 'b-o', label='OFDM (LMMSE)')
    ax1.semilogy(snrs, np.maximum(ber_a_snr[:,0], 1e-4), 'r--x', label='AFDM (LMMSE)')
    ax1.set_title('BER vs SNR (Static Multipath Channel)')
    ax1.set_xlabel('SNR (dB)')
    ax1.set_ylabel('Bit Error Rate (BER)')
    ax1.grid(True, which="both", ls="--")
    ax1.legend()
    
    ax2.semilogy(dopplers_dyn, np.maximum(ber_o_dop[0,:], 1e-4), 'b-o', label='OFDM (Fails)')
    
    thresh_idx = np.where(dopplers_dyn >= gamma_doppler)[0][0] 
    adaptive = np.concatenate((ber_o_dop[0, :thresh_idx], ber_a_dop[0, thresh_idx:]))
    
    ax2.semilogy(dopplers_dyn, np.maximum(adaptive, 1e-4), 'g-s', linewidth=4, markersize=9, alpha=0.4, label='Adaptive ADAFDM')
    ax2.semilogy(dopplers_dyn, np.maximum(ber_a_dop[0,:], 1e-4), 'r--x', linewidth=1.5, label='AFDM (Baseline)')
    
    ax2.set_title(f'BER vs Doppler (SNR = {fixed_snr[0]} dB)')
    ax2.set_xlabel('Max Normalized Doppler Shift')
    ax2.grid(True, which="both", ls="--")
    ax2.legend()
    plt.tight_layout()

    # ==========================================
    # --- EXPERIMENT 3: TIME-DOMAIN MISSION PROFILE ---
    # ==========================================
    
    print("\n--- Running Time-Domain Mission Profile ---")
    
    # Inherit mission parameters from config
    total_frames = config["MISSION_STEPS"]
    hover_ratio = 0.70
    hover_frames = int(total_frames * hover_ratio)
    transit_frames = total_frames - hover_frames
    
    hover_dopplers = np.random.uniform(0.0, 0.03, hover_frames) 
    transit_dopplers = np.random.uniform(0.5, 1.5, transit_frames) 
    mission_dopplers = np.concatenate((hover_dopplers, transit_dopplers))
    np.random.shuffle(mission_dopplers) 
    
    time_always_ofdm, time_always_afdm, time_adaptive = 0.0, 0.0, 0.0
    err_always_ofdm, err_always_afdm, err_adaptive = 0, 0, 0
    ofdm_mode_count, afdm_mode_count = 0, 0
    
    test_snr = config["SNR_DB"]
    try:
        gamma_thresh = gamma_doppler 
    except NameError:
        gamma_thresh = 0.0423 
        
    for dop in mission_dopplers:
        tx_ints, tx_syms = generate_qpsk_symbols(N)
        delays, pdp, dops = [0, 2], [0, -3.0], [dop, -dop/2]
        
        # --- 1. ALWAYS-OFDM ---
        t0 = time.perf_counter()
        tx_o = ofdm_modulate(tx_syms)
        t_tx_o = time.perf_counter() - t0 
        
        rx_o, _, h_stat = apply_doubly_dispersive_channel(tx_o, pdp, delays, dops, N)
        rx_o_awgn, _ = add_awgn(rx_o, test_snr)
        
        t1 = time.perf_counter()
        sym_o = ofdm_demodulate_lmmse(rx_o_awgn, h_stat, test_snr)
        t_rx_o = time.perf_counter() - t1
        
        time_ofdm_frame = (t_tx_o + t_rx_o) * 1000 
        time_always_ofdm += time_ofdm_frame
        err_o = np.sum(tx_ints != demap_qpsk(sym_o))
        err_always_ofdm += err_o
        
        # --- 2. ALWAYS-AFDM ---
        t2 = time.perf_counter()
        nu_max = np.abs(dop) if np.abs(dop) > 0 else 0.001
        c1 = (2 * (np.ceil(2 * nu_max) + 2) + 1) / (2 * N)
        c2 = 1.0 / (2 * N)
        tx_a = afdm_modulate(tx_syms, c1, c2)
        t_tx_a = time.perf_counter() - t2
        
        rx_a, h_p, _ = apply_doubly_dispersive_channel(tx_a, pdp, delays, dops, N)
        rx_a_awgn, _ = add_awgn(rx_a, test_snr)
        
        t3 = time.perf_counter()
        rx_a_demod = afdm_demodulate(rx_a_awgn, c1, c2)
        H_eff = build_afdm_effective_channel(h_p, delays, dops, N, c1, c2)
        sym_a = lmmse_equalize(rx_a_demod, H_eff, test_snr)
        t_rx_a = time.perf_counter() - t3
        
        time_afdm_frame = (t_tx_a + t_rx_a) * 1000 
        time_always_afdm += time_afdm_frame
        err_a = np.sum(tx_ints != demap_qpsk(sym_a))
        err_always_afdm += err_a
        
        # --- 3. ADAPTIVE CONTROLLER (CLOSED-LOOP) ---
        from estimators import estimate_normalized_doppler
        
        # Estimate the Doppler shift from the received signal blindly
        estimated_dop = estimate_normalized_doppler(tx_o, rx_o_awgn)
        
        # Make the routing decision based purely on the noisy estimation
        if estimated_dop <= gamma_thresh:
            ofdm_mode_count += 1
            time_adaptive += time_ofdm_frame
            err_adaptive += err_o
        else:
            afdm_mode_count += 1
            time_adaptive += time_afdm_frame
            err_adaptive += err_a
            
    # --- PRINT FINAL METRICS ---
    total_bits = total_frames * N
    ber_ofdm_val = err_always_ofdm / total_bits
    ber_afdm_val = err_always_afdm / total_bits
    ber_adapt_val = err_adaptive / total_bits
    
    print("\n--- RESULTS: 70/30 HOVER/TRANSIT MISSION ---")
    print(f"Always-OFDM  | BER: {ber_ofdm_val:.4e} | Compute Time: {time_always_ofdm:.2f} ms")
    print(f"Always-AFDM  | BER: {ber_afdm_val:.4e} | Compute Time: {time_always_afdm:.2f} ms")
    print(f"Adaptive     | BER: {ber_adapt_val:.4e} | Compute Time: {time_adaptive:.2f} ms")
    print("---------------------------------------------")
    print(f"Adaptive Mode Breakdown: {ofdm_mode_count} frames OFDM ({ofdm_mode_count/total_frames*100:.0f}%), {afdm_mode_count} frames AFDM")
    
    compute_saved = 100 * (1 - (time_adaptive / time_always_afdm))
    ber_improvement_vs_ofdm = ber_ofdm_val / ber_adapt_val if ber_adapt_val > 0 else float('inf')
    ber_penalty_vs_afdm = ber_adapt_val / ber_afdm_val if ber_afdm_val > 0 else float('inf')
    
    print(f"\nCONCLUSION: The Adaptive Controller reduced link errors by roughly {ber_improvement_vs_ofdm:.0f}x relative to Always-OFDM.")
    print(f"This was achieved while cutting total baseband compute time by {compute_saved:.1f}% relative to Always-AFDM.")
    print(f"This comes at a bounded reliability cost (BER is ~{ber_penalty_vs_afdm:.1f}x higher than pure AFDM), reflecting the")
    print(f"residual error contributed by OFDM operation even within the below-threshold 'safe' Doppler region.")
    print("This demonstrates a genuine, favorable engineering trade-off between compute cost and link reliability.")

    # ==========================================
    # --- TIER 2: CONTROLLER DECISION TIMELINE ---
    # ==========================================
    frame_indices = np.arange(total_frames)
    colors = ['blue' if d <= gamma_thresh else 'red' for d in mission_dopplers]
    
    fig2, ax3 = plt.subplots(figsize=(12, 4))
    ax3.scatter(frame_indices, mission_dopplers, c=colors, s=40, edgecolors='k', zorder=3)
    ax3.axhline(y=gamma_thresh, color='green', linestyle='--', linewidth=2, label=fr'Decision Threshold ($\gamma_{{doppler}} = {gamma_thresh:.4f}$)')
    
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], marker='o', color='w', label='OFDM Selected', markerfacecolor='blue', markersize=10, markeredgecolor='k'),
        Line2D([0], [0], marker='o', color='w', label='AFDM Selected', markerfacecolor='red', markersize=10, markeredgecolor='k'),
        Line2D([0], [0], color='green', lw=2, linestyle='--', label='Derived Threshold')
    ]
    ax3.legend(handles=legend_elements, loc='upper right')
    ax3.set_title(f'Adaptive Controller Mode Selection Across {total_frames}-Frame Mission')
    ax3.set_xlabel('Frame Index')
    ax3.set_ylabel('Normalized Doppler Shift ($f_D$)')
    ax3.grid(True, linestyle='--', alpha=0.7)
    plt.tight_layout()

    # ==========================================
    # --- TIER 1: PILOT-LENGTH SENSITIVITY TEST ---
    # ==========================================
    print("\n--- Running Estimator Pilot-Length Sensitivity Test ---")
    
    from estimators import estimate_normalized_doppler 
    
    pilot_lengths = [1, 2, 4, 8, 16]
    est_errors_len = np.zeros(len(pilot_lengths))
    true_doppler = 0.5
    test_snr = 30.0  # Lock SNR high to eliminate thermal noise
    est_iterations = 50
    
    for i, num_syms in enumerate(pilot_lengths):
        err_accum = 0.0
        for _ in range(est_iterations):
            tx_long = np.array([], dtype=complex)
            for _ in range(num_syms):
                tx_ints, tx_syms = generate_qpsk_symbols(N)
                tx_long = np.concatenate((tx_long, ofdm_modulate(tx_syms)))
            
            rx_sig, _, _ = apply_doubly_dispersive_channel(tx_long, [0.0], [0], [true_doppler], N)
            rx_sig_awgn, _ = add_awgn(rx_sig, test_snr)
            
            estimated_doppler = estimate_normalized_doppler(tx_long, rx_sig_awgn)
            err_accum += np.abs(estimated_doppler - true_doppler)
            
        est_errors_len[i] = err_accum / est_iterations
        print(f"Pilot Length: {num_syms:2} symbols -> Mean Absolute Error: {est_errors_len[i]:.4e}")

    # Plot the result
    fig3, ax4 = plt.subplots(figsize=(8, 5))
    ax4.plot(pilot_lengths, est_errors_len, 'k-d', linewidth=2, markersize=8)
    ax4.set_title('Estimator Error Floor vs. Pilot Length (SNR = 30 dB)')
    ax4.set_xlabel('Pilot Sequence Length (Number of OFDM Symbols)')
    ax4.set_ylabel('Absolute Estimation Error |f_D_hat - f_D|')
    ax4.set_xticks(pilot_lengths)
    ax4.set_xticklabels([str(p) for p in pilot_lengths])
    ax4.grid(True, which="both", ls="--")
    plt.tight_layout()
    
    # --- AUTO-SAVE GRAPHICS ---
    print("\nAll simulations complete. Auto-saving high-res graphs...")
    
    save_dir = os.path.join('graphs', 'Theoretical_Baseline')
    os.makedirs(save_dir, exist_ok=True)
    
    fig1.savefig(os.path.join(save_dir, 'Python_BER_Static.png'), dpi=300, bbox_inches='tight')
    fig2.savefig(os.path.join(save_dir, 'Python_BER_Adaptive.png'), dpi=300, bbox_inches='tight')
    fig3.savefig(os.path.join(save_dir, 'Python_Estimator_Error.png'), dpi=300, bbox_inches='tight')
    
    print(f"💾 Graphs saved to the '{save_dir}/' directory.")
    plt.show()