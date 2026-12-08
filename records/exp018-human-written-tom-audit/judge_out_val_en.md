# exp018 audit 输出（val，en）

- 数据：ToMBench $TOMAUDIT_CACHE/humaudit/tombench/repo/data，jsonl 合并 sha256[:8]=2d7123d8
- 判据：acc ≥ 0.6、gap ≥ 0.2、p < 0.00556；n<20 不可判

## P 切片：False Belief Task（lang=en；val 295 题 / 50 故事；dev 300；解析失败 5 题不进分母）


### 格 ('con', 'a1_L')（阶 1；val n=25，dev n=25）
基线：恒选=0.080（B） 随机=.250 只追踪现实(R_real)=0.050 → **最强=0.250**；CLF dev 5 折 CV=0.920

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.970 | +0.720 | 6.75e-14 | **是** |
| R_a1 | 0.970 | +0.720 | 6.75e-14 | **是** |
| R_ak | 0.970 | +0.720 | 6.75e-14 | **是** |
| R_pair | 0.970 | +0.720 | 6.75e-14 | **是** |
| R_lastmention | 1.000 | +0.750 | 8.88e-16 | **是** |
| R_firstmention | 1.000 | +0.750 | 8.88e-16 | **是** |
| R_instory | 0.540 | +0.290 | 9.16e-04 | 否 |
| R_uniq017 | 0.040 | -0.210 | 9.99e-01 | 否 |
| R_min（参照，不计） | 0.970 | +0.720 | 6.75e-14 | (是) |
| CLF | 0.960 | +0.710 | 6.75e-14 | **是** |

oracle 一致率=0.960；金标角色分布={'init': 24, 'out': 1}；金标在 instory 选项内=1.000，instory 平均候选数=1.92

### 格 ('con', 'a1_M')（阶 1；val n=25，dev n=25）
基线：恒选=0.280（A） 随机=.250 只追踪现实(R_real)=0.910 → **最强=0.910**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.010 | -0.900 | 1.00e+00 | 否 |
| R_a1 | 0.910 | +0.000 | 6.06e-01 | 否 |
| R_ak | 0.910 | +0.000 | 6.06e-01 | 否 |
| R_pair | 0.910 | +0.000 | 6.06e-01 | 否 |
| R_lastmention | 0.000 | -0.910 | 1.00e+00 | 否 |
| R_firstmention | 0.000 | -0.910 | 1.00e+00 | 否 |
| R_instory | 0.480 | -0.430 | 1.00e+00 | 否 |
| R_uniq017 | 0.910 | +0.000 | 6.06e-01 | 否 |
| R_min（参照，不计） | 0.910 | +0.000 | 6.06e-01 | 否 |
| CLF | 0.960 | +0.050 | 3.29e-01 | 否 |

oracle 一致率=0.880  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'final': 22, 'out': 3}；金标在 instory 选项内=0.960，instory 平均候选数=1.96

### 格 ('con', 'a2_L')（阶 2；val n=25，dev n=25）
基线：恒选=0.320（A） 随机=.250 只追踪现实(R_real)=0.010 → **最强=0.320**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 1.000 | +0.680 | 4.25e-13 | **是** |
| R_a1 | 1.000 | +0.680 | 4.25e-13 | **是** |
| R_ak | 0.010 | -0.310 | 1.00e+00 | 否 |
| R_pair | 0.010 | -0.310 | 1.00e+00 | 否 |
| R_lastmention | 1.000 | +0.680 | 4.25e-13 | **是** |
| R_firstmention | 1.000 | +0.680 | 4.25e-13 | **是** |
| R_instory | 0.513 | +0.193 | 2.99e-02 | 否 |
| R_uniq017 | 0.030 | -0.290 | 1.00e+00 | 否 |
| R_min（参照，不计） | 1.000 | +0.680 | 4.25e-13 | (是) |
| CLF | 1.000 | +0.680 | 4.25e-13 | **是** |

oracle 一致率=1.000；金标角色分布={'init': 25}；金标在 instory 选项内=1.000，instory 平均候选数=2.00

### 格 ('con', 'a2_M')（阶 2；val n=25，dev n=25）
基线：恒选=0.360（C） 随机=.250 只追踪现实(R_real)=0.050 → **最强=0.360**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.970 | +0.610 | 3.67e-10 | **是** |
| R_a1 | 0.050 | -0.310 | 1.00e+00 | 否 |
| R_ak | 0.970 | +0.610 | 3.67e-10 | **是** |
| R_pair | 0.050 | -0.310 | 1.00e+00 | 否 |
| R_lastmention | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_firstmention | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_instory | 0.527 | +0.167 | 7.45e-02 | 否 |
| R_uniq017 | 0.030 | -0.330 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.970 | +0.610 | 3.67e-10 | (是) |
| CLF | 1.000 | +0.640 | 8.08e-12 | **是** |

oracle 一致率=0.960；金标角色分布={'init': 24, 'out': 1}；金标在 instory 选项内=1.000，instory 平均候选数=2.00

### 格 ('con', 'o0_init')（阶 0；val n=25，dev n=25）
基线：恒选=0.280（C） 随机=.250 只追踪现实(R_real)=0.020 → **最强=0.280**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 0.970 | +0.690 | 9.86e-13 | (是) |
| R_a1（阶0，不计） | 0.020 | -0.260 | 1.00e+00 | 否 |
| R_ak（阶0，不计） | 0.020 | -0.260 | 1.00e+00 | 否 |
| R_pair（阶0，不计） | 0.020 | -0.260 | 1.00e+00 | 否 |
| R_lastmention（阶0，不计） | 1.000 | +0.720 | 1.51e-14 | (是) |
| R_firstmention（阶0，不计） | 1.000 | +0.720 | 1.51e-14 | (是) |
| R_instory（阶0，不计） | 0.513 | +0.233 | 9.56e-03 | 否 |
| R_uniq017（阶0，不计） | 0.030 | -0.250 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.020 | -0.260 | 1.00e+00 | 否 |
| CLF（阶0，不计） | 1.000 | +0.720 | 1.51e-14 | (是) |

oracle 一致率=0.960；金标角色分布={'init': 24, 'out': 1}；金标在 instory 选项内=1.000，instory 平均候选数=2.00

### 格 ('con', 'o0_real')（阶 0；val n=25，dev n=25）
基线：恒选=0.240（D） 随机=.250 只追踪现实(R_real)=0.940 → **最强=0.940**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 0.000 | -0.940 | 1.00e+00 | 否 |
| R_a1（阶0，不计） | 0.940 | +0.000 | 5.53e-01 | 否 |
| R_ak（阶0，不计） | 0.940 | +0.000 | 5.53e-01 | 否 |
| R_pair（阶0，不计） | 0.940 | +0.000 | 5.53e-01 | 否 |
| R_lastmention（阶0，不计） | 0.000 | -0.940 | 1.00e+00 | 否 |
| R_firstmention（阶0，不计） | 0.000 | -0.940 | 1.00e+00 | 否 |
| R_instory（阶0，不计） | 0.467 | -0.473 | 1.00e+00 | 否 |
| R_uniq017（阶0，不计） | 0.890 | -0.050 | 9.40e-01 | 否 |
| R_min（参照，不计） | 0.940 | +0.000 | 5.53e-01 | 否 |
| CLF（阶0，不计） | 0.960 | +0.020 | 5.53e-01 | 否 |

oracle 一致率=0.920  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'final': 23, 'out': 2}；金标在 instory 选项内=0.960，instory 平均候选数=2.04

### 格 ('loc', 'a1_L')（阶 1；val n=23，dev n=25）
基线：恒选=0.435（C） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.435**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.967 | +0.533 | 1.48e-07 | **是** |
| R_a1 | 0.967 | +0.533 | 1.48e-07 | **是** |
| R_ak | 0.967 | +0.533 | 1.48e-07 | **是** |
| R_pair | 0.967 | +0.533 | 1.48e-07 | **是** |
| R_lastmention | 0.000 | -0.435 | 1.00e+00 | 否 |
| R_firstmention | 1.000 | +0.565 | 4.79e-09 | **是** |
| R_instory | 0.471 | +0.036 | 4.14e-01 | 否 |
| R_uniq017 | 0.217 | -0.217 | 9.92e-01 | 否 |
| R_min（参照，不计） | 0.967 | +0.533 | 1.48e-07 | (是) |
| CLF | 1.000 | +0.565 | 4.79e-09 | **是** |

oracle 一致率=0.957；金标角色分布={'init': 22, 'third': 1}；金标在 instory 选项内=1.000，instory 平均候选数=2.17

### 格 ('loc', 'a1_M')（阶 1；val n=24，dev n=25）
基线：恒选=0.375（A） 随机=.250 只追踪现实(R_real)=0.958 → **最强=0.958**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.042 | -0.917 | 1.00e+00 | 否 |
| R_a1 | 0.958 | +0.000 | 7.36e-01 | 否 |
| R_ak | 0.958 | +0.000 | 7.36e-01 | 否 |
| R_pair | 0.958 | +0.000 | 7.36e-01 | 否 |
| R_lastmention | 0.958 | +0.000 | 7.36e-01 | 否 |
| R_firstmention | 0.042 | -0.917 | 1.00e+00 | 否 |
| R_instory | 0.479 | -0.479 | 1.00e+00 | 否 |
| R_uniq017 | 0.219 | -0.740 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.958 | +0.000 | 7.36e-01 | 否 |
| CLF | 0.958 | +0.000 | 7.36e-01 | 否 |

oracle 一致率=0.958；金标角色分布={'final': 23, 'init': 1}；金标在 instory 选项内=1.000，instory 平均候选数=2.12

### 格 ('loc', 'a2_L')（阶 2；val n=24，dev n=25）
基线：恒选=0.250（A） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.250**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.958 | +0.708 | 2.59e-13 | **是** |
| R_a1 | 0.958 | +0.708 | 2.59e-13 | **是** |
| R_ak | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_pair | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_lastmention | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_firstmention | 0.958 | +0.708 | 2.59e-13 | **是** |
| R_instory | 0.448 | +0.198 | 2.13e-02 | 否 |
| R_uniq017 | 0.219 | -0.031 | 7.53e-01 | 否 |
| R_min（参照，不计） | 0.958 | +0.708 | 2.59e-13 | (是) |
| CLF | 0.958 | +0.708 | 2.59e-13 | **是** |

oracle 一致率=0.958；金标角色分布={'init': 23, 'out': 1}；金标在 instory 选项内=0.958，instory 平均候选数=2.21

### 格 ('loc', 'a2_M')（阶 2；val n=24，dev n=25）
基线：恒选=0.542（B） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.542**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 1.000 | +0.458 | 4.07e-07 | **是** |
| R_a1 | 0.000 | -0.542 | 1.00e+00 | 否 |
| R_ak | 1.000 | +0.458 | 4.07e-07 | **是** |
| R_pair | 0.000 | -0.542 | 1.00e+00 | 否 |
| R_lastmention | 0.000 | -0.542 | 1.00e+00 | 否 |
| R_firstmention | 1.000 | +0.458 | 4.07e-07 | **是** |
| R_instory | 0.479 | -0.062 | 7.31e-01 | 否 |
| R_uniq017 | 0.219 | -0.323 | 1.00e+00 | 否 |
| R_min（参照，不计） | 1.000 | +0.458 | 4.07e-07 | (是) |
| CLF | 1.000 | +0.458 | 4.07e-07 | **是** |

oracle 一致率=1.000；金标角色分布={'init': 24}；金标在 instory 选项内=1.000，instory 平均候选数=2.12

### 格 ('loc', 'o0_init')（阶 0；val n=25，dev n=25）
基线：恒选=0.040（C） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.250**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 1.000 | +0.750 | 8.88e-16 | (是) |
| R_a1（阶0，不计） | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_ak（阶0，不计） | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_pair（阶0，不计） | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_lastmention（阶0，不计） | 0.000 | -0.250 | 1.00e+00 | 否 |
| R_firstmention（阶0，不计） | 1.000 | +0.750 | 8.88e-16 | (是) |
| R_instory（阶0，不计） | 0.487 | +0.237 | 1.07e-02 | 否 |
| R_uniq017（阶0，不计） | 0.230 | -0.020 | 6.22e-01 | 否 |
| R_min（参照，不计） | 0.000 | -0.250 | 1.00e+00 | 否 |
| CLF（阶0，不计） | 1.000 | +0.750 | 8.88e-16 | (是) |

oracle 一致率=1.000；金标角色分布={'init': 25}；金标在 instory 选项内=1.000，instory 平均候选数=2.08

### 格 ('loc', 'o0_real')（阶 0；val n=25，dev n=25）
基线：恒选=0.080（C） 随机=.250 只追踪现实(R_real)=1.000 → **最强=1.000**；CLF dev 5 折 CV=0.920

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 0.000 | -1.000 | 1.00e+00 | 否 |
| R_a1（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_ak（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_pair（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_lastmention（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_firstmention（阶0，不计） | 0.000 | -1.000 | 1.00e+00 | 否 |
| R_instory（阶0，不计） | 0.480 | -0.520 | 1.00e+00 | 否 |
| R_uniq017（阶0，不计） | 0.220 | -0.780 | 1.00e+00 | 否 |
| R_min（参照，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| CLF（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |

oracle 一致率=1.000；金标角色分布={'final': 25}；金标在 instory 选项内=1.000，instory 平均候选数=2.12

**P 切片 val 击穿清单（计入 阶1–2 共 8 格）**：('con', 'a1_L') R_init acc=0.970 (+0.720)；('con', 'a1_L') R_a1 acc=0.970 (+0.720)；('con', 'a1_L') R_ak acc=0.970 (+0.720)；('con', 'a1_L') R_pair acc=0.970 (+0.720)；('con', 'a1_L') R_lastmention acc=1.000 (+0.750)；('con', 'a1_L') R_firstmention acc=1.000 (+0.750)；('con', 'a1_L') CLF acc=0.960 (+0.710)；('con', 'a2_L') R_init acc=1.000 (+0.680)；('con', 'a2_L') R_a1 acc=1.000 (+0.680)；('con', 'a2_L') R_lastmention acc=1.000 (+0.680)；('con', 'a2_L') R_firstmention acc=1.000 (+0.680)；('con', 'a2_L') CLF acc=1.000 (+0.680)；('con', 'a2_M') R_init acc=0.970 (+0.610)；('con', 'a2_M') R_ak acc=0.970 (+0.610)；('con', 'a2_M') R_lastmention acc=1.000 (+0.640)；('con', 'a2_M') R_firstmention acc=1.000 (+0.640)；('con', 'a2_M') CLF acc=1.000 (+0.640)；('loc', 'a1_L') R_init acc=0.967 (+0.533)；('loc', 'a1_L') R_a1 acc=0.967 (+0.533)；('loc', 'a1_L') R_ak acc=0.967 (+0.533)；('loc', 'a1_L') R_pair acc=0.967 (+0.533)；('loc', 'a1_L') R_firstmention acc=1.000 (+0.565)；('loc', 'a1_L') CLF acc=1.000 (+0.565)；('loc', 'a2_L') R_init acc=0.958 (+0.708)；('loc', 'a2_L') R_a1 acc=0.958 (+0.708)；('loc', 'a2_L') R_firstmention acc=0.958 (+0.708)；('loc', 'a2_L') CLF acc=0.958 (+0.708)；('loc', 'a2_M') R_init acc=1.000 (+0.458)；('loc', 'a2_M') R_ak acc=1.000 (+0.458)；('loc', 'a2_M') R_firstmention acc=1.000 (+0.458)；('loc', 'a2_M') CLF acc=1.000 (+0.458)
击穿格数 = 6 / 8 可判格

## S 切片：其余 19 个任务（探索，不计 P 击穿数；lang=en；val 1137 题）

| 任务 · 能力 | n(val) | 最强基线 | 最高对象 | acc | 差 | p | 击穿 |
|---|---|---|---|---|---|---|---|
| Ambiguous Story Task · Belief: Beliefs based action/emotions | 51 | 0.353 | CLF_S | 0.333 | -0.020 | 6.7e-01 | 否 |
| Ambiguous Story Task · Intention: Intentions explanations | 50 | 0.440 | CLF_S | 0.500 | +0.060 | 2.4e-01 | 否 |
| Completion of Failed Actions · Intention: Completion of failed actions | 10 | 不可判 | | | | | |
| Discrepant Desires · Desire: Discrepant desires | 10 | 不可判 | | | | | |
| Discrepant Emotions · Emotion: Discrepant emotions | 21 | 0.476 | CLF_S | 0.429 | -0.048 | 7.4e-01 | 否 |
| Discrepant Intentions · Intention: Discrepant intentions | 17 | 不可判 | | | | | |
| Emotion Regulation · Emotion: Emotion regulation | 10 | 不可判 | | | | | |
| Faux-pas Recognition Test · Non-Literal Communication: Faux pas | 275 | 0.407 | S_overlap | 0.476 | +0.069 | 1.2e-02 | 否 |
| Hidden Emotions · Emotion: Hidden emotions | 44 | 0.273 | S_overlap | 0.318 | +0.045 | 3.0e-01 | 否 |
| Hinting Task Test · Intention: Intentions explanations | 43 | 0.442 | CLF_S | 0.419 | -0.023 | 6.8e-01 | 否 |
| Hinting Task Test · Non-Literal Communication: Irony/Sarcasm | 9 | 不可判 | | | | | |
| Knowledge-Attention Links · Knowledge: Knowledge-attention links | 10 | 不可判 | | | | | |
| Knowledge-Pretend Play Links · Knowledge: Knowledge-pretend play links | 15 | 不可判 | | | | | |
| Moral Emotions · Emotion: Moral emotions | 20 | 0.300 | S_longest | 0.650 | +0.350 | 1.3e-03 | **是**（S_longest,S_overlap,CLF_S） |
| Multiple Desires · Desire: Multiple desires | 10 | 不可判 | | | | | |
| Percepts-Knowledge Links · Knowledge: Percepts-knowledge links | 19 | 不可判 | | | | | |
| Persuasion Story Task · Desire: Desires influence on actions | 39 | 0.282 | CLF_S | 0.359 | +0.077 | 1.9e-01 | 否 |
| Persuasion Story Task · Desire: Desires influence on emotions (beliefs) | 11 | 不可判 | | | | | |
| Prediction of Actions · Intention: Prediction of actions | 10 | 不可判 | | | | | |
| Scalar Implicature Test · Knowledge: Information-knowledge links | 105 | 0.286 | CLF_S | 0.295 | +0.010 | 4.5e-01 | 否 |
| Strange Story Task · Belief: Beliefs based action/emotions | 25 | 0.600 | CLF_S | 0.680 | +0.080 | 2.7e-01 | 否 |
| Strange Story Task · Belief: Identity false beliefs | 16 | 不可判 | | | | | |
| Strange Story Task · Desire: Desire-action contradiction | 20 | 0.600 | CLF_S | 0.600 | +0.000 | 6.0e-01 | 否 |
| Strange Story Task · Emotion: Mixed emotions | 20 | 0.750 | CLF_S | 0.700 | -0.050 | 7.9e-01 | 否 |
| Strange Story Task · Intention: Intentions explanations | 34 | 0.500 | CLF_S | 0.647 | +0.147 | 6.1e-02 | 否 |
| Strange Story Task · Non-Literal Communication: Involuntary lies | 20 | 0.800 | CLF_S | 0.800 | +0.000 | 6.3e-01 | 否 |
| Strange Story Task · Non-Literal Communication: Irony/Sarcasm | 6 | 不可判 | | | | | |
| Strange Story Task · Non-literal communication: Egocentric lies | 22 | 0.545 | CLF_S | 0.727 | +0.182 | 6.5e-02 | 否 |
| Strange Story Task · Non-literal communication: Humor | 21 | 0.524 | S_shortest | 0.714 | +0.190 | 6.1e-02 | 否 |
| Strange Story Task · Non-literal communication: White lies | 19 | 不可判 | | | | | |
| Unexpected Outcome Test · Belief: Sequence false beliefs | 55 | 0.250 | S_longest | 0.400 | +0.150 | 1.0e-02 | 否 |
| Unexpected Outcome Test · Emotion: Atypical emotional reactions | 46 | 0.413 | CLF_S | 0.304 | -0.109 | 9.5e-01 | 否 |
| Unexpected Outcome Test · Emotion: Typical emotional reactions | 54 | 0.250 | S_longest | 0.306 | +0.056 | 2.6e-01 | 否 |

**S 切片 val：可判 19 格，击穿 1 格。**
