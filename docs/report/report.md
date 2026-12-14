# PackSense: an edge-AI smart backpack insert on the RT-Spark

**BCA182 Embedded Systems Programming, Laboratory Activity No. 4**
"Design and Development of an Edge AI Consumer Product", MSU-IIT CCS.
Group: Sherie Grace L. Lupoz, Renato G. Beroy, Binyusoph P. Sansarona.

> Every number below comes from a script run on the files in `data/`,
> `ml/reports/` and `evidence/` (PRD §0.3). Repository:
> <https://github.com/Atoyyyyyy/bca182-lab4-packsense>.

## 1. Problem and design

### 1.1 Problem

Students and commuters carry laptops, tablets and power banks in backpacks
every day. They get no feedback when the bag is handled roughly (dropped,
thrown onto a seat, swung), when a sleeping laptop heats up or humidity builds
up inside a closed bag, or when someone opens the bag while it is unattended
(on a library chair or a classroom hook). PackSense is a small insert for the
laptop compartment. It senses motion, light/proximity and the bag's climate,
classifies what is happening to the bag **on the microcontroller**, alerts the
owner with the LCD, LEDs and buzzer, and keeps a timestamped event log. It
needs no phone and no network.

### 1.2 Alternatives considered

| Alternative | Why not chosen |
|---|---|
| Context-aware study desk (studying / phone-fidgeting / away) | The classes are hard to label objectively and hard to separate with IMU data from a desk that does not move: a weak model is likely |
| Smart medicine / storage box (opened / taken / idle) | About two natural classes; mostly a light threshold, so a model adds little over the baseline |
| **PackSense backpack insert (chosen)** | Clear user; physically distinct classes that are safe to reproduce; uses IMU + light/proximity together, so a model has a fair chance to beat a threshold rule |

### 1.3 States and product behaviour

| State | Definition | Device response |
|---|---|---|
| `STILL` | bag at rest on a surface, closed, untouched | state shown |
| `CARRIED` | worn on the back or held by the handle while walking | state shown |
| `ROUGH` | set down hard, swung, shaken, tossed | chirp, orange banner "Rough handling detected", orange LED matrix, logged |
| `ACCESS` | bag opened, hand inside, contents moved | logged; **in GUARD mode**: alarm sound, red flashing screen, red LED, until any key is pressed |

The AHT21 temperature/humidity sensor is context only (not a classifier
input): above 40 °C or 80 % RH for 30 s the device warns "Bag too hot/humid".
The home screen shows the state, its confidence and the "why" values (motion
spread, jerk, light, proximity, tilt), the GUARD state and the climate.

### 1.4 Acceptance criteria

| ID | Criterion | Result |
|---|---|---|
| AC-1 | Held-out macro-F1 ≥ 0.85, no class recall < 0.75 | **met**: macro-F1 0.957 on the held-out session S04, lowest recall 0.91 (ROUGH) (`ml/reports/results.md`) |
| AC-2 | Model beats the threshold baseline on macro-F1 | **met**: S04 macro-F1 0.957 vs 0.480; T1 on 80 new trials: mean per-class accuracy 0.988 vs 0.750 |
| AC-3 | On-device argmax matches the PC model on ≥ 98 % of 50 golden windows | **PASS**, 50/50 golden windows, model 688210ce (`evidence/m5_parity.log`) |
| AC-4 | Median and p95 inference time from ≥ 50 runs; window close → feedback < 500 ms | **PASS**: features 3.13 ms, MLP 0.123 ms (median = p95); window close → feedback median 19 ms, max 55 ms over 6879 windows (T2) |
| AC-5 | Key press → visible/audible response < 150 ms | **PASS**: 70/70 key actions, max 108 ms (T7, `evidence/m6_keys.log`) |
| AC-6 | 15-min soak, 0 crashes / hangs / watchdog resets; missed reads counted | **PASS**: 17.2 min, 0 resets, 0 watchdog reports, 0 rejected windows, 0 sensor read errors (T4, `evidence/m6_soak.log`) |
| AC-7 | ≥ 5 min with Wi-Fi off, inference and feedback unchanged | **PASS**: 6.3 min, 661 windows, 0 rejected, same timing as with Wi-Fi on, LCD kept updating (T5, `evidence/m6_offline.log`) |
| AC-8 | Sensor NACK / SD absent / Wi-Fi loss → fault shown, invalid data rejected, no crash | **PASS**: cases (a)–(e) as expected, the hung task was named after the watchdog reset (T6, `evidence/m6_fault.log`) |
| AC-9 | Flash < 70 %, RAM < 80 %, no task stack HWM < 64 words | **PASS**: Flash 30.5 %, RAM 66.6 %, CCM 73.0 % (`evidence/size.txt`); lowest task HWM 101 words (IDLE) |

## 2. Hardware: verified inventory

Board: RT-Thread RT-Spark, STM32F407ZGT6 (168 MHz Cortex-M4F, 1 MB Flash,
128 KB SRAM + 64 KB CCM RAM), PCB marked HW V1.1 (photo
`evidence/m0_board_back.jpg`), so the HW1.1 schematic applies. Every pin and
bus below is cited to that schematic in `docs/hardware/pinmap.md`; nothing
was taken from a generic STM32F407 board.

| Component | Bus | Role | Verified on the board (evidence) |
|---|---|---|---|
| ICM-20608-G IMU | I2C2 `0x68` | primary sensing | WHO_AM_I `0xAF`; 1000/1000 samples at 100.01 Hz, 0 errors (`m2_imu.log`) |
| AP3216C light + proximity | I2C2 `0x1E` | primary sensing | hand over the sensor: ~23 → 0.00 lux, PS → 1023 (`m2_als.log`) |
| AHT21 temperature / RH | software I2C `0x38` | context (climate rule) | AHT2x by CRC; breath: 67.3 → 74.1 % RH (`m2_env.log`) |
| ST7789V3 240×240 LCD | FSMC 8-bit | UI | ID `81 81 B3`, bus test 6/6, 59.11 Hz TE, full frame 13.39 ms (`m2_lcd.log`) |
| Red/blue LED, 19-LED SK6805 matrix, buzzer | GPIO, PA7 (TIM3 DMA), PB0 | outputs | operator checks all yes (`m2_leds/matrix/buzzer.log`) |
| Four arrow keys | EXTI PC0/1/4/5 | input | labels match pins, long press, debounce, 0 dropped (`m2_keys.log`) |
| RTC + 32.768 kHz LSE | internal | timestamps | keeps time through RESET, +80.1 ppm vs HSE (`m2_rtc.log`); no coin cell |
| SPI flash | SPI2 | event log, capture log | JEDEC `EF 40 17`, **8 MiB** (schematic says W25Q128 16 MB), write test 0 errors (`m2_storage.log`) |
| IR LED + receiver | TIM8, PF8 | diagnostics | optical loopback 20/20 and 64/64, dry control 0/20 (`m2_ir.log`) |
| ES8388 codec | I2C2 `0x10` | diagnostics (no audio) | 53 registers, write/read-back 4/4 (`m2_codec.log`) |
| RW007 Wi-Fi | SPI2 (shared with the flash) | optional, off in the product | INT high 666 ms after reset, firmware `RW007_2.1.0-a7a0`, scans found 3 and 5 networks; flash on the same bus still 0 errors (`m2_wifi.log`) |
| microSD slot | SDIO | — | **no card in the kit**: `NOT_PRESENT`, handled (`docs/hardware/exceptions.md` #1) |

Full table with the evidence links: `docs/hardware/inventory.md`.

## 3. System architecture

### 3.1 Tasks and communication

```mermaid
flowchart LR
  subgraph ISR
    EXTI[EXTI keys] -->|xQueueSendFromISR| QB[(button queue)]
    U1[USART1 RX] -->|stream buffer| CLI
    I2CI[I2C2 EV/ER] -.->|task notification| SEN
  end
  SEN[Sensor p5<br/>IMU 100 Hz, ALS 20 Hz] -->|qSamples 64| INF[Infer p4<br/>200-sample window, hop 50<br/>42 features, MLP, baseline]
  ENV[Env p2<br/>AHT 1 Hz] -.->|latest T/RH| SEN
  INF -->|qResults 4| UI[Ui p3<br/>modes, LCD, LEDs, buzzer]
  QB --> UI
  UI -->|qLog 16| LOG[Log p1<br/>SPI flash event ring]
  CLI[CLI p2] -.->|mode requests| UI
  SEN -.->|qSamples, CAPTURE mode only| CAP[Capture p3<br/>labelled trials]
  CAP --> FL[(SPI flash capture log)]
  LOG --> FE[(SPI flash event log)]
  SEN & INF & UI & ENV & LOG & CAP -.->|check-in event group| HB[Heartbeat p1<br/>feeds the IWDG]
```

Eight application tasks, all with static stacks in CCM RAM; the I2C2 bus and
the SPI2 bus (flash + RW007) are each protected by a mutex; buzzer patterns
run on a software timer; sampling uses `xTaskDelayUntil`. The task table with
priorities, stacks, periods and measured high-water marks is in
`docs/task_table.md` (HWM measured in the M6 soak).

### 3.2 FreeRTOS integration and reliability

- FreeRTOS V11.1.0 (vendored), 1 kHz tick, heap_4 40 KB, stack overflow check
  method 2, malloc-failed hook, run-time stats; SysTick, PendSV and SVC belong
  to FreeRTOS only and the HAL time base moved to TIM6. Every ISR that calls a
  `...FromISR` API has priority ≥ 5 (`configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`).
- Clock: 8 MHz HSE → PLL → 168 MHz, read back from RCC at boot; the FreeRTOS
  tick runs at 999.93 ticks per PC second over 190 s (`m1_boot.log`,
  `tools/check_heartbeat.py`).
- Watchdog: the IWDG (4 s) is fed only when all seven monitored tasks checked
  in within a 2 s window; a missing task is named and logged after the reset.
- Sensor faults (PRD §6.4): a sample is rejected on a read error, saturation,
  IR overflow or a timestamp gap; a window with > 5 % bad samples is not
  classified; after 3 failures a sensor goes DEGRADED and is re-initialised
  every 5 s without blocking other tasks.

### 3.3 Operating modes

BOOT_SELFTEST (every part reported OK / absent / FAIL on the LCD and console)
→ RUN; LEFT held ~1 s toggles GUARD; UP opens the five DIAG pages (sensors,
tasks, inference, system, I/O test); holding UP at reset enters CAPTURE for
recording data. Every verified module is reachable from this one firmware.

## 4. Dataset

Recorded on this board in CAPTURE mode, with the board in the bag on a power
bank, labelled trials stored in the SPI flash and downloaded with
`tools/capture.py` (protocol: `data/README.md`, `docs/test_sheets/m3_capture.md`).

| Item | Value |
|---|---|
| Signals | ax, ay, az (m/s²), gx, gy, gz (°/s) at 100 Hz; lux and proximity at 20 Hz; T/RH at 1 Hz (context only) |
| Sessions | 4 sessions (S01–S04), recorded 2026-12-12: 63 labelled trials, 1314 s (21.9 min) in total (`data/manifest.csv`) |
| Variation covered | operators P1, P2, P3; one bag (B1); loads empty / light / medium / heavy; two rooms (L1 bright, L2 dim); the protocol set the STILL surfaces to floor, desk and chair |
| Windows per class and split | train (S01–S03): STILL 477, CARRIED 530, ROUGH 249, ACCESS 276 = 1532 windows from 43 trials; test (S04): 159 / 159 / 89 / 92 = 499 windows from 14 trials (`ml/reports/cleaning.md`) |
| Split | by session (`ml/split.yaml`), so no trial gives windows to both train and test. S04 (empty bag, dim room) was chosen as the test session before any training |
| Excluded data | 6 trials from the operator sheet (power bank or board switched off mid-trial, or a walk recorded under the STILL label); 30 windows with > 5 % invalid samples, all in ROUGH trials (saturated or missing IMU samples, `ml/prepare.py`) |

## 5. Features, baseline and model

- **Windows:** 2.0 s (200 samples), hop 0.5 s; 1 s trimmed from each end of a trial.
- **Features (42, identical in `ml/features.py` and `src/dsp/features.c`):**
  for |a| and |g|: mean, std, min, max, range, RMS, mean-crossing rate (14);
  for each of ax, ay, az, gx, gy, gz: mean, std, range (18); |a| jerk peak,
  upward crossings of 1.5 g, low-band (gait, bins 2–7) and high-band
  (bins 13–128) energy of |a| from a 256-point DFT, tilt change of the gravity
  vector between the first and last 0.5 s (5); light: mean, range and change
  of log-lux; proximity: maximum and fraction of samples "near" (5).
  Z-scored with the training-set mean and standard deviation.
- **Baseline (required):** four thresholds, tuned on the training windows only
  (coordinate search, macro-F1): std|a| < τ1 → STILL; else jerk peak > τ2 →
  ROUGH; else light range > τ3 or near fraction > τ4 → ACCESS; else CARRIED.
  The same rules run on the MCU (`src/app/baseline.c`).
- **Model:** MLP 42 → 24 → 16 → 4 (ReLU, softmax), scikit-learn, L2
  regularisation chosen by GroupKFold cross-validation over the training
  sessions only (a shallow decision tree is trained the same way for comparison), exported
  as float32 C arrays (`ml/export_c.py` → `src/model/`); about 100 lines of C
  inference, no runtime library.
- **Decision:** majority of the last three windows; confidence below 0.5 is
  shown as uncertain (`?`) and never raises an alert.
- **Parity:** 50 held-out windows with their features and probabilities are
  compiled into the firmware (`test/golden/golden_vectors.h`);
  `selftest model` recomputes them on the MCU (AC-3).
- **Footprint:** 1500 weights and biases = 6000 B of Flash (`const`
  float32), plus 336 B of normalisation constants (42 means, 42 standard
  deviations); scratch RAM for inference is two 42-float layer buffers
  (336 B) plus the 168 B feature vector. Model version 688210ce, trained
  2026-12-12 (`src/model/`, `ml/reports/training.md`).

## 6. Results

### 6.1 Model on the held-out session (PC)

Test session S04, 499 windows (`ml/reports/results.md`, generated by
`ml/evaluate.py`). Windows overlap (2 s window, 0.5 s hop), so the 14 test
trials are the independent units.

| Model | Macro-F1 | Accuracy | STILL recall | CARRIED recall | ROUGH recall | ACCESS recall |
|---|---|---|---|---|---|---|
| Threshold baseline | 0.480 | 0.545 | 0.95 | 0.00 | 0.79 | 0.55 |
| Decision tree (comparison) | 0.955 | 0.958 | 0.92 | 0.95 | 0.99 | 1.00 |
| **MLP (deployed)** | **0.957** | **0.958** | 0.95 | 0.97 | 0.91 | 0.99 |
| MLP + majority of 3 (as on the device) | 0.969 | 0.968 | 0.96 | 0.97 | 0.94 | 1.00 |

MLP confusion matrix (rows = true, columns = predicted; `confusion_mlp.png`):

| true \ predicted | STILL | CARRIED | ROUGH | ACCESS |
|---|---|---|---|---|
| STILL | 151 | 7 | 0 | 1 |
| CARRIED | 0 | 155 | 4 | 0 |
| ROUGH | 1 | 5 | 81 | 2 |
| ACCESS | 1 | 0 | 0 | 91 |

Per class, precision / recall / F1: STILL 0.987 / 0.950 / 0.968, CARRIED
0.928 / 0.975 / 0.951, ROUGH 0.953 / 0.910 / 0.931, ACCESS 0.968 / 0.989 /
0.978. The 21 misclassified windows are listed in `misclassified.csv`; the
largest groups are STILL → CARRIED (7) and ROUGH → CARRIED (5). They come
in runs: all 7 STILL → CARRIED windows are one 3.5 s stretch of STILL
trial 3, and 4 of the 5 ROUGH → CARRIED windows are one 2 s stretch of
ROUGH trial 9, so the majority-of-3 smoothing on the device removes only
part of them.

The baseline fails on CARRIED because the light sensor is dark inside the
closed bag (§8): tuned on the training windows, its light rule became "any
light change → ACCESS", which fires on walking windows too.

The leave-one-session-out cross-validation on the training sessions gave a
lower macro-F1 (0.789 at the chosen alpha) than the test session (0.957).
With four sessions, each fold holds out a whole operator / load / room
combination, so one session score is a noisy estimate. The T1 trials below
are the independent check on new data.

### 6.2 On the device (M5, M6)

| Test | Result |
|---|---|
| AC-3 parity | **PASS**: the MCU's argmax matches the PC model on 50/50 golden windows (`evidence/m5_parity.log`); `m5_func`: STILL, CARRIED, ROUGH (banner + chirp), ACCESS, GUARD alarm + one-key acknowledge and the IMU fault screen all shown as expected (`evidence/m5_func.log`) |
| T1 per-class accuracy, 20 new trials per class (model vs baseline) | **model 0.988 vs baseline 0.750** mean per-class accuracy: STILL 20/20 (baseline 20/20), CARRIED 19/20 (baseline 0/20, all shown as ACCESS; the model's miss was UNCERTAIN), ROUGH 20/20 (20/20), ACCESS 20/20 (20/20). False ROUGH/ACCESS alerts in the 40 STILL/CARRIED trials: model 2, baseline 21. Two trials marked gone wrong by the operator (S06 shaky table, C01 did not walk) were repeated (`_redo.log`). The alert itself (ROUGH banner + chirp, ACCESS event / GUARD alarm) fired in only 10 of 20 ROUGH and 8 of 20 ACCESS trials (improvement 4) |
| T2 features / MLP time, window close → feedback (median, p95) | features 3127 / 3128 µs (max 4667), MLP 123 / 123 µs (max 125), window close → feedback 19 / 19 ms (max 55 ms), n = 6879 windows from the T1, soak and offline logs (`tools/latency_stats.py`) |
| T3 Flash / SRAM / CCM use, lowest task HWM | Flash 30.5 %, SRAM 66.6 %, CCM 73.0 % of the linker regions (`evidence/size.txt`); lowest stack HWM over the soak, offline and fault logs: IDLE 101 words, Heartbeat 124, Tmr Svc 206, Env 281 (all ≥ 64) |
| T4 15-min soak: resets, watchdog, rejected windows, false alerts | **PASS**: 17.2 min, 0 resets, 0 watchdog reports, 1873 windows, 0 rejected, no window numbers missing (longest gap 0.64 s), no sensor fault; window close → feedback median 19 ms, max 55 ms; heap minimum free 40928 B. Alerts at the expected steps: hard set-down (ROUGH), opening (ACCESS), GUARD opening (alarm, stopped by one key press). The toss was shown as ROUGH for 8 s but raised no alert (improvement 4 in the report). 6 false alerts, all during or within 8 s of the GUARD arm / disarm holds (13:22:06–13:23:01); none in the 12.5 min at rest or the 3 min of walking. Operator: no restart, freeze or LCD stall (`evidence/m6_soak.log`) |
| T5 offline 5 min vs online | **PASS**: 6.3 min with the RW007 held in reset: 661 windows, 0 rejected, none missing; features 3127 µs, MLP 123 µs, window close → feedback 19 ms (max 20), the same medians as the soak with Wi-Fi on; RW007 `rx` unchanged (5) in both runs. One false ACCESS while the bag was picked up. Operator: the LCD kept showing and changing the state the whole time (`evidence/m6_offline.log`). Part B (power bank) not run |
| T6 controlled failures (a)–(e) | (a) IMU, ALS/PS and AHT faults: LCD `Sensor fault - <name>` (operator: yes ×3), DEGRADED after 3 failed reads, recovered after `fault clear`; windows with the IMU or ALS failing were rejected, not classified (220 of 514). (b) No SD card: `NOT_PRESENT`, nothing else affected. (c) Wi-Fi off and on: 76 windows in 38 s (2.0 / s), all valid. (d) RESET while classifying: back in RUN by itself. (e) `fault hang infer`: `[wdg] check-in missing ... Infer`, IWDG reset, the next boot reported the watchdog and named Infer; back in RUN (operator: yes) |
| T7 key actions 10/10, response times | **PASS**: acknowledge, arm, disarm, mute, unmute, DIAG in, DIAG out each 10/10; release → action median 64–88 ms, max 108 ms; press → LCD echo median 71 ms, p95 95 ms over 84 presses (`tools/t7_keys.py`) |
| T8 DIAG walk | **PASS**: all five DIAG pages live (operator: yes for each, I/O test LEDs, matrix R/G/B and chirp seen), every verified module answered its console check (`evidence/m6_diag.log`) |

Test procedures and scoring rules: `docs/test_plan.md`.

## 7. Limitations

- One board, one kit: no microSD card (the event log uses the SPI flash);
  no RTC coin cell (time is lost at power-off, so event times fall back to
  uptime until the RTC is set).
- The SPI flash is 8 MiB, not the 16 MB in the schematic BOM.
- Data comes from the team only: 3 operators (P1–P3), one bag, two rooms,
  4 sessions recorded on one day; the test set is one session (14 trials).
- System tests were run with a USB tether to log the console, which leaves
  the zipper slightly open; no stairs or vehicles were tested.
- Sensor failures were simulated in the driver (the sensors are soldered on).
- PackSense is an experimental prototype, not a certified security,
  anti-theft or impact-protection device.

## 8. Improvements supported by the test data

1. **Move or replace the light sensor.** Inside the closed bag the AP3216C
   read 0 lux in 99.6 % of all recorded samples (maximum 1.75 lux,
   `data/README.md`), so the light features carry almost no information.
   The baseline's light threshold was tuned down to "any change" and it
   showed ACCESS in all 20 T1 CARRIED trials (0/20 correct), against 19/20 for
   the MLP. Fix: mount the sensor facing the zipper opening, or add a reed
   switch and magnet on the zipper as a direct "opened" input.
2. **Exit delay after arming GUARD.** In T7 run 3 the board raised 9 ACCESS
   alarms in GUARD (`evidence/m6_keys.log`, events `ACCESS mode=GUARD`), only
   because the operator was handling it on the desk to do the arm / disarm
   holds. The soak shows the same thing in the bag: all 6 of its false alerts
   came during or within 8 s of the GUARD arm / disarm holds (reaching into
   the bag to press a key looks like ACCESS or ROUGH), and none in 15.5 min of
   rest and walking. Fix: ignore ACCESS for about 10 s after GUARD is armed (as house
   alarms do), and require two ACCESS windows in a row before the alarm
   sounds.
3. **Re-alarm after an acknowledge.** In GUARD, if the bag stays open after
   the alarm is acknowledged, the next ACCESS window raises the alarm again:
   twice in `m6_keys.log` the alarm sounded again 6.2–6.6 s after the
   acknowledge while GUARD was still armed. Fix: after an
   acknowledge, alarm again only once the bag has been seen STILL or CARRIED
   in between.
4. **Alert on the first confident window, not only on the state change.**
   The screen showed ROUGH in 20/20 T1 ROUGH trials, but the alert (banner +
   chirp) fired in only 10 of them, and an ACCESS event was logged in only 8
   of the 20 ACCESS trials. In the soak the toss was shown as ROUGH for 8 s
   with no alert. Cause (`src/app/ui.c`, `on_result`): the alert is raised
   only in the window where the displayed state changes, and only if that
   window is confident. When the change happens on an uncertain window
   (confidence 0.33 for the soak toss), the confident windows that follow
   (up to 0.99) do not change the state again, so no alert fires. In GUARD
   the same path would miss an alarm. Fix: remember whether the current
   ROUGH / ACCESS episode has alerted, and alert on its first confident
   window.

## 9. Privacy, safety and accessibility

Summary of `docs/test_sheets/T9_checklist.md`, checked by the team on 2026-12-14
(16 of 17 items ticked; P6, wiping the raw capture log on the board, is done last):
no audio or images are recorded; the event log holds states, times and the
bag's T/RH only; data files use operator codes, never names; nearby Wi-Fi
network names are never logged; nothing is sent over a network. Rough-handling
trials use a dummy load only. Every alert is both audible and visible, the
buzzer can be muted while visual alerts remain, the state is written as a
large word (not only a colour), and toggles need a ~1 s hold.

## 10. Reproducibility: tools and versions

| Item | Version |
|---|---|
| PlatformIO platform | `ststm32@20.0.0`, framework `stm32cube` (`framework-stm32cubef4` 1.28.3, HAL v1.8.5) |
| Compiler | GNU Arm Embedded 7-2017-q4-major, arm-none-eabi-gcc 7.2.1, `-O2`, hard-float FPv4-SP |
| RTOS | FreeRTOS-Kernel V11.1.0 (vendored, unmodified) |
| Python / ML | Python 3.13, numpy 2.5.5, scikit-learn 1.9.1, PyYAML 6.0.4, matplotlib 3.11.2 (`ml/requirements.txt`) |
| Model | 688210ce (trained 2026-12-12), printed by `infer` and `selftest model` |
| Firmware | 2b022d6 for every M5 / M6 evidence log (git revision in each boot banner) |

Build and flash: `README.md` (*Getting started*). Third-party licenses:
`NOTICE.md`.

## 11. References

1. RT-Thread, *RT-Spark (星火1号) schematic HW1.1, user manual V1.1.0* (sources in `docs/hardware/SOURCES.md`).
2. STMicroelectronics, *RM0090 Reference manual, STM32F405/415, STM32F407/417…*, and the STM32F407ZG datasheet.
3. TDK InvenSense, *ICM-20608-G datasheet*; LITE-ON, *AP3216C datasheet*; Aosong, *AHT10/AHT21 datasheet*.
4. FreeRTOS, *FreeRTOS-Kernel V11.1.0* and the Cortex-M4F port documentation.
5. F. Pedregosa et al., "Scikit-learn: Machine Learning in Python", *JMLR* 12, 2011.
6. BCA182 Laboratory Activity No. 4 handout, MSU-IIT CCS.

## 12. Contributions

| Member | Contributions |
|---|---|
| Sherie Grace L. Lupoz | recorded data, T1 tests, report |
| Renato G. Beroy | firmware, ML model |
| Binyusoph P. Sansarona | hardware checks, photos, soak test |

Every member must be able to explain the firmware, the model, the hardware
roles and the results. The detailed record is the commit history.
