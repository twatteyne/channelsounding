| Item | Condition | Simulation | Measurement (10/12) | Note |
|---|---|---|---|---|
| raw offset, cs_de IFFT | C72, 1.0 m | 0.93 m | 0.72 m | depends on the ground-truth reference points |
| raw offset, cs_de IFFT | C72, 20.0 m | 0.86 m | 0.56 m |  |
| bias after 1 m calibration, IFFT | C72, the 12 simulated distances | -0.18 to +0.00 m | -0.60 to +0.16 m | measured - simulated: median +0.00 m; outside +/-0.2 m at 4.8, 5, 5.2, 19.8 m |
| within-run dispersion (robust sigma), IFFT | C72, 0 dBm | 0.03 m | 0.08 to 0.77 m (median 0.14) | per-procedure IFFT values sit on the 0.293 m bins of the 512-point IFFT |
| within-run dispersion (robust sigma), LS slope | C72, 0 dBm | 0.03 m | 0.09 to 0.44 m (median 0.20) |  |
| between-run sd of run medians, IFFT | C72, 0.8-2 m | 0.06 to 0.11 m (placements) | 0.00 to 0.11 m (consecutive runs) | simulated placements include set-up errors |
| between-run sd of run medians, IFFT | C72, 10-20.2 m | 0.00 to 0.02 m | 0.02 to 0.05 m |  |
| bias change C54 - C72 (paired), IFFT | same procedures, 40 C72 runs | 0.00 to 0.01 m | median +0.000 m, max |.| 0.013 m |  |
| bias change C36 - C72 (paired), IFFT | same procedures, 40 C72 runs | 0.00 to 0.01 m | median +0.003 m, max |.| 0.016 m |  |
| sigma ratio C36 / C72 (paired), IFFT | 40 C72 runs | 1.00 to 1.07 | median 1.00 (P10-P90 0.93-1.21) |  |
| cs_de phase slope = 0 | C36 firmware | 100 % of procedures | 100 % of procedures |  |
| phase slope sigma ratio C54 / C72 | paired | 4 to 5 | median 1.72 |  |
| C36-sb shift, cs_de IFFT | paired | -1.6 to -1.3 m | median -1.46 m (-1.59 to -0.00 m) | cs_de artefact, not multipath |
| C36-sb shift, LS slope | paired | -0.07 to +0.14 m | median +0.00 m (-0.31 to 0.47 m) |  |
| C36-sb sigma ratio, LS slope | paired | 1.33 | median 1.32 |  |
| received level (initiator RSSI) | 1 m, C72 | -26 dBm | -47 dBm | measured - simulated -21 dB |
| received level (initiator RSSI) | 5 m, C72 | -41 dBm | -59 dBm | measured - simulated -18 dB |
| received level (initiator RSSI) | 10 m, C72 | -47 dBm | -66 dBm | measured - simulated -19 dB |
| received level (initiator RSSI) | 20 m, C72 | -50 dBm | -69 dBm | measured - simulated -19 dB |
| estimated step for +0.20 m, IFFT | 19.8/20.0/20.2 m | 0.20 and 0.20 m | 0.32 and 0.20 m | mean of run medians over 72/54/36 (firmware) |
| estimated step for +0.20 m, IFFT | 4.8/5.0/5.2 m | 0.23 and 0.23 m | 0.09 and -0.35 m | mean of run medians over 72/54/36 (firmware) |
| estimated step for +0.20 m, IFFT | 0.8/1.0/1.2 m | 0.31 and 0.17 m | 0.19 and 0.27 m | mean of run medians over 72/54/36 (firmware) |
| radio duration of a procedure | C36 | 7.0 ms (T_air model) | 6.3 ms (current burst > 4 mA) | initiator current; threshold-dependent |
| radio duration of a procedure | C54 | 10.0 ms (T_air model) | 8.8 ms (current burst > 4 mA) | initiator current; threshold-dependent |
| radio duration of a procedure | C72 | 13.1 ms (T_air model) | 11.3 ms (current burst > 4 mA) | initiator current; threshold-dependent |
| duration per extra channel |  | 0.170 ms per mode-2 step | 0.139 ms per channel (fit) | sim note: 0.130 ms if the tone-extension slot is omitted |
| energy saving vs C72 | C54 | 21 % | 16 % | sim: reflector (Schex et al.); measured: initiator + console |
| energy saving vs C72 | C36 | 42 % | 39 % | sim: reflector (Schex et al.); measured: initiator + console |
| fixed share of the energy per procedure | C72 | 16 % | 22 % | intercept of the linear fit |
| procedures received | 0 dBm, 129 runs | 93 % (imposed) | 99.9 % of emitted |  |
