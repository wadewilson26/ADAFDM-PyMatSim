% verify_adafdm_full.m
% Comprehensive MATLAB Verification using Native Noise and Error Libraries

% 1. Initialize Python Bridge
disp('1. Initializing Python Bridge...');
py_path = py.sys.path;
if count(py_path, pwd) == 0
    insert(py_path, int32(0), pwd);
end
py.importlib.import_module('afdm_modem');
py.importlib.import_module('ofdm_modem');

% 2. System Parameters
N = int32(256);
c1 = 3.0 / (2 * double(N));
c2 = 1.0 / (2 * double(N));
snr_db_range = 0:5:30;
num_iterations = 50; % Increase this to 1000 for your final report!

% 3. Generate the Baseline Transmission
disp('2. Generating Baseband Signals...');
py_out = py.ofdm_modem.generate_qpsk_symbols(N);
tx_ints_py = py_out{1};
tx_symbols_py = py_out{2};
tx_signal_py = py.afdm_modem.afdm_modulate(tx_symbols_py, c1, c2);

% Convert to native MATLAB arrays
tx_signal_matlab = double(tx_signal_py);
ground_truth_bits = double(tx_ints_py);

% ==========================================
% FIGURE 1: Power Spectral Density (PSD)
% ==========================================
disp('3. Plotting Power Spectral Density...');
figure;
% Using MATLAB's native pwelch function to check for spectral leakage
[pxx, f] = pwelch(tx_signal_matlab, 128, 64, 256, 1000, 'centered');
plot(f, 10*log10(pxx), 'b', 'LineWidth', 1.5);
title('Power Spectral Density of AFDM Signal (MATLAB pwelch)');
xlabel('Frequency (Hz)');
ylabel('Power/Frequency (dB/Hz)');
grid on;

% ==========================================
% FIGURE 2: Constellation Diagram (15 dB SNR)
% ==========================================
disp('4. Plotting Constellation Diagram...');
% Using MATLAB's native AWGN library to blast the signal with noise
noisy_signal_15db = awgn(tx_signal_matlab, 15, 'measured');

figure;
scatter(real(noisy_signal_15db), imag(noisy_signal_15db), 15, 'r', 'filled', 'MarkerFaceAlpha', 0.5);
hold on;
% Overlay the clean, perfect Python symbols
scatter(real(double(tx_symbols_py)), imag(double(tx_symbols_py)), 50, 'k', 'x', 'LineWidth', 2);
title('AFDM Constellation Diagram in MATLAB AWGN (15 dB)');
xlabel('In-Phase');
ylabel('Quadrature');
legend('MATLAB Noisy Reception', 'Python Ideal Transmission');
grid on;
axis square;

% ==========================================
% FIGURE 3: Monte Carlo BER Curve
% ==========================================
disp('5. Beginning Monte Carlo BER Simulation...');
ber_results = zeros(length(snr_db_range), 1);

for i = 1:length(snr_db_range)
    current_snr = snr_db_range(i);
    total_errors = 0;
    total_bits = 0;
    
    for iter = 1:num_iterations
        % a. Python generates random data
        py_iter_out = py.ofdm_modem.generate_qpsk_symbols(N);
        iter_ints = double(py_iter_out{1});
        iter_syms = py_iter_out{2};
        
        % b. Python modulates
        tx_sig = double(py.afdm_modem.afdm_modulate(iter_syms, c1, c2));
        
        % c. MATLAB applies native AWGN
        rx_sig_noisy = awgn(tx_sig, current_snr, 'measured');
        
        % d. Python demodulates (assuming standard AWGN receiver math for baseline)
        % Note: We use basic demodulation here to prove baseline constellation recovery
        rx_sig_noisy_flat = py.numpy.array(rx_sig_noisy).flatten();
rx_syms_py = py.afdm_modem.afdm_demodulate(rx_sig_noisy_flat, c1, c2);
        
        % e. Map symbols back to integers in MATLAB
        rx_syms = double(rx_syms_py);
        rx_ints = zeros(1, length(rx_syms));
        for k = 1:length(rx_syms)
            % Simple Minimum Distance QPSK Demapper in MATLAB
            distances = abs(rx_syms(k) - [1+1i, -1+1i, -1-1i, 1-1i]/sqrt(2));
            [~, min_idx] = min(distances);
            rx_ints(k) = min_idx - 1;
        end
        
        % f. MATLAB native error calculation
        [num_err, ~] = biterr(iter_ints, rx_ints);
        total_errors = total_errors + num_err;
        total_bits = total_bits + length(iter_ints) * 2; % 2 bits per QPSK symbol
    end
    
    ber_results(i) = total_errors / total_bits;
    fprintf('SNR: %d dB | Completed %d Iterations | BER: %.5f\n', current_snr, num_iterations, ber_results(i));
end

figure;
semilogy(snr_db_range, ber_results, 'b-o', 'LineWidth', 2, 'MarkerSize', 8, 'MarkerFaceColor', 'b');
title(sprintf('Cross-Platform Validation: Python Engine vs MATLAB AWGN (%d Iterations)', num_iterations));
xlabel('Signal-to-Noise Ratio (dB)');
ylabel('Bit Error Rate (BER)');
grid on;
set(gca, 'YScale', 'log');
ylim([1e-5 1]);

disp('✅ Complete MATLAB Verification Suite Finished!');