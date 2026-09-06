% =========================================================
% ADAFDM MASTER CONTROLLER (Pillar 2: Mathematical Defense)
% =========================================================
clc; clear; close all;

disp('==================================================');
disp(' 🚀 Booting ADAFDM Native MATLAB Engine');
disp('==================================================');

%% 1. System Parameters
N = 256;                % Number of subcarriers
SNR_dB = 20;            % Signal-to-Noise Ratio for Constellation
noise_variance = 10^(-SNR_dB / 10);

%% 2. Python Bridge: Fetching the TRUE Payload via Tuple
disp('--> Initializing Python Handshake...');
try
    py_mod = py.importlib.import_module('afdm_modem');
    py.importlib.reload(py_mod);
    
    py_tuple = py_mod.generate_tx_signal(int32(N));
    
    real_part = double(py_tuple{1});
    imag_part = double(py_tuple{2});
    
    tx_symbols = reshape(real_part + 1i * imag_part, [N, 1]);
    
    disp('✅ Python Handshake Successful: TRUE Payload Imported.');
catch ME
    disp('⚠️ ERROR: Could not bridge to Python.');
    rethrow(ME);
end

%% 3. The Dynamic Channel Simulation
disp('--> Applying Doubly-Dispersive Channel Physics...');
H_channel = (randn(N, N) + 1i * randn(N, N)) / sqrt(2*N);

noise = sqrt(noise_variance/2) * (randn(N, 1) + 1i * randn(N, 1));
rx_signal = H_channel * tx_symbols + noise;

%% 4. Native LMMSE Equalization (The Mathematical Fix)
disp('--> Triggering O(N^3) Matrix Inversion (High Mobility)...');
Identity_Mat = eye(N);
W_lmmse = H_channel' * inv(H_channel * H_channel' + noise_variance * Identity_Mat);

rx_equalized = W_lmmse * rx_signal;
disp('✅ LMMSE Equalization Complete.');

%% 5. BER Waterfall Simulation (The Ultimate Proof)
disp('--> Running Bit Error Rate (BER) Sweep...');
snr_range = 0:5:30;
ber_lmmse = zeros(size(snr_range));

% Extract true bits from QPSK (+1/-1 logic)
tx_bits = [real(tx_symbols) > 0, imag(tx_symbols) > 0];

for i = 1:length(snr_range)
    nv_sweep = 10^(-snr_range(i)/10);
    noise_sweep = sqrt(nv_sweep/2) * (randn(N, 1) + 1i * randn(N, 1));
    rx_sweep = H_channel * tx_symbols + noise_sweep;
    
    W_sweep = H_channel' * inv(H_channel * H_channel' + nv_sweep * Identity_Mat);
    eq_sweep = W_sweep * rx_sweep;
    
    % Demodulate recovered bits
    rx_bits = [real(eq_sweep) > 0, imag(eq_sweep) > 0];
    
    % Calculate error percentage
    ber_lmmse(i) = sum(tx_bits(:) ~= rx_bits(:)) / (2*N);
end
% Prevent log of zero for plotting
ber_lmmse(ber_lmmse == 0) = 1e-5;

%% 6. Professional 6-Panel Dashboard Output
figure('Name', 'ADAFDM LMMSE Validation', 'Position', [50, 50, 1400, 800]);

% Subplot 1: Channel Matrix
subplot(2, 3, 1);
imagesc(abs(H_channel)); colormap('parula'); colorbar;
title('1. Doubly-Dispersive Channel (H)');
xlabel('TX Subcarriers'); ylabel('RX Subcarriers');

% Subplot 2: Equalizer Matrix
subplot(2, 3, 2);
imagesc(abs(W_lmmse)); colormap('parula'); colorbar;
title('2. LMMSE Equalizer Matrix (W)');
xlabel('RX Subcarriers'); ylabel('Est. Subcarriers');

% Subplot 3: Delay-Doppler Spreading Function
subplot(2, 3, 3);
Spreading_Function = fftshift(fft2(H_channel));
mesh(abs(Spreading_Function)); colormap(gca, 'jet');
title('3. Delay-Doppler Spreading Profile');
xlabel('Doppler Shift'); ylabel('Multipath Delay'); zlabel('Magnitude');

% Subplot 4: Destroyed Constellation
subplot(2, 3, 4);
plot(real(rx_signal), imag(rx_signal), 'ro', 'MarkerFaceColor', 'r');
grid on; hold on; axis([-3 3 -3 3]);
title('4. Received QPSK (Destroyed)');
xlabel('In-Phase'); ylabel('Quadrature'); yline(0, 'k--'); xline(0, 'k--');

% Subplot 5: Recovered Constellation
subplot(2, 3, 5);
plot(real(rx_equalized), imag(rx_equalized), 'bo', 'MarkerFaceColor', 'b');
grid on; hold on;
plot([1, 1, -1, -1]/sqrt(2), [1, -1, 1, -1]/sqrt(2), 'k+', 'MarkerSize', 12, 'LineWidth', 2);
axis([-2 2 -2 2]);
title(sprintf('5. Recovered QPSK (SNR: %d dB)', SNR_dB));
xlabel('In-Phase'); ylabel('Quadrature'); yline(0, 'k--'); xline(0, 'k--');

% Subplot 6: Bit Error Rate (BER) Curve
subplot(2, 3, 6);
semilogy(snr_range, ber_lmmse, 'b-o', 'LineWidth', 2, 'MarkerFaceColor', 'b');
grid on; hold on;
title('6. BER Performance vs. SNR');
xlabel('Signal-to-Noise Ratio (dB)'); ylabel('Bit Error Rate (BER)');
ylim([1e-5 1]);
yline(1e-5, 'r--', 'Zero Errors Detected', 'LabelHorizontalAlignment', 'left');

disp('==================================================');
disp(' 🎉 Simulation Complete. Close the figure to return.');
disp('==================================================');

waitfor(gcf);