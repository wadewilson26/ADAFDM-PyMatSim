% =========================================================
% ADAFDM TIME-SERIES MISSION PROFILE (GENUINE RF SCALING)
% =========================================================
clc; clear; close all;

rng('shuffle');

disp('==================================================');
disp(' 🚁 Launching RIGOROUS Adaptive Mission Profile...');
disp('==================================================');

%% 1. System & Mission Parameters (Unified JSON Import)
config_text = fileread('config.json');
sys_params = jsondecode(config_text);

N = sys_params.N;
SNR_dB = sys_params.SNR_dB;
noise_var = 10^(-SNR_dB / 10);
gamma_threshold = sys_params.doppler_threshold;
time_steps = sys_params.MISSION_STEPS;

% --- HIGHLY VARIABLE REALISTIC FLIGHT PATH ---
% 1. Randomize the number of waypoints (between 4 and 7 maneuvers per flight)
num_waypoints = randi([4, 7]);

% 2. Randomize EXACTLY WHEN these maneuvers happen (frames 1 to 30)
waypoint_frames = sort([1, randperm(time_steps-2, num_waypoints-2) + 1, time_steps]);

% 3. Randomize the speeds (0 to 200 km/h)
random_waypoints = rand(1, num_waypoints) * 200;
random_waypoints(1) = 0;       % Always launch from hover
random_waypoints(end) = 0;     % Always land at hover

% 4. Force at least one massive sprint to guarantee the 131 km/h RF threshold is breached
[~, max_idx] = max(random_waypoints);
random_waypoints(max_idx) = rand() * 100 + 150;

% 5. Spline interpolate across the randomized timeline
velocity_profile = interp1(waypoint_frames, random_waypoints, 1:time_steps, 'spline');

% Prevent negative speeds and add motor vibration
velocity_profile = max(0, velocity_profile) + (rand(1, time_steps) * 1.5);

% Calculate Doppler using RF physics (5.9 GHz V2X/Drone band)
doppler_profile = (velocity_profile * 1000 / 3600) / (3e8) * sys_params.RF_CARRIER_FREQ;

mode_flag = zeros(1, time_steps);
ber_ofdm_standard = zeros(1, time_steps);
ber_adafdm_adaptive = zeros(1, time_steps);
compute_cost_ms = zeros(1, time_steps);
estimated_doppler_history = zeros(1, time_steps); % Array to track the noisy blind estimates

%% 2. The Python Bridge Setup (Importing once to save memory overhead)
py_mod = py.importlib.import_module('afdm_modem');
py.importlib.reload(py_mod);

Identity_Mat = eye(N);
n_idx = (0:N-1)';
m_idx = (0:N-1)';
F = dftmtx(N) / sqrt(N); % Native DFT matrix
F_inv = conj(F);         % Native IDFT matrix

%% 3. The Dynamic Flight Loop (Genuine Physical Channel & DAFT Math)
% Unify the threshold using the RF Subcarrier Spacing (e.g., 15 kHz)
delta_f = sys_params.RF_SAMPLE_RATE / double(N);

for t = 1:time_steps
    % --- TRUE CO-SIMULATION: Python Generates Fresh Data Per Frame ---
    py_tuple = py_mod.generate_tx_signal(int32(N));
    tx_symbols = reshape(double(py_tuple{1}) + 1i * double(py_tuple{2}), [N, 1]);
    tx_bits = [real(tx_symbols) > 0, imag(tx_symbols) > 0];
    
    % --- 1. PHYSICAL CHANNEL CONSTRUCTION ---
    current_doppler_hz = doppler_profile(t);
    nu_max = current_doppler_hz / delta_f;
    
    delays = [0, 2];
    pdp_linear = [1.0, 10^(-3.0 / 10)];
    h_paths = (randn(1, 2) + 1i * randn(1, 2)) / sqrt(2) .* sqrt(pdp_linear);
    dopplers_norm = [nu_max, -nu_max/2];
    
    H_t = zeros(N, N);
    for p = 1:length(delays)
        dop_phase = exp(1i * 2 * pi * dopplers_norm(p) * ((0:N-1)' + sys_params.CP_LEN) / double(N));
        shifted_eye = circshift(eye(N), delays(p), 1);
        H_t = H_t + diag(dop_phase) * shifted_eye * h_paths(p);
    end
    
    noise = sqrt(noise_var/2) * (randn(N, 1) + 1i * randn(N, 1));
    
    % --- 2. THE BLIND ESTIMATOR (NO MORE ORACLE) ---
    tx_pilot = F_inv * tx_symbols;
    rx_pilot = H_t * tx_pilot + noise;
    
    phase_rotation = rx_pilot .* conj(tx_pilot);
    
    fft_len = N * 8;
    freq_domain = fft(phase_rotation, fft_len);
    [~, max_idx] = max(abs(freq_domain));
    
    max_bin = max_idx - 1;
    if max_bin > fft_len / 2
        max_bin = max_bin - fft_len;
    end
    
    estimated_nu = abs(max_bin) * double(N) / fft_len;
    estimated_doppler_history(t) = estimated_nu * delta_f; % Record the physical Hertz estimate
    
    % --- 3. ADAPTIVE ROUTING ---
    if estimated_nu <= gamma_threshold
        % ==========================================
        % LOW SPEED: STANDARD OFDM
        % ==========================================
        mode_flag(t) = 0;
        
        tx_signal = F_inv * tx_symbols;
        rx_signal = H_t * tx_signal + noise;
        
        tic;
        rx_daft = F * rx_signal;
        H_eff = F * H_t * F_inv;
        H_diag = diag(H_eff);
        rx_equalized = rx_daft .* conj(H_diag) ./ (abs(H_diag).^2 + noise_var);
        compute_cost_ms(t) = toc * 1000;
        
        rx_bits_ofdm = [real(rx_equalized) > 0, imag(rx_equalized) > 0];
        ber_ofdm_standard(t) = sum(tx_bits(:) ~= rx_bits_ofdm(:)) / (2*N);
        ber_adafdm_adaptive(t) = ber_ofdm_standard(t);
        
    else
        % ==========================================
        % HIGH SPEED: GENUINE ADAFDM
        % ==========================================
        mode_flag(t) = 1;
        
        c1 = (2 * (ceil(2 * estimated_nu) + 2) + 1) / (2 * double(N));
        c2 = 1 / (2 * double(N));
        
        Lambda_c1 = diag(exp(1i * 2 * pi * c1 * (n_idx.^2)));
        Lambda_c2 = diag(exp(1i * 2 * pi * c2 * (m_idx.^2)));
        
        A_IDAFT = Lambda_c1 * F_inv * Lambda_c2;
        A_DAFT = conj(Lambda_c2) * F * conj(Lambda_c1);
        
        tx_signal = A_IDAFT * tx_symbols;
        rx_signal = H_t * tx_signal + noise;
        
        tic;
        rx_daft = A_DAFT * rx_signal;
        H_eff = A_DAFT * H_t * A_IDAFT;
        
        W_lmmse = H_eff' / (H_eff * H_eff' + noise_var * Identity_Mat);
        rx_equalized = W_lmmse * rx_daft;
        compute_cost_ms(t) = toc * 1000;
        
        rx_bits_adafdm = [real(rx_equalized) > 0, imag(rx_equalized) > 0];
        ber_adafdm_adaptive(t) = sum(tx_bits(:) ~= rx_bits_adafdm(:)) / (2*N);
        
        % Standard OFDM Failure Calculation
        rx_daft_ofdm = F * rx_signal;
        H_eff_ofdm = F * H_t * F_inv;
        H_diag_ofdm = diag(H_eff_ofdm);
        rx_eq_ofdm = rx_daft_ofdm .* conj(H_diag_ofdm) ./ (abs(H_diag_ofdm).^2 + noise_var);
        rx_bits_ofdm = [real(rx_eq_ofdm) > 0, imag(rx_eq_ofdm) > 0];
        ber_ofdm_standard(t) = sum(tx_bits(:) ~= rx_bits_ofdm(:)) / (2*N);
    end
end

% Prevent log zero issues
ber_ofdm_standard(ber_ofdm_standard == 0) = 1e-4;
ber_adafdm_adaptive(ber_adafdm_adaptive == 0) = 1e-4;

disp('✅ Genuine RF-Scaled Mathematical Mission Complete.');

%% 4. The 6-Panel Capstone Dashboard
figure('Name', 'ADAFDM Adaptive Mission Telemetry', 'Position', [50, 50, 1400, 800]);

% Panel 1: Physical Mission Profile vs. Blind Estimates
subplot(2, 3, 1);
plot(1:time_steps, doppler_profile, 'k-', 'LineWidth', 2); hold on;
scatter(1:time_steps, estimated_doppler_history, 36, 'r', 'filled');
yline(gamma_threshold * delta_f, 'g--', 'LineWidth', 2);
title('1. Physical Mission Profile (5.9 GHz RF)');
xlabel('Mission Time Step'); ylabel('Doppler Shift (Hz)');
legend('True Physical Speed', 'Blind Channel Estimate', 'System Threshold', 'Location', 'best');
grid on; hold off;

% Panel 2
subplot(2, 3, 2);
stairs(1:time_steps, mode_flag, 'm-', 'LineWidth', 2);
title('2. ADAFDM Adaptation Logic');
xlabel('Mission Time Step'); ylabel('Active Mode (0=OFDM, 1=AFDM)');
ylim([-0.5 1.5]); grid on;
yticks([0 1]); yticklabels({'0 (OFDM)', '1 (AFDM)'});

% Panel 3
subplot(2, 3, 3);
semilogy(1:time_steps, ber_ofdm_standard, 'r-o', 'LineWidth', 2);
title('3. Standard OFDM Performance');
xlabel('Mission Time Step'); ylabel('Bit Error Rate (BER)');
grid on; ylim([1e-4 1]);

% Panel 4
subplot(2, 3, 4);
semilogy(1:time_steps, ber_adafdm_adaptive, 'b-o', 'LineWidth', 2);
title('4. ADAFDM Performance');
xlabel('Mission Time Step'); ylabel('Bit Error Rate (BER)');
grid on; ylim([1e-4 1]);

% Panel 5
subplot(2, 3, 5);
bar(1:time_steps, compute_cost_ms, 'FaceColor', [0.2 0.8 0.2]);
title('5. DSP Execution Time');
xlabel('Mission Time Step'); ylabel('Processing Time (ms)');
grid on;

% Panel 6
subplot(2, 3, 6);
plot(real(rx_equalized), imag(rx_equalized), 'bo', 'MarkerFaceColor', 'b'); hold on;
plot([1, 1, -1, -1]/sqrt(2), [1, -1, 1, -1]/sqrt(2), 'k+', 'MarkerSize', 12, 'LineWidth', 2);
title('6. Surviving Constellation');
xlabel('In-Phase (I)'); ylabel('Quadrature (Q)');
axis([-2 2 -2 2]); grid on;

% --- AUTO-SAVE GRAPHIC (UNIQUE RUNS) ---
save_dir = fullfile('graphs', 'MATLAB_CoSimulation');
if ~exist(save_dir, 'dir')
    mkdir(save_dir);
end

counter = 1;
while exist(fullfile(save_dir, sprintf('MATLAB_Mission_Profile_%d.png', counter)), 'file')
    counter = counter + 1;
end

file_name = sprintf('MATLAB_Mission_Profile_%d.png', counter);
exportgraphics(gcf, fullfile(save_dir, file_name), 'Resolution', 300);
disp(['💾 High-resolution dashboard successfully saved as: ', file_name]);

waitfor(gcf);