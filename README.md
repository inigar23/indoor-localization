# 3D Indoor Localization & Anchor Placement Simulation Laboratory

A complete, research-grade 3D indoor localization simulation and mathematical optimization platform built from scratch.

This system investigates how anchor-node spatial arrangements affect 3D range-based indoor localization accuracy (e.g. Ultra-Wideband / UWB Time-of-Flight / Two-Way Ranging), with rigorous mathematical foundations, non-linear optimization, statistical hypothesis testing, and an interactive 3D WebGL dashboard.

---

## 1. Quick Start

### Prerequisites
- Python 3.10+
- Installed packages: `numpy`, `scipy`, `matplotlib`, `pytest`, `fastapi`, `uvicorn`

### Launch the Simulation Platform
From the project directory:
```powershell
python run.py
```
Then open your browser at:
```
http://127.0.0.1:8000
```

### Run Automated Test Suite
```powershell
$env:PYTHONPATH="C:\Users\Ragini V S\.gemini\antigravity\scratch\indoor-3d-localization"
python -m pytest tests -v
```
All 25 unit and integration tests verify geometry boundaries, noise-free exact reconstruction, the coplanar ceiling VDOP collapse, optimization bounds, statistical tests, and reproducibility.

---

## 2. Room Footprints & Fixed Ceiling Height

The simulation implements three research room presets with true 3D volumetric boundaries $[0, L_x] \times [0, L_y] \times [0, L_z]$.

| Preset | Name | Length ($L_x$) | Width ($L_y$) | Height ($L_z$) | Volume | Floor Area |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Room A** | Square Office / Lab | $10.0\text{ m}$ | $10.0\text{ m}$ | **$9.0\text{ ft} = 2.7432\text{ m}$** | $274.32\text{ m}^3$ | $100.0\text{ m}^2$ |
| **Room B** | Rectangular Hall | $16.0\text{ m}$ | $11.0\text{ m}$ | **$9.0\text{ ft} = 2.7432\text{ m}$** | $482.80\text{ m}^3$ | $176.0\text{ m}^2$ |
| **Room C** | Elongated Warehouse | $17.0\text{ m}$ | $11.0\text{ m}$ | **$9.0\text{ ft} = 2.7432\text{ m}$** | $512.98\text{ m}^3$ | $187.0\text{ m}^2$ |

**Fixed Height Standard:** Height is strictly fixed at $9\text{ ft} = 2.7432\text{ m}$ across all presets. All internal calculations use metres.

---

## 3. Mathematical Foundations

### 3.1. Genuine 3D Range-Based Localization
Each anchor node $i \in \{1, \dots, M\}$ is situated at $\mathbf{a}_i = [x_i, y_i, z_i]^T$, and the target tag is at unknown position $\mathbf{p} = [x, y, z]^T$.
The true Euclidean range is:
$$d_i^* = \|\mathbf{p} - \mathbf{a}_i\|_2 = \sqrt{(x - x_i)^2 + (y - y_i)^2 + (z - z_i)^2}$$

Measured distance with Gaussian ranging noise:
$$d_i = \max\left(0.01, d_i^* + \epsilon_i\right), \quad \epsilon_i \sim \mathcal{N}(0, \sigma^2)$$

### 3.2. Why At Least 4 Anchors Are Needed
- **1 Anchor:** Constrains position to a sphere in $\mathbb{R}^3$ (2 degrees of freedom remain).
- **2 Anchors:** Intersection of two spheres forms a circle in 3D (1 degree of freedom remains).
- **3 Anchors:** Intersection of three spheres yields at most two discrete points (one on each side of the plane defined by the three anchors).
- **4 Anchors (Non-Coplanar):** The fourth sphere intersects only one of the two candidate points, resolving the binary ambiguity and uniquely determining $\mathbf{p} \in \mathbb{R}^3$.

### 3.3. Position Estimator (NLS with Linear Initialization)
The target position is estimated by minimizing the sum of squared distance residuals subject to room boundary constraints:
$$\min_{\mathbf{p} \in [0, L_x] \times [0, L_y] \times [0, L_z]} \sum_{i=1}^M \left( \|\mathbf{p} - \mathbf{a}_i\|_2 - d_i \right)^2$$

1. **Linear Algebraic Initialization (LLS):**
   Squaring and subtracting the first anchor's equation cancels the non-linear quadratic terms $\|\mathbf{p}\|^2$:
   $$2(\mathbf{a}_i - \mathbf{a}_1)^T \mathbf{p} = (d_1^2 - d_i^2) + (\|\mathbf{a}_i\|^2 - \|\mathbf{a}_1\|^2), \quad i = 2, \dots, M$$
   Solved via SVD pseudo-inverse: $\mathbf{p}_0 = \mathbf{A}^+ \mathbf{b}$.
2. **Trust Region Reflective (TRF) Refinement:**
   Starting from $\mathbf{p}_0$, `scipy.optimize.least_squares` performs non-linear least-squares refinement while enforcing physical boundary box constraints $[0, L_x] \times [0, L_y] \times [0, L_z]$.

### 3.4. Geometric Dilution of Precision (GDOP) & Cramer-Rao Lower Bound
Linearizing distance equations around $\mathbf{p}$ yields unit line-of-sight direction vectors $\mathbf{u}_i = \frac{\mathbf{p} - \mathbf{a}_i}{\|\mathbf{p} - \mathbf{a}_i\|}$, forming geometry matrix $\mathbf{H} \in \mathbb{R}^{M \times 3}$:
$$\mathbf{H} = \begin{bmatrix} \mathbf{u}_1^T \\ \vdots \\ \mathbf{u}_M^T \end{bmatrix}, \quad \mathbf{G} = \mathbf{H}^T \mathbf{H} \in \mathbb{R}^{3 \times 3}$$

The Fisher Information Matrix is $\mathbf{F} = \frac{1}{\sigma^2} \mathbf{G}$. The covariance matrix of the unbiased estimator is bounded by the Cramer-Rao Lower Bound (CRLB):
$$\operatorname{Cov}(\hat{\mathbf{p}}) \ge \sigma^2 \mathbf{Q}, \quad \text{where } \mathbf{Q} = \mathbf{G}^{-1} = (\mathbf{H}^T \mathbf{H})^{-1}$$

- $\text{GDOP} = \sqrt{\operatorname{Tr}(\mathbf{Q})} = \sqrt{Q_{11} + Q_{22} + Q_{33}}$
- $\text{HDOP} = \sqrt{Q_{11} + Q_{22}}$ (Horizontal Dilution of Precision)
- $\text{VDOP} = \sqrt{Q_{33}}$ (Vertical Dilution of Precision)

### 3.5. The Coplanar Ceiling Trap (Why Real-World Deployments Fail)
In real-world facilities, installers frequently mount all anchors to the ceiling grid at uniform height ($z_i \approx 2.70\text{ m}$).
For any target in the room:
$$u_{i,z} = \frac{z - z_{\text{ceiling}}}{\|\mathbf{p} - \mathbf{a}_i\|}$$
As the target moves closer to the ceiling ($z \to z_{\text{ceiling}}$), $u_{i,z} \to 0$ for all $i$.
Consequently:
$$G_{33} = \sum_{i=1}^M u_{i,z}^2 \to 0 \implies Q_{33} = \text{VDOP}^2 \to \infty$$
Even at floor level ($z = 0$), because all $u_{i,z}$ have the identical sign and limited angular aperture, $\text{VDOP}$ is heavily degraded and a mirror-image local minimum exists across $z = z_{\text{ceiling}}$.

---

## 4. Evaluated Anchor Placement Strategies

1. **Corner-Based Placement:** Anchors placed at the 3D corners of the room. Maximizes horizontal convex hull area. For $N=8$, all 8 vertices are occupied.
2. **Wall-Based Placement:** Anchors mounted along perimeter walls at staggered heights ($0.4\text{ m}, 1.5\text{ m}, 2.6\text{ m}$).
3. **Vertically Distributed Placement:** Specifically engineered to minimize VDOP by maximizing vertical aperture: anchors alternate between low ($0.35\text{ m}$) and high ($2.60\text{ m}$) elevations across opposite quadrants.
4. **Interior Placement:** Anchors placed away from walls inside the room volume (e.g. suspended or tripod-mounted).
5. **Random Placement:** Independent uniform random coordinates (unbiased baseline).
6. **Deliberately Poor Configurations (Anti-Patterns):**
   - *Coplanar Ceiling ($z = 2.70\text{ m}$):* Demonstrates VDOP explosion.
   - *Collinear Line:* Demonstrates rank-deficiency and rotational ambiguity.
   - *Clustered in Corner ($1\text{m}^3$):* Demonstrates severe geometric dilution across distant zones.
7. **Optimization-Based Placement (Differential Evolution):** Coordinates searched globally across $3N$-dimensional bounded space to minimize mean GDOP over a 3D grid of training points. Evaluated on independent test points to prevent overfitting.

---

## 5. Statistical Rigor & Research Methodology

For every configuration, the system evaluates:
- **Sample Metrics:** Mean error, Median error, RMSE, Standard deviation, 90th percentile, 95th percentile, Maximum error, Failure rate.
- **Confidence Intervals:** 95% bootstrap confidence intervals ($B = 1000$ resamples) for both Mean Error and RMSE.
- **Paired Statistical Comparisons:** Both Student's paired $t$-test (parametric) and Wilcoxon signed-rank test (non-parametric) on identical test points, computing effect size (Cohen's $d$) with defensible scientific interpretations.
- **Leave-One-Out Ablation:** Systematically omits anchor $i$ ($N \to N-1$) and reports $\Delta\text{RMSE}$ to quantify anchor criticality and structural redundancy.
- **Coordinate Perturbation Sensitivity:** Computes numerical gradients $\frac{\partial\text{RMSE}}{\partial x}, \frac{\partial\text{RMSE}}{\partial y}, \frac{\partial\text{RMSE}}{\partial z}$ under $\pm 0.10\text{ m}$ perturbations.
- **Spatial Stratification:** Classifies targets into 5 distinct zones: *Interior*, *Near-Wall*, *Corner*, *Floor*, and *Ceiling*.

---

## 6. Architecture & Directory Structure

```
indoor-3d-localization/
├── run.py                 # Fast launcher script (http://127.0.0.1:8000)
├── README.md              # Complete scientific documentation & guide
├── core/                  # Core mathematical simulation engine
│   ├── geometry.py        # Room boundaries, presets, target sampling
│   ├── simulation.py      # Placement strategies, distance measurement generator
│   ├── estimator.py       # Multilateration NLS, LLS initialization, GDOP/VDOP
│   ├── optimizer.py       # Differential Evolution & PSO anchor placement
│   ├── analysis.py        # Bootstrap CI, paired tests, ablation, sensitivity
│   └── export.py          # CSV/JSON serializers & reproducibility engine
├── api/                   # REST API Layer
│   ├── server.py          # FastAPI application & static file server
│   └── models.py          # Pydantic schemas
├── web/                   # Interactive 3D WebGL Dashboard
│   ├── index.html         # Tabbed research dashboard UI
│   ├── styles.css         # Modern dark research theme
│   ├── three-scene.js     # Three.js 3D room, drag-and-drop, error vector
│   ├── app.js             # Frontend controller & Plotly chart renderers
│   └── vendor/            # Offline vendor scripts (Three.js, Plotly, OrbitControls)
└── tests/                 # Comprehensive Automated Test Suite (pytest)
    ├── test_geometry.py   # Boundary constraints & fixed height (9ft = 2.7432m)
    ├── test_estimator.py  # Noise-free exact reconstruction & VDOP collapse
    ├── test_optimizer.py  # Boundary compliance & GDOP minimization
    ├── test_analysis.py   # Statistical metrics, ablation, paired tests
    ├── test_reproducibility.py # Bit-for-bit repeatability & export verification
    └── test_api.py        # REST API endpoints verification
```
