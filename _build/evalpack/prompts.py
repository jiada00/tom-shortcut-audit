"""提示词模板集中处（哈希进 manifest）。被测：同提示、非思考、贪心解码（风格照 exp007/009，中文选择题措辞对齐 lora USER_D）。"""

# ---- 中文选择题（CMMLU）----
CMMLU = ("请回答下面的单项选择题。只输出所选选项的字母（A、B、C 或 D），不要输出任何其他文字。\n\n"
         "【题目】\n{q}\nA. {A}\nB. {B}\nC. {C}\nD. {D}\n\n你的答案（只写一个字母）：")

# ---- GSM8K ----
GSM8K = ("请解答下面的数学应用题。先用几句话简要写出解题过程，最后一行写「答案：数字」"
         "（只写阿拉伯数字，不带单位和其他文字）。\n\n【题目】\n{q}\n\n你的回答：")

# ---- 英文多选（SimpleToM / FANToM belief / Hi-ToM），英文同义于 USER_D ----
EN_MC = ("Read the following material and answer the question. Output only the letter of the chosen option "
         "({letters}), with no other text.\n\n[Material]\n{story}\n\n[Question]\n{question}\n{options}\n\n"
         "Your answer (one letter only):")

# Hi-ToM 官方说明段（原数据 prompt 末尾的 Note，逐字不改）在 freeze.py 中从数据取出，放进 {story}。

# ---- ToMi 自由作答（答案是一个容器/地点名）----
EN_OPEN = ("Read the following story and answer the question. Output only the answer itself "
           "(the name of one location or container), with no other text.\n\n[Story]\n{story}\n\n"
           "[Question]\n{question}\n\nYour answer:")

# ---- FANToM 是/否 ----
EN_YN = ("Read the following conversation and answer the question. Output only \"yes\" or \"no\", "
         "with no other text.\n\n[Conversation]\n{story}\n\n[Question]\n{question}\n\nYour answer (yes or no):")

# ---- 解码建议（与后端无关）----
GEN_LETTER = {"max_tokens": 8, "temperature": 0.0, "enable_thinking": False}
GEN_OPEN = {"max_tokens": 16, "temperature": 0.0, "enable_thinking": False}
GEN_YN = {"max_tokens": 8, "temperature": 0.0, "enable_thinking": False}
GEN_GSM = {"max_tokens": 512, "temperature": 0.0, "enable_thinking": False}
