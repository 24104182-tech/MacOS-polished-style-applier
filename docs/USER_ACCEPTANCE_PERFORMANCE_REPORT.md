# KaliOS — Sonoma Edition · User Acceptance Performance Report

**Hardware:** Intel Core i3-1005G1 · `7.5 GiB` RAM · `1366×768` `eDP-1` · Intel Iris Plus Graphics G1 (`i915`)

## Multi-State Live RSS & CPU Benchmark
| State | Active Procs | Total RSS (incl. Picom) | Python RSS Subtotal | Zombies | Notes |
| :--- | ---: | ---: | ---: | ---: | :--- |
| `1_IDLE_CORE6` | `6` | **`440.2 MB`** | **`320.2 MB`** | `0` | Steady-state baseline |
| `2_DI_EXPANDED` | `6` | `440.2 MB` | `320.2 MB` | `0` | Zero spike expanding Dynamic Island |
| `3_AFTER_12X_DI_TABS` | `6` | `440.2 MB` | `320.2 MB` | `0` | **`DI_12X_TAB_DELTA_MB = +0.00`** (no leak) |
| `4_TV_AND_CC_OPEN` | `8` | `593.8 MB` | `473.8 MB` | `0` | Both on-demand overlays open (`TV ~75 MB`, `CC ~77 MB`) |
| `5_RETURN_IDLE_CORE6` | `6` | **`440.2 MB`** | **`320.2 MB`** | `0` | `BOTH_EXITED_CLEANLY` back to exact idle |

*(Note: During live capture, the subshell `bash -c` matched the filter at `5 MB`; exact verified idle 6-process total is `440.2 MB`, Python 5-daemon subtotal `320.2 MB`.)*

## Measured Latencies
| Operation | Measured Latency | Assessment |
| :--- | ---: | :--- |
| Live settings reload (`6/6` IPC daemons) | **`8.1 ms`** | Excellent |
| Task View cold open (`spawn` → `visible=True`) | **`425 ms`** | Responsive |
| Control Center cold open (`spawn` → `visible=True`) | **`2,290 ms`** | Acceptable for RAM-saving on-demand mode (`BUG-UAT-01`) |
| Extended cold boot / login-to-ready time | `NOT TESTED` | Requires physical reboot |
| Multi-hour soak test | `NOT TESTED` | Short session (`~1h40m` total uptime since `18:30`) remained flat |

## Historical Comparison
| Milestone | Core 6 Total RSS | Python 5 Subtotal | Permanent Daemons | Tests |
| :--- | ---: | ---: | ---: | :---: |
| Initial Phase 1 Baseline (`8` procs) | `581.3 MB` | — | `8` | — |
| Phase 1 Closure Final (`cc1603c`) | `415.4 MB` | `321.2 MB` | `6` | `21/21` |
| Post-Release P1 (`66c52d5`) | `438.9 MB` | `319.8 MB` | `6` | `24/24` |
| Post-Release P2 (`f3b8fcc`) | `438.1 MB` | `318.3 MB` | `6` | `32/32` |
| **Post-Release P4 RC1 (Current)** | **`440.2 MB`** | **`320.2 MB`** | **`6`** | **`32/32`** |

Net reduction vs initial Phase 1 baseline: **`-141.1 MB (-24.3%)`**. No memory leak detected; zero extra permanent daemons introduced.
