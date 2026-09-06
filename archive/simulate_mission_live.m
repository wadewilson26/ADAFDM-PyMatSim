% =========================================================
% ADAFDM LIVE ANIMATION (Presentation Video)
% =========================================================
clc; clear; close all;

%% 1. Mission Parameters
N = 256;
SNR_dB = 25;
noise_var = 10^(-SNR_dB / 10);
time_steps = 60; % Extended to 60 frames for a smoother video
doppler_profile = linspace(0, 800, time_steps); % Pushing Doppler to extreme 800Hz
Identity_Mat = eye(N);

%% 2. Python Handshake
py_mod = py.importlib.import_module('afdm_modem');
py.importlib.reload(py_mod);
py_tuple = py_mod.generate_tx_signal(int32(N));
tx_symbols = reshape(double(py_tuple{1}) + 1i * double(py_tuple{2}), [N, 1]);
tx_bits = [real(tx_symbols) > 0, imag(tx_symbols) > 0];

%% 3. Setup the Live Video Canvas
fig = figure('Name', 'ADAFDM Live Mission Feed', 'Position', [50, 50, 1200, 600]);
ber_history = nan(1, time_steps);
mode_history = nan(1, time_steps);

%% 4. The Live Animation Loop
for t = 1:time_steps
    current_doppler = doppler_profile(t);
    severity = 1 + (current_doppler / 100);
    H_channel = (randn(N, N) + 1i * randn(N, N)) / sqrt(2*N) * severity;
    noise = sqrt(noise_var/2) * (randn(N, 1) + 1i * randn(N, 1));
    rx_signal = H_channel * tx_symbols + noise;
    
    % Adaptive Logic
    if current_doppler < 300 % 300Hz Threshold
        mode_history(t) = 0; % OFDM Mode
        W_ofdm = diag(diag(H_channel))' * inv(diag(diag(H_channel)) * diag(diag(H_channel))' + noise_var * Identity_Mat);
        rx_equalized = W_ofdm * rx_signal;
    else
        mode_history(t) = 1; % ADAFDM Mode
        W_lmmse = H_channel' * inv(H_channel * H_channel' + noise_var * Identity_Mat);
        rx_equalized = W_lmmse * rx_signal;
    end
    
    rx_bits = [real(rx_equalized) > 0, imag(rx_equalized) > 0];
    ber_history(t) = max(sum(tx_bits(:) ~= rx_bits(:)) / (2*N), 1e-4);
    
    % --- RENDER VIDEO FRAME ---
    % Panel 1: The Live Constellation
    subplot(1, 2, 1);
    plot(real(rx_equalized), imag(rx_equalized), 'bo', 'MarkerFaceColor', 'b'); hold on;
    plot([1, 1, -1, -1]/sqrt(2), [1, -1, 1, -1]/sqrt(2), 'k+', 'MarkerSize', 15, 'LineWidth', 3);
    title(sprintf('Live QPSK (Doppler: %.0f Hz)', current_doppler));
    axis([-2 2 -2 2]); grid on; hold off;
    
    % Panel 2: The BER Survival Line
    subplot(1, 2, 2);
    semilogy(1:time_steps, ber_history, 'r-', 'LineWidth', 3); hold on;
    semilogy(t, ber_history(t), 'ko', 'MarkerSize', 8, 'MarkerFaceColor', 'k');
    title('Real-Time Bit Error Rate');
    axis([1 time_steps 1e-4 1]); grid on; hold off;
    
    % Force MATLAB to draw the frame to the screen
    drawnow;
    pause(0.1); % Adjust this to make the video faster/slower
end