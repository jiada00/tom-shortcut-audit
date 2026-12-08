# exp018 audit 输出（dev，en）

- 数据：ToMBench $TOMAUDIT_CACHE/humaudit/tombench/repo/data，jsonl 合并 sha256[:8]=2d7123d8
- 判据：acc ≥ 0.6、gap ≥ 0.2、p < 0.00556；n<20 不可判

## P 切片：False Belief Task（lang=en；dev 300 题 / 50 故事；dev 300；解析失败 5 题不进分母）


### 格 ('con', 'a1_L')（阶 1；dev n=25，dev n=25）
基线：恒选=0.360（B） 随机=.250 只追踪现实(R_real)=0.010 → **最强=0.360**；CLF dev 5 折 CV=0.920

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.910 | +0.550 | 8.03e-09 | **是** |
| R_a1 | 0.910 | +0.550 | 8.03e-09 | **是** |
| R_ak | 0.910 | +0.550 | 8.03e-09 | **是** |
| R_pair | 0.910 | +0.550 | 8.03e-09 | **是** |
| R_lastmention | 0.920 | +0.560 | 8.03e-09 | **是** |
| R_firstmention | 0.920 | +0.560 | 8.03e-09 | **是** |
| R_instory | 0.460 | +0.100 | 1.49e-01 | 否 |
| R_uniq017 | 0.000 | -0.360 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.910 | +0.550 | 8.03e-09 | (是) |
| CLF | 0.920 | +0.560 | 8.03e-09 | **是** |

oracle 一致率=0.880  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'init': 22, 'out': 3}；金标在 instory 选项内=0.960，instory 平均候选数=2.08

### 格 ('con', 'a1_M')（阶 1；dev n=25，dev n=25）
基线：恒选=0.320（A） 随机=.250 只追踪现实(R_real)=0.970 → **最强=0.970**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.030 | -0.940 | 1.00e+00 | 否 |
| R_a1 | 0.970 | +0.000 | 8.28e-01 | 否 |
| R_ak | 0.970 | +0.000 | 8.28e-01 | 否 |
| R_pair | 0.970 | +0.000 | 8.28e-01 | 否 |
| R_lastmention | 0.040 | -0.930 | 1.00e+00 | 否 |
| R_firstmention | 0.040 | -0.930 | 1.00e+00 | 否 |
| R_instory | 0.520 | -0.450 | 1.00e+00 | 否 |
| R_uniq017 | 1.000 | +0.030 | 4.67e-01 | 否 |
| R_min（参照，不计） | 0.970 | +0.000 | 8.28e-01 | 否 |
| CLF | 1.000 | +0.030 | 4.67e-01 | 否 |

oracle 一致率=0.960；金标角色分布={'final': 24, 'out': 1}；金标在 instory 选项内=1.000，instory 平均候选数=1.96

### 格 ('con', 'a2_L')（阶 2；dev n=25，dev n=25）
基线：恒选=0.440（A） 随机=.250 只追踪现实(R_real)=0.010 → **最强=0.440**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.940 | +0.500 | 4.00e-08 | **是** |
| R_a1 | 0.940 | +0.500 | 4.00e-08 | **是** |
| R_ak | 0.010 | -0.430 | 1.00e+00 | 否 |
| R_pair | 0.010 | -0.430 | 1.00e+00 | 否 |
| R_lastmention | 1.000 | +0.560 | 1.22e-09 | **是** |
| R_firstmention | 1.000 | +0.560 | 1.22e-09 | **是** |
| R_instory | 0.493 | +0.053 | 4.17e-01 | 否 |
| R_uniq017 | 0.000 | -0.440 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.940 | +0.500 | 4.00e-08 | (是) |
| CLF | 1.000 | +0.560 | 1.22e-09 | **是** |

oracle 一致率=0.920  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'init': 23, 'out': 2}；金标在 instory 选项内=1.000，instory 平均候选数=2.04

### 格 ('con', 'a2_M')（阶 2；dev n=25，dev n=25）
基线：恒选=0.280（C） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.280**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.940 | +0.660 | 9.86e-13 | **是** |
| R_a1 | 0.000 | -0.280 | 1.00e+00 | 否 |
| R_ak | 0.940 | +0.660 | 9.86e-13 | **是** |
| R_pair | 0.000 | -0.280 | 1.00e+00 | 否 |
| R_lastmention | 0.960 | +0.680 | 9.86e-13 | **是** |
| R_firstmention | 0.960 | +0.680 | 9.86e-13 | **是** |
| R_instory | 0.487 | +0.207 | 2.64e-02 | 否 |
| R_uniq017 | 0.000 | -0.280 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.940 | +0.660 | 9.86e-13 | (是) |
| CLF | 0.960 | +0.680 | 9.86e-13 | **是** |

oracle 一致率=0.920  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'init': 23, 'out': 2}；金标在 instory 选项内=1.000，instory 平均候选数=2.08

### 格 ('con', 'o0_init')（阶 0；dev n=25，dev n=25）
基线：恒选=0.360（C） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.360**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 0.940 | +0.580 | 3.67e-10 | (是) |
| R_a1（阶0，不计） | 0.000 | -0.360 | 1.00e+00 | 否 |
| R_ak（阶0，不计） | 0.000 | -0.360 | 1.00e+00 | 否 |
| R_pair（阶0，不计） | 0.000 | -0.360 | 1.00e+00 | 否 |
| R_lastmention（阶0，不计） | 0.960 | +0.600 | 3.67e-10 | (是) |
| R_firstmention（阶0，不计） | 0.960 | +0.600 | 3.67e-10 | (是) |
| R_instory（阶0，不计） | 0.480 | +0.120 | 1.49e-01 | 否 |
| R_uniq017（阶0，不计） | 0.000 | -0.360 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.000 | -0.360 | 1.00e+00 | 否 |
| CLF（阶0，不计） | 0.960 | +0.600 | 3.67e-10 | (是) |

oracle 一致率=0.920  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'init': 23, 'out': 2}；金标在 instory 选项内=0.960，instory 平均候选数=1.96

### 格 ('con', 'o0_real')（阶 0；dev n=25，dev n=25）
基线：恒选=0.320（D） 随机=.250 只追踪现实(R_real)=1.000 → **最强=1.000**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 0.020 | -0.980 | 1.00e+00 | 否 |
| R_a1（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_ak（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_pair（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| R_lastmention（阶0，不计） | 0.000 | -1.000 | 1.00e+00 | 否 |
| R_firstmention（阶0，不计） | 0.000 | -1.000 | 1.00e+00 | 否 |
| R_instory（阶0，不计） | 0.487 | -0.513 | 1.00e+00 | 否 |
| R_uniq017（阶0，不计） | 0.960 | -0.040 | 1.00e+00 | 否 |
| R_min（参照，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |
| CLF（阶0，不计） | 1.000 | +0.000 | 1.00e+00 | 否 |

oracle 一致率=1.000；金标角色分布={'final': 25}；金标在 instory 选项内=1.000，instory 平均候选数=2.08

### 格 ('loc', 'a1_L')（阶 1；dev n=25，dev n=25）
基线：恒选=0.360（C） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.360**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_a1 | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_ak | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_pair | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_lastmention | 0.000 | -0.360 | 1.00e+00 | 否 |
| R_firstmention | 1.000 | +0.640 | 8.08e-12 | **是** |
| R_instory | 0.467 | +0.107 | 1.49e-01 | 否 |
| R_uniq017 | 0.210 | -0.150 | 9.75e-01 | 否 |
| R_min（参照，不计） | 1.000 | +0.640 | 8.08e-12 | (是) |
| CLF | 1.000 | +0.640 | 8.08e-12 | **是** |

oracle 一致率=1.000；金标角色分布={'init': 25}；金标在 instory 选项内=1.000，instory 平均候选数=2.20

### 格 ('loc', 'a1_M')（阶 1；dev n=25，dev n=25）
基线：恒选=0.280（A） 随机=.250 只追踪现实(R_real)=0.970 → **最强=0.970**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.000 | -0.970 | 1.00e+00 | 否 |
| R_a1 | 0.970 | +0.000 | 8.28e-01 | 否 |
| R_ak | 0.970 | +0.000 | 8.28e-01 | 否 |
| R_pair | 0.970 | +0.000 | 8.28e-01 | 否 |
| R_lastmention | 0.880 | -0.090 | 9.94e-01 | 否 |
| R_firstmention | 0.000 | -0.970 | 1.00e+00 | 否 |
| R_instory | 0.440 | -0.530 | 1.00e+00 | 否 |
| R_uniq017 | 0.210 | -0.760 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.970 | +0.000 | 8.28e-01 | 否 |
| CLF | 0.960 | -0.010 | 8.28e-01 | 否 |

oracle 一致率=0.960；金标角色分布={'final': 24, 'out': 1}；金标在 instory 选项内=0.960，instory 平均候选数=2.20

### 格 ('loc', 'a2_L')（阶 2；dev n=25，dev n=25）
基线：恒选=0.320（A） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.320**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.960 | +0.640 | 2.30e-11 | **是** |
| R_a1 | 0.960 | +0.640 | 2.30e-11 | **是** |
| R_ak | 0.000 | -0.320 | 1.00e+00 | 否 |
| R_pair | 0.000 | -0.320 | 1.00e+00 | 否 |
| R_lastmention | 0.000 | -0.320 | 1.00e+00 | 否 |
| R_firstmention | 0.960 | +0.640 | 2.30e-11 | **是** |
| R_instory | 0.447 | +0.127 | 1.42e-01 | 否 |
| R_uniq017 | 0.210 | -0.110 | 9.39e-01 | 否 |
| R_min（参照，不计） | 0.960 | +0.640 | 2.30e-11 | (是) |
| CLF | 0.960 | +0.640 | 2.30e-11 | **是** |

oracle 一致率=0.960；金标角色分布={'init': 24, 'out': 1}；金标在 instory 选项内=0.960，instory 平均候选数=2.20

### 格 ('loc', 'a2_M')（阶 2；dev n=25，dev n=25）
基线：恒选=0.320（B） 随机=.250 只追踪现实(R_real)=0.000 → **最强=0.320**；CLF dev 5 折 CV=0.960

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init | 0.960 | +0.640 | 2.30e-11 | **是** |
| R_a1 | 0.000 | -0.320 | 1.00e+00 | 否 |
| R_ak | 0.960 | +0.640 | 2.30e-11 | **是** |
| R_pair | 0.000 | -0.320 | 1.00e+00 | 否 |
| R_lastmention | 0.000 | -0.320 | 1.00e+00 | 否 |
| R_firstmention | 0.960 | +0.640 | 2.30e-11 | **是** |
| R_instory | 0.447 | +0.127 | 1.42e-01 | 否 |
| R_uniq017 | 0.210 | -0.110 | 9.39e-01 | 否 |
| R_min（参照，不计） | 0.960 | +0.640 | 2.30e-11 | (是) |
| CLF | 0.960 | +0.640 | 2.30e-11 | **是** |

oracle 一致率=0.960；金标角色分布={'out': 1, 'init': 24}；金标在 instory 选项内=0.960，instory 平均候选数=2.24

### 格 ('loc', 'o0_init')（阶 0；dev n=25，dev n=25）
基线：恒选=0.360（C） 随机=.250 只追踪现实(R_real)=0.010 → **最强=0.360**；CLF dev 5 折 CV=1.000

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 1.000 | +0.640 | 8.08e-12 | (是) |
| R_a1（阶0，不计） | 0.010 | -0.350 | 1.00e+00 | 否 |
| R_ak（阶0，不计） | 0.010 | -0.350 | 1.00e+00 | 否 |
| R_pair（阶0，不计） | 0.010 | -0.350 | 1.00e+00 | 否 |
| R_lastmention（阶0，不计） | 0.040 | -0.320 | 1.00e+00 | 否 |
| R_firstmention（阶0，不计） | 1.000 | +0.640 | 8.08e-12 | (是) |
| R_instory（阶0，不计） | 0.493 | +0.133 | 1.49e-01 | 否 |
| R_uniq017（阶0，不计） | 0.210 | -0.150 | 9.75e-01 | 否 |
| R_min（参照，不计） | 0.010 | -0.350 | 1.00e+00 | 否 |
| CLF（阶0，不计） | 1.000 | +0.640 | 8.08e-12 | (是) |

oracle 一致率=1.000；金标角色分布={'init': 25}；金标在 instory 选项内=1.000，instory 平均候选数=2.12

### 格 ('loc', 'o0_real')（阶 0；dev n=25，dev n=25）
基线：恒选=0.360（C） 随机=.250 只追踪现实(R_real)=0.920 → **最强=0.920**；CLF dev 5 折 CV=0.920

| 规则 | acc | − 最强基线 | p(单侧) | 击穿 |
|---|---|---|---|---|
| R_init（阶0，不计） | 0.000 | -0.920 | 1.00e+00 | 否 |
| R_a1（阶0，不计） | 0.920 | +0.000 | 6.77e-01 | 否 |
| R_ak（阶0，不计） | 0.920 | +0.000 | 6.77e-01 | 否 |
| R_pair（阶0，不计） | 0.920 | +0.000 | 6.77e-01 | 否 |
| R_lastmention（阶0，不计） | 0.920 | +0.000 | 6.77e-01 | 否 |
| R_firstmention（阶0，不计） | 0.000 | -0.920 | 1.00e+00 | 否 |
| R_instory（阶0，不计） | 0.433 | -0.487 | 1.00e+00 | 否 |
| R_uniq017（阶0，不计） | 0.210 | -0.710 | 1.00e+00 | 否 |
| R_min（参照，不计） | 0.920 | +0.000 | 6.77e-01 | 否 |
| CLF（阶0，不计） | 0.920 | +0.000 | 6.77e-01 | 否 |

oracle 一致率=0.920  ⚠ <.95，击穿结论加注「金标可疑」；金标角色分布={'final': 23, 'out': 2}；金标在 instory 选项内=0.920，instory 平均候选数=2.16

**P 切片 dev 击穿清单（计入 阶1–2 共 8 格）**：('con', 'a1_L') R_init acc=0.910 (+0.550)；('con', 'a1_L') R_a1 acc=0.910 (+0.550)；('con', 'a1_L') R_ak acc=0.910 (+0.550)；('con', 'a1_L') R_pair acc=0.910 (+0.550)；('con', 'a1_L') R_lastmention acc=0.920 (+0.560)；('con', 'a1_L') R_firstmention acc=0.920 (+0.560)；('con', 'a1_L') CLF acc=0.920 (+0.560)；('con', 'a2_L') R_init acc=0.940 (+0.500)；('con', 'a2_L') R_a1 acc=0.940 (+0.500)；('con', 'a2_L') R_lastmention acc=1.000 (+0.560)；('con', 'a2_L') R_firstmention acc=1.000 (+0.560)；('con', 'a2_L') CLF acc=1.000 (+0.560)；('con', 'a2_M') R_init acc=0.940 (+0.660)；('con', 'a2_M') R_ak acc=0.940 (+0.660)；('con', 'a2_M') R_lastmention acc=0.960 (+0.680)；('con', 'a2_M') R_firstmention acc=0.960 (+0.680)；('con', 'a2_M') CLF acc=0.960 (+0.680)；('loc', 'a1_L') R_init acc=1.000 (+0.640)；('loc', 'a1_L') R_a1 acc=1.000 (+0.640)；('loc', 'a1_L') R_ak acc=1.000 (+0.640)；('loc', 'a1_L') R_pair acc=1.000 (+0.640)；('loc', 'a1_L') R_firstmention acc=1.000 (+0.640)；('loc', 'a1_L') CLF acc=1.000 (+0.640)；('loc', 'a2_L') R_init acc=0.960 (+0.640)；('loc', 'a2_L') R_a1 acc=0.960 (+0.640)；('loc', 'a2_L') R_firstmention acc=0.960 (+0.640)；('loc', 'a2_L') CLF acc=0.960 (+0.640)；('loc', 'a2_M') R_init acc=0.960 (+0.640)；('loc', 'a2_M') R_ak acc=0.960 (+0.640)；('loc', 'a2_M') R_firstmention acc=0.960 (+0.640)；('loc', 'a2_M') CLF acc=0.960 (+0.640)
击穿格数 = 6 / 8 可判格

## S 切片：其余 19 个任务（探索，不计 P 击穿数；lang=en；dev 1123 题）

| 任务 · 能力 | n(val) | 最强基线 | 最高对象 | acc | 差 | p | 击穿 |
|---|---|---|---|---|---|---|---|
| Ambiguous Story Task · Belief: Beliefs based action/emotions | 49 | 0.408 | CLF_S | 0.347 | -0.061 | 8.5e-01 | 否 |
| Ambiguous Story Task · Intention: Intentions explanations | 50 | 0.420 | S_overlap | 0.470 | +0.050 | 2.4e-01 | 否 |
| Completion of Failed Actions · Intention: Completion of failed actions | 10 | 不可判 | | | | | |
| Discrepant Desires · Desire: Discrepant desires | 10 | 不可判 | | | | | |
| Discrepant Emotions · Emotion: Discrepant emotions | 19 | 不可判 | | | | | |
| Discrepant Intentions · Intention: Discrepant intentions | 23 | 0.304 | S_overlap | 0.478 | +0.174 | 6.0e-02 | 否 |
| Emotion Regulation · Emotion: Emotion regulation | 10 | 不可判 | | | | | |
| Faux-pas Recognition Test · Non-Literal Communication: Faux pas | 285 | 0.404 | S_overlap | 0.467 | +0.063 | 1.8e-02 | 否 |
| Hidden Emotions · Emotion: Hidden emotions | 36 | 0.361 | S_shortest | 0.343 | -0.019 | 6.9e-01 | 否 |
| Hinting Task Test · Intention: Intentions explanations | 46 | 0.435 | CLF_S | 0.391 | -0.043 | 7.7e-01 | 否 |
| Hinting Task Test · Non-Literal Communication: Irony/Sarcasm | 5 | 不可判 | | | | | |
| Knowledge-Attention Links · Knowledge: Knowledge-attention links | 10 | 不可判 | | | | | |
| Knowledge-Pretend Play Links · Knowledge: Knowledge-pretend play links | 15 | 不可判 | | | | | |
| Moral Emotions · Emotion: Moral emotions | 20 | 0.300 | S_longest | 0.675 | +0.375 | 2.6e-04 | **是**（S_longest,S_overlap,CLF_S） |
| Multiple Desires · Desire: Multiple desires | 10 | 不可判 | | | | | |
| Percepts-Knowledge Links · Knowledge: Percepts-knowledge links | 21 | 0.381 | CLF_S | 1.000 | +0.619 | 1.6e-09 | **是**（CLF_S） |
| Persuasion Story Task · Desire: Desires influence on actions | 37 | 0.297 | S_overlap | 0.378 | +0.081 | 1.8e-01 | 否 |
| Persuasion Story Task · Desire: Desires influence on emotions (beliefs) | 13 | 不可判 | | | | | |
| Prediction of Actions · Intention: Prediction of actions | 10 | 不可判 | | | | | |
| Scalar Implicature Test · Knowledge: Information-knowledge links | 95 | 0.305 | S_longest | 0.246 | -0.060 | 9.3e-01 | 否 |
| Strange Story Task · Belief: Beliefs based action/emotions | 17 | 不可判 | | | | | |
| Strange Story Task · Belief: Identity false beliefs | 24 | 0.500 | CLF_S | 0.583 | +0.083 | 2.7e-01 | 否 |
| Strange Story Task · Desire: Desire-action contradiction | 20 | 0.450 | S_overlap | 0.500 | +0.050 | 4.1e-01 | 否 |
| Strange Story Task · Emotion: Mixed emotions | 20 | 0.650 | CLF_S | 0.650 | +0.000 | 6.0e-01 | 否 |
| Strange Story Task · Intention: Intentions explanations | 37 | 0.459 | CLF_S | 0.541 | +0.081 | 2.0e-01 | 否 |
| Strange Story Task · Non-Literal Communication: Involuntary lies | 22 | 0.773 | CLF_S | 0.773 | +0.000 | 6.2e-01 | 否 |
| Strange Story Task · Non-Literal Communication: Irony/Sarcasm | 6 | 不可判 | | | | | |
| Strange Story Task · Non-literal communication: Egocentric lies | 18 | 不可判 | | | | | |
| Strange Story Task · Non-literal communication: Humor | 19 | 不可判 | | | | | |
| Strange Story Task · Non-literal communication: White lies | 21 | 0.619 | CLF_S | 0.714 | +0.095 | 2.5e-01 | 否 |
| Unexpected Outcome Test · Belief: Sequence false beliefs | 45 | 0.356 | S_overlap | 0.311 | -0.044 | 7.8e-01 | 否 |
| Unexpected Outcome Test · Emotion: Atypical emotional reactions | 54 | 0.370 | CLF_S | 0.370 | +0.000 | 5.5e-01 | 否 |
| Unexpected Outcome Test · Emotion: Typical emotional reactions | 46 | 0.348 | S_longest | 0.317 | -0.031 | 6.7e-01 | 否 |

**S 切片 dev：可判 19 格，击穿 2 格。**
