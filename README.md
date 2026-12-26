# 延大校园事务问答助手 · campus-qa

面向延安大学本科生的 RAG 问答助手：**只依据学校官网公开文件回答，并给出处；资料里没有就说没有。**

---

## 一眼看到的状态

| 项 | 现状 |
|---|---|
| 语料 | **7 份**官方公开文件 / 通知 → **96** 个文本块（chunk） |
| 检索 | **BM25 基线**（中文单字 + 二元组，纯 Python）+ **dense**（BGE-small-zh，fastembed 本地）+ **hybrid（RRF）** |
| 生成 | DeepSeek（OpenAI 兼容 `/chat/completions`） |
| 评测集 | **24 题**（19 题可回答 + 5 题应回答“资料中未提及”）+ **同义改写 14 题** |
| 检索基线 | **Hit@1 = 73.7%　Hit@3 = 94.7%　Hit@5 = 100%**（BM25，原题集） |
| 生成基线 | `deepseek-chat`：**19/19** 可回答题人工核对正确；**5/5** 不可回答题正确说“资料中未提及” |
| 界面 | Streamlit 单页（`app.py`） |

> ✅ `.env` 已配置 `DEEPSEEK_API_KEY`（已加入 .gitignore，不提交）。
> 📌 2026-12-26：接入本地向量检索并做了对比实验（见下方“检索对比实验”）。

---

## 快速开始

在 `campus-qa` 目录下（PowerShell）：

```powershell
# 1) 环境（首次；venv 用了 --system-site-packages，numpy/pandas/pypdf 用运行时自带的）
.\.venv\Scripts\python.exe -m src.ingest      # 读 data/raw → 切块 → data/processed/chunks.json
.\.venv\Scripts\python.exe -m src.evaluate    # 跑检索评测（不需要 API key）

# 2) 生成答案（需要 key）
copy .env.example .env                         # 然后编辑 .env，填 DEEPSEEK_API_KEY
.\.venv\Scripts\streamlit.exe run app.py       # 打开 http://localhost:8501

# 3) 可选：带上 LLM 的评测（把答案也写进 results_retrieval.csv）
.\.venv\Scripts\python.exe -m src.evaluate --llm
```

如果要从零重建虚拟环境：

```powershell
python -m venv .venv --system-site-packages
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

---

## 目录结构

```
campus-qa/
├─ app.py                       Streamlit 界面
├─ src/
│  ├─ config.py                路径 + .env 读取
│  ├─ ingest.py                PDF/HTML → 文本 → 切块（chunks.json）
│  ├─ retrieval.py             BM25 检索（tokenize / BM25Index）
│  ├─ dense.py                 本地向量检索（fastembed + BAAI/bge-small-zh-v1.5）
│  ├─ compare_retrieval.py     BM25 / dense / hybrid(RRF) 对比实验
│  ├─ rag.py                   拼 prompt + 调 DeepSeek
│  └─ evaluate.py              Hit@1/3/5 检索评测
├─ data/
│  ├─ raw/                     7 份原文 + sources.csv（来源/日期/URL）
│  ├─ processed/chunks.json    96 个 chunk（带 source/page）
│  ├─ eval/eval_template.csv   24 题评测集（问题/标准答案/证据关键词）
│  ├─ eval/eval_paraphrase.csv 同义改写 14 题（测自然问法）
│  └─ archive/                 旧版《转专业管理办法（2024）》——已移出语料，勿用
├─ docs/
│  └─ plan.md                  3 周计划、待办、下一步
└─ README.md
```

---

## 数据来源

| 文件 | 标题 | 日期 | 用途 |
|---|---|---|---|
| `学籍管理实施细则_2025_物理学院转载.pdf` | 延安大学本科生学籍管理实施细则（2025 年修订）等（延大发〔2025〕22 号，36 页） | 2025-05-06 | 学籍/转专业/推免主力语料 |
| `学士学位授予工作实施细则_修订.html` | 延安大学学士学位授予工作实施细则（修订） | 2025-03-03 | 学位授予 |
| `学籍管理等制度修订通知.html` | 关于印发…（2025 年修订）等制度的通知 | 2025-10-31 | 通知（正文很短） |
| `延河联盟校际共享课程选课通知.html` | 2026-2027 学年秋季学期延河联盟校际共享课程选课通知 | 2026-09-18 | 选课（时效性样例） |
| `校本特色公共选修课选课安排.html` | 2025-2026 学年春季学期校本特色公共选修课选课安排 | 2026-01-19 | 上一学年通知（时效性样例） |
| `研究生学业奖学金评审办法.html` | 延安大学研究生学业奖学金评审办法 | — | 面向研究生（非本科） |
| `经管学院推免办法_2025.html` | 经济与管理学院推免办法（2025 年修订） | — | 仅经管学院 |

完整 URL / 备注见 `data/raw/sources.csv`。

**已剔除**：
- `转专业管理办法_2025.pdf`（实际是 **延大发〔2024〕32 号 · 2024 年修订**）→ 已移到 `data/archive/`，避免与 2025 版冲突；
- 几个附件下载（学籍管理手册摘编版等）返回的是**验证码页面**（HTML 伪装成 PDF）→ 已删除；
- 部分网页附件下载需要验证码，无法入库。

---

## 评测怎么做的

- 24 题来自文档原文：**19 题有答案** + **5 题故意“资料里没有”**（食堂、录取分数线、校长电话、校区、寒假）。
- CSR 列：`id, question, answerable, gold_answer, evidence, source_hint`。
- 检索命中判定：`evidence` 关键词出现在 Top-k 片段里即算命中。
- 结果写 `data/eval/results_retrieval.csv`。

**当前基线**：

```
Hit@1: 14/19 = 73.7%
Hit@3: 18/19 = 94.7%
Hit@5: 19/19 = 100.0%
```

**生成评测（2026-12-24，已跑）**：

- 命令：`.\.venv\Scripts\python.exe -m src.evaluate --llm`
- 模型：`deepseek-chat`；top_k=5；temperature=0.2
- 人工核对：**19/19 可回答题正确**（均带引用）；**5/5 不可回答题回答“资料中未提及”**（未编造）
- 全部 24 个答案写在 `data/eval/results_retrieval.csv` 的 `answer` 列

---

## 检索对比实验（2026-12-26）

**三种检索（同一批 96 个 chunk）**：

- **BM25**：中文单字 + 二元组
- **Dense**：fastembed + `BAAI/bge-small-zh-v1.5`（512 维，本地 ONNX，query 加 BGE 中文指令前缀）
- **Hybrid**：RRF（k=60）融合两者的 top-10

| 题集 | 方式 | Hit@1 | Hit@3 | Hit@5 |
|---|---|---|---:|---:|
| 原 19 题（贴近原文措辞） | BM25 | 14/19 73.7% | 18/19 94.7% | 19/19 100% |
| | dense | 9/19 47.4% | 12/19 63.2% | 14/19 73.7% |
| | hybrid | 11/19 57.9% | 15/19 78.9% | 18/19 94.7% |
| 同义改写 14 题（更自然的问法） | BM25 | 10/14 71.4% | 11/14 78.6% | 12/14 85.7% |
| | dense | 7/14 50.0% | 11/14 78.6% | 11/14 78.6% |
| | hybrid | 9/14 64.3% | 13/14 92.9% | 13/14 92.9% |

**结论**：

- 贴近原文的 19 题上，**BM25 最好**（题目抄了原文的词，词面匹配占优）。
- 换成**同义改写**的 14 题后，**hybrid 的 Hit@3/5 最高（13/14）**，比 BM25 多找回 2 题——向量检索的价值开始显现。
- dense 单独用在这批**又短又具体的规则条文**上还不强（数字、条款编号类，词面匹配更可靠）。
- **下一步**：上更大的 embedding（BGE-M3）、加 rerank 或调融合权重；评测题再扩到 60~100 题。

**复现**：

```powershell
.\.venv\Scripts\python.exe -m src.compare_retrieval
.\.venv\Scripts\python.exe -m src.compare_retrieval --csv data\eval\eval_paraphrase.csv
```

---

## 已知问题 / 下一步

- [x] 在 `.env` 填 `DEEPSEEK_API_KEY`，跑 `python -m src.evaluate --llm`，人工核对答案
- [x] 加 **dense embedding**（BAAI/bge-small-zh-v1.5）→ 与 BM25 对比 Hit@k（见上）
- [ ] 试更大的 embedding（BGE-M3）/ rerank，调 RRF 融合权重
- [ ] 把评测集从 24 题扩到 **60~100 题**
- [ ] 处理“时效性”：旧通知要提示“以最新为准”
- [ ] 研究生奖学金文档可能不适合本科语料 → 考虑移出
- [ ] 加“资料里没有 → 资料中未提及”的生成评测（5 条）—— 防止瞎编
- [ ] 找 10 位同学试用，收集 5 个反馈
- [ ] 写一页案例复盘（见 `docs/plan.md`）

---

## 部署

见 [docs/deploy.md](docs/deploy.md)：Streamlit Community Cloud（免费，GitHub → share.streamlit.io）、自己的云服务器 / Docker、手机“添加到主屏幕”。`Dockerfile` 与 `st.secrets` 支持已备好。

## 注意

- 语料全部是学校官网 **公开信息**，不含个人信息。
- 回答仅供参考，**以学校官方最新发布为准**。
- `.env` 不要提交到 git（已在 `.gitignore`）。
