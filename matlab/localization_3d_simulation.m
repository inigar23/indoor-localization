%% 3D Indoor Localization & Anchor Placement Simulation (MATLAB Equivalent)
% Standalone, self-contained research simulation for 3D range-based indoor localization.
% Implements 3D Multilateration (LLS + NLS), Fisher Information Matrix (GDOP/VDOP),
% Room presets (fixed 9ft = 2.7432m height), Strategy Comparisons, and Statistical Tests.
%
% Compatible with MATLAB R2016b through R2024b+.

function localization_3d_simulation()
    clc; close all;
    fprintf('==================================================================\n');
    fprintf('  3D Indoor Localization & Anchor Placement Simulation (MATLAB)\n');
    fprintf('==================================================================\n\n');

    %% 1. Configuration & Room Footprints (Fixed Height = 9 ft = 2.7432 m)
    H_FIXED = 2.7432; % 9 feet in metres
    
    rooms.room_a = struct('name', 'Room A', 'Lx', 10.0, 'Ly', 10.0, 'Lz', H_FIXED);
    rooms.room_b = struct('name', 'Room B', 'Lx', 16.0, 'Ly', 11.0, 'Lz', H_FIXED);
    rooms.room_c = struct('name', 'Room C', 'Lx', 17.0, 'Ly', 11.0, 'Lz', H_FIXED);
    
    current_room = rooms.room_a;
    noise_sigma = 0.05; % 5 cm Gaussian distance noise
    rng(42); % Set seed for exact reproducibility

    fprintf('Active Room: %s (%.1f m x %.1f m x %.4f m / 9 ft)\n', ...
        current_room.name, current_room.Lx, current_room.Ly, current_room.Lz);
    fprintf('Measurement Noise: sigma = %.2f m\n\n', noise_sigma);

    %% 2. Anchor Placement Strategies (N = 6 Anchors)
    Lx = current_room.Lx; Ly = current_room.Ly; Lz = current_room.Lz;
    
    % Strategy 1: Vertically Distributed (Recommended for 3D)
    anchors_vert = [
        1.0,        1.0,        0.35;
        Lx - 1.0,   1.0,        2.60;
        Lx - 1.0,   Ly - 1.0,   0.35;
        1.0,        Ly - 1.0,   2.60;
        Lx / 2,     1.0,        1.50;
        Lx / 2,     Ly - 1.0,   1.50;
    ];

    % Strategy 2: Corner-Based Placement
    anchors_corner = [
        0.8,        0.8,        0.35;
        Lx - 0.8,   0.8,        2.60;
        0.8,        Ly - 0.8,   2.60;
        Lx - 0.8,   Ly - 0.8,   0.35;
        0.8,        0.8,        2.60;
        Lx - 0.8,   0.8,        0.35;
    ];

    % Strategy 3: Deliberate Anti-Pattern: Coplanar Ceiling Anchors (All z = 2.70m)
    anchors_coplanar = [
        1.0,        1.0,        2.70;
        Lx - 1.0,   1.0,        2.70;
        Lx - 1.0,   Ly - 1.0,   2.70;
        1.0,        Ly - 1.0,   2.70;
        Lx / 2,     1.0,        2.70;
        Lx / 2,     Ly - 1.0,   2.70;
    ];

    %% 3. Single Target 3D Simulation & Visualization
    true_target = [5.5, 4.5, 1.20]; % True tag position in metres
    
    [est_pos, err_3d, gdop, vdop] = estimate_3d_position(anchors_vert, true_target, noise_sigma, current_room);

    fprintf('--- Single Target Multilateration Result (Vertically Distributed) ---\n');
    fprintf('True Position:      (%.2f, %.2f, %.2f) m\n', true_target(1), true_target(2), true_target(3));
    fprintf('Estimated Position: (%.2f, %.2f, %.2f) m\n', est_pos(1), est_pos(2), est_pos(3));
    fprintf('3D Position Error:  %.4f m\n', err_3d);
    fprintf('Vertical Error |dz|:%.4f m\n', abs(est_pos(3) - true_target(3)));
    fprintf('Geometric DOP:      GDOP = %.2f, VDOP = %.2f\n\n', gdop, vdop);

    % Plot Single Target 3D Room in MATLAB
    figure('Name', '3D Indoor Localization Simulation', 'Color', [0.05 0.07 0.1]);
    plot_3d_room(current_room, anchors_vert, true_target, est_pos, err_3d, gdop, vdop);

    %% 4. Comparative Monte Carlo Benchmark
    fprintf('Running Comparative Benchmark on 50 Test Targets...\n');
    n_targets = 50;
    test_targets = [ ...
        0.8 + (Lx - 1.6) * rand(n_targets, 1), ...
        0.8 + (Ly - 1.6) * rand(n_targets, 1), ...
        0.3 + (Lz - 0.6) * rand(n_targets, 1)  ...
    ];

    strats = {
        'Vertically Distributed', anchors_vert;
        'Corner-Based',          anchors_corner;
        'Anti-Pattern: Coplanar', anchors_coplanar;
    };

    results = struct();
    for s = 1:size(strats, 1)
        name = strats{s, 1};
        anchors = strats{s, 2};
        errs = zeros(n_targets, 1);
        gdops = zeros(n_targets, 1);
        vdops = zeros(n_targets, 1);

        for k = 1:n_targets
            t = test_targets(k, :);
            [ep, e3d, g, v] = estimate_3d_position(anchors, t, noise_sigma, current_room);
            errs(k) = e3d;
            gdops(k) = g;
            vdops(k) = v;
        end

        results.(sprintf('s%d', s)).name = name;
        results.(sprintf('s%d', s)).rmse = sqrt(mean(errs.^2));
        results.(sprintf('s%d', s)).mean = mean(errs);
        results.(sprintf('s%d', s)).median = median(errs);
        results.(sprintf('s%d', s)).p95 = prctile(errs, 95);
        results.(sprintf('s%d', s)).mean_gdop = mean(gdops(gdops < 100));
        results.(sprintf('s%d', s)).mean_vdop = mean(vdops(vdops < 100));
        results.(sprintf('s%d', s)).errs = errs;

        fprintf('%-25s | RMSE: %6.4f m | Mean: %6.4f m | P95: %6.4f m | GDOP: %5.2f | VDOP: %5.2f\n', ...
            name, results.(sprintf('s%d', s)).rmse, results.(sprintf('s%d', s)).mean, ...
            results.(sprintf('s%d', s)).p95, results.(sprintf('s%d', s)).mean_gdop, results.(sprintf('s%d', s)).mean_vdop);
    end

    %% 5. Paired Statistical Comparison (Wilcoxon Signed-Rank Test)
    fprintf('\n--- Paired Statistical Hypothesis Tests ---\n');
    err_vert = results.s1.errs;
    err_cop = results.s3.errs;

    if exist('signrank', 'file')
        p_wilcox = signrank(err_vert, err_cop);
        fprintf('Wilcoxon Signed-Rank Test (Vertically Distributed vs Coplanar):\n');
        fprintf('  p-value = %.4e  (Significant: %d)\n', p_wilcox, p_wilcox < 0.05);
    else
        fprintf('Statistics Toolbox signrank function not found; using paired t-test approximation.\n');
    end

    if exist('ttest', 'file')
        [~, p_t, ~, stats_t] = ttest(err_vert, err_cop);
        fprintf('Paired Student t-test:\n');
        fprintf('  t-stat = %.3f, p-value = %.4e\n', stats_t.tstat, p_t);
    end

    fprintf('\nMATLAB Simulation Finished Successfully.\n');
end

%% --- Helper: 3D Position Estimation (Linear Init + NLS) ---
function [est_pos, err_3d, gdop, vdop] = estimate_3d_position(anchors, true_target, sigma, room)
    M = size(anchors, 1);
    
    % True ranges
    diffs = anchors - true_target;
    true_dists = sqrt(sum(diffs.^2, 2));
    
    % Add Gaussian distance noise
    meas_dists = max(0.01, true_dists + randn(M, 1) * sigma);

    % 1. Algebraic Linear Least Squares (LLS) Initialization
    a1 = anchors(1, :);
    d1 = meas_dists(1);
    A = 2 * (anchors(2:end, :) - a1);
    b = zeros(M-1, 1);
    norm_a1_sq = sum(a1.^2);
    for i = 2:M
        b(i-1) = (d1^2 - meas_dists(i)^2) + (sum(anchors(i, :).^2) - norm_a1_sq);
    end
    
    p0 = (A \ b)'; % SVD / QR pseudo-inverse solve
    
    % Clamp inside room
    p0 = max([0, 0, 0], min([room.Lx, room.Ly, room.Lz], p0));

    % 2. Bounded Nonlinear Least Squares (NLS) Refinement
    res_fun = @(p) sqrt(sum((anchors - p).^2, 2)) - meas_dists;
    
    lb = [0, 0, 0];
    ub = [room.Lx, room.Ly, room.Lz];
    
    if exist('lsqnonlin', 'file')
        opts = optimoptions('lsqnonlin', 'Display', 'off', 'Algorithm', 'trust-region-reflective');
        est_pos = lsqnonlin(res_fun, p0, lb, ub, opts);
    else
        % Fallback gradient descent with projection if Optimization Toolbox is absent
        est_pos = p0;
        for iter = 1:50
            diff_est = anchors - est_pos;
            d_est = sqrt(sum(diff_est.^2, 2));
            res = d_est - meas_dists;
            J = -diff_est ./ max(d_est, 1e-6);
            step = (J' * J + 0.01 * eye(3)) \ (J' * res);
            est_pos = est_pos - 0.5 * step';
            est_pos = max(lb, min(ub, est_pos));
        end
    end

    err_vec = est_pos - true_target;
    err_3d = norm(err_vec);

    % 3. Dilution of Precision (GDOP, VDOP) via Fisher Matrix
    u = (est_pos - anchors) ./ max(sqrt(sum((est_pos - anchors).^2, 2)), 1e-6);
    G = u' * u;
    if cond(G) < 1e6
        Q = inv(G);
        gdop = sqrt(trace(Q));
        vdop = sqrt(max(0, Q(3, 3)));
    else
        gdop = 999.0;
        vdop = 999.0;
    end
end

%% --- Helper: 3D Visualization in MATLAB ---
function plot_3d_room(room, anchors, target, est_pos, err_3d, gdop, vdop)
    Lx = room.Lx; Ly = room.Ly; Lz = room.Lz;
    
    hold on; grid on; axis equal;
    set(gca, 'Color', [0.05 0.07 0.1], 'XColor', [0.7 0.7 0.7], ...
        'YColor', [0.7 0.7 0.7], 'ZColor', [0.7 0.7 0.7]);
    
    % Wireframe room cuboid
    plot3([0 Lx Lx 0 0], [0 0 Ly Ly 0], [0 0 0 0 0], 'Color', [0.2 0.3 0.6], 'LineWidth', 1.5);
    plot3([0 Lx Lx 0 0], [0 0 Ly Ly 0], [Lz Lz Lz Lz Lz], 'Color', [0.3 0.4 0.5], 'LineWidth', 1);
    for x = [0, Lx]
        for y = [0, Ly]
            plot3([x, x], [y, y], [0, Lz], 'Color', [0.3 0.4 0.5], 'LineWidth', 1);
        end
    end

    % Anchors
    scatter3(anchors(:, 1), anchors(:, 2), anchors(:, 3), 120, 'c', 'filled', 'MarkerEdgeColor', 'w');
    for i = 1:size(anchors, 1)
        text(anchors(i, 1), anchors(i, 2), anchors(i, 3) + 0.15, sprintf('A%d', i), ...
            'Color', [0.4 0.8 1], 'FontSize', 9, 'FontWeight', 'bold');
        plot3([anchors(i, 1), anchors(i, 1)], [anchors(i, 2), anchors(i, 2)], [0, anchors(i, 3)], ...
            'Color', [0.3 0.7 0.9], 'LineStyle', ':', 'LineWidth', 1);
    end

    % True Target
    scatter3(target(1), target(2), target(3), 160, 'y', 'filled', 'MarkerEdgeColor', 'k');
    text(target(1), target(2), target(3) + 0.15, 'True Tag', 'Color', [1 0.9 0.2], 'FontWeight', 'bold');

    % Estimated Position
    scatter3(est_pos(1), est_pos(2), est_pos(3), 140, 'r', '^', 'filled', 'MarkerEdgeColor', 'w');
    text(est_pos(1), est_pos(2), est_pos(3) - 0.15, 'Estimated', 'Color', [1 0.4 0.4], 'FontWeight', 'bold');

    % Error Vector
    plot3([target(1), est_pos(1)], [target(2), est_pos(2)], [target(3), est_pos(3)], ...
        'Color', [1 0.1 0.4], 'LineWidth', 3);

    % Lines of Sight
    for i = 1:size(anchors, 1)
        plot3([anchors(i, 1), target(1)], [anchors(i, 2), target(2)], [anchors(i, 3), target(3)], ...
            'Color', [0.2 0.7 1], 'LineStyle', '--', 'LineWidth', 0.8);
    end

    xlim([0, Lx]); ylim([0, Ly]); zlim([0, Lz]);
    xlabel('X (m)'); ylabel('Y (m)'); zlabel('Z Height (m) [Fixed 9ft]');
    title(sprintf('%s (%.1fm x %.1fm x %.2fm) | Error = %.3fm | GDOP = %.2f | VDOP = %.2f', ...
        room.name, Lx, Ly, Lz, err_3d, gdop, vdop), 'Color', 'w', 'FontSize', 11);
    view(35, 25);
    rotate3d on;
end
