# Scores

Made by `python -m gfs score` from pictures up to 2026-12-23. Errors are mean absolute errors. The rules are in `RULES.md`.

## Heat

| site | spot | pictures | clear | hot in clear | hit | miss | cloud gap | false alarms |
|---|---|---|---|---|---|---|---|---|
| bremen | 2 | 445 | 189 | 0.42 | - | - | - | 15 |
| bremen | 3 | 445 | 198 | 0.43 | 2020-03-20 to 2020-09-20 | - | - | 13 |
| dillingen | 4 | 503 | 251 | 0.79 | 2025-05-22 to 2025-08-29 | - | - | 1 |
| dillingen | 5 | 503 | 247 | 0.69 | - | - | - | 3 |
| duisburg_hkm | site | 287 | 117 | 1.0 | - | 2026-09-20 to 2026-12-25 (seen before) | - | 0 |
| duisburg_tk | 1 | 239 | 111 | 0.77 | - | - | 2021-07-07 to 2021-10-01 (seen before) | 1 |
| duisburg_tk | 2 | 239 | 112 | 0.77 | 2026-08-30 to 2026-10-11 (seen before) | - | - | 1 |
| eisenhuettenstadt | site | 245 | 120 | 0.94 | - | - | 2022-05-20 to 2022-07-06 | 0 |
| salzgitter | A | 425 | 200 | 0.57 | 2023-08-16 to 2023-11-27 | - | - | 7 |
| salzgitter | B | 425 | 188 | 0.53 | - | - | - | 11 |
| salzgitter | C | 425 | 197 | 0.05 | - | - | - | 8 |

A check added after seeing the results: how often the alarm fires in a period of the same length with no published stop.

| site | spot | stop that was hit | days | other periods this long with an alarm |
|---|---|---|---|---|
| bremen | 3 | 2020-03-20 to 2020-09-20 | 184 | 94% |
| dillingen | 4 | 2025-05-22 to 2025-08-29 | 99 | 5% |
| duisburg_tk | 2 | 2026-08-30 to 2026-10-11 (seen before) | 42 | 7% |
| salzgitter | A | 2023-08-16 to 2023-11-27 | 103 | 35% |

Alarm length tried afterwards. Only the length 3 row was fixed in advance; the others show what another choice would have done and are not a result.

| dark in a row | new stops hit | missed | cloud gap | false alarms |
|---|---|---|---|---|
| 2 | 3 | 0 | 1 | 129 |
| 3 | 3 | 0 | 1 | 60 |
| 4 | 3 | 0 | 1 | 33 |
| 5 | 3 | 0 | 1 | 21 |
| 6 | 2 | 1 | 1 | 16 |

## Lorries

| stretch | seen before | pictures | lost to cloud | workdays | Sundays | middle workday finds | middle Sunday finds | Sunday test | false finds beside road | same-day correlation, workdays |
|---|---|---|---|---|---|---|---|---|---|---|
| a2_oelde | yes | 123 | 42 (34%) | 57 | 9 | 207 | 25 | 0.12 pass | 1 | 0.87 |
| a1_ladbergen | no | 122 | 44 (36%) | 57 | 9 | 146 | 27 | 0.18 pass | 0 | 0.85 |
| a3_montabaur | no | 139 | 51 (37%) | 55 | 15 | 215 | 32 | 0.15 pass | 1 | 0.76 |
| a4_gotha | no | 129 | 53 (41%) | 57 | 9 | 181 | 11 | 0.06 pass | 0 | 0.84 |
| a7_northeim | no | 130 | 48 (37%) | 62 | 9 | 205 | 29 | 0.14 pass | 0 | 0.60 |
| a9_dessau | no | 153 | 66 (43%) | 66 | 10 | 120 | 16 | 0.13 pass | 1 | 0.84 |

All stretches together, workdays with at least 1 usable: 163 days, correlation with the toll index 0.76.

All stretches together, workdays with at least 3 usable: 60 days, correlation with the toll index 0.85.

A check added after seeing the results, because holidays have little traffic in both series: on the 150 workdays with a toll index of 100 or more the correlation is 0.49.

## Against the official figures, by month

| figure | months compared | simple guess error | satellite guess error | closer |
|---|---|---|---|---|
| truck toll index | 30 (2024-06 to 2026-11) | 7.01 points | 6.91 points | satellite |
| truck toll index, workday pictures only (added after) | 29 (2024-07 to 2026-11) | 7.09 points | 6.63 points | satellite |
| crude steel, all | 58 (2022-02 to 2026-11) | 160.84 kt | 166.10 kt | simple |
| oxygen steel (blast furnace route) | 58 (2022-02 to 2026-11) | 137.98 kt | 141.53 kt | simple |
