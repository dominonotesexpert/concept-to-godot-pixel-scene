<div align="center">

# concept-to-godot-pixel-scene (v4.0)

**把一张概念图一键变成可玩、可编辑、充满电影氛围与活物生机的 Godot 4.3+ 2D 像素游戏场景 —— 静帧逼近 0 像素偏差，自动接入高光比电影级昼夜 LUT、柔光窗池与 2D 遮挡投射阴影、像素 Bloom、体积光柱、雨夜水洼实时倒影、生态活物动效、GPU 风动树木与 6-step 水波。**

[![Release: v4.0.0](https://img.shields.io/badge/Version-v4.0.0-f59e0b.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Godot 4.3+](https://img.shields.io/badge/Godot-4.3%2B%20(实测%204.7.2)-478cbf.svg)](https://godotengine.org/)
[![Python 3.10+ Pillow](https://img.shields.io/badge/Python-3.10%2B%20%2B%20Pillow-3776ab.svg)](https://python-pillow.org/)
[![Claude Code & Codex Desktop](https://img.shields.io/badge/Agents-Claude%20Code%20%7C%20Codex%20Desktop-a855f7.svg)](#快速上手codex-桌面版-vs-claude-code)

[English](README.md) | **简体中文** | [日本語](README_JA.md) | [한국어](README_KO.md) | [更新日志 (v4.0.0)](CHANGELOG.md)

<br/>

![Godot 4.7.2 实机演示 —— 静态概念图 0 像素偏差转活态奇幻运河城](docs/media/hero_showcase.gif)

<sub>真实 Godot 4.7.2 GPU 连续实录 —— <b>1 张静态 <code>640×360</code> 概念图 -> <code>0 diff px (100.0%)</code> 精准切入 Godot 4</b> -> 树影风动、运河水波与过桥漫步 -> 连续黄昏→蓝调→深夜与路灯/提灯实机打光 -> 黎明→白昼完整循环 -> 实机拖走钟楼（<code>+226 px</code>，底层石板 0 孔洞）。</sub>

<br/>

[![观看完整 1080p60 演示视频](docs/media/video_poster.jpg)](docs/media/concept-to-godot-pixel-scene-launch.mp4)

<sub>▶️ 点击封面查看 26 秒 1080p60 完整高清实录（<code>docs/media/concept-to-godot-pixel-scene-launch.mp4</code>）。<i>仓库维护提示：将 MP4 直接拖入 GitHub 网页版 README 编辑器，即可自动转为 GitHub 原生内嵌高清播放器。</i></sub>

</div>

---

## 这个 Skill 解决什么痛点？

把一张静态像素概念图做成**真正可玩、可在 Godot 编辑器里自由拖拽修改**的 2D 游戏场景，通常会在三个地方翻车：

1. **AI“假像素”与脏色泥**：肉眼像像素画的 AI 原图，往往藏着十几万种抗锯齿杂色与混合像素（mixel），一进昼夜着色器和法线打光就脏成一团。
2. **动效打地鼠 Bug**：一开水面波动，河岸石头跟着液化闪烁；一开草丛风动，芦苇底下闪出静态重影，石板路也跟着歪。
3. **做完没法编辑**：看似分层，结果一拖走大树或房屋，底下全是黑洞、残留阴影或穿帮孔洞。

**`concept-to-godot-pixel-scene`** 采用严格的 **AI 代理 + 确定性 Python 数学工具链 + Godot 4 硬化配方** 分工：
- **编程代理（Codex Desktop / Claude Code / Antigravity）** 负责视觉拆解、双掩码规划、Godot `.tscn` 组装与多轮真机 QA。
- **16 个纯 Python 3.10+ & Pillow 脚本（`scripts/`）** 锁死全部关键数学不变量与视觉门禁：像素网格准入拦截、OKLab 精确锁色（`≤ 256` 色）、掩码外 `0 px` 零漂移拼接、无孔洞扣图、紧致图集分树、贴图细化水体 SDF、三域互斥防石块抖动、1px 补边 EDT 法线、高光比电影级语义 LUT 烘焙、Godot 静态检查、多轮视觉打磨与交接门禁（`qa_round.py`）、按需文档路由（`ref_route.py`）与像素无损录屏编码（`record_pixel_video.py`）。
- **34 个开箱即用的 Godot 4.3+ 配方（`recipes/godot4/`）** 组装出干净可移植的 `packs/<scene_slug>/Environment.tscn` + 独立物件子场景 `objects/*.tscn`（不硬编码玩家和调试 HUD），完整包含 v4.0 电影级着色器与活物生态脚本，附带 `HOST_INTEGRATION.md` 与 `scenes/PlayableDemo.tscn`。

---

## 真机端到端实测效果（Godot 4.7.2 GPU）

![双高精像素世界实机对比 —— 白昼/黄昏 vs 夜景动态点光源](docs/media/showcase_worlds.png)

### 端到端耗时与实测数据

| 实测代理与模型 | 图像后端模式 | 达标概念图一次成型耗时 | 实测亮点 |
| :--- | :--- | :--- | :--- |
| **Codex 桌面版（`Codex GPT 6.2 Astra Max`）** | **`host_native`（零 API Key 免配置）** | **约 30–40 分钟** | `640×360` 暮色奇幻运河城：**静帧 `0` 差异像素（`100.0%` 精准对齐原图）**，硬地表石板/桥梁 `0 / 197,558 px` 抖动，验收契约 `10/10 PROVEN`，公会钟楼右移 `+226 px`、酒馆左移 `-200 px` 底层石板广场完整无瑕（`0` 偏差）。 |
| **Claude Code（`Claude Opus 5.5 Ex High`）** | **BYOK REST（项目 `.env.local`）** | **约 30–40 分钟** | 一次性跑通多轮剥离、风动树木与草浪、5 档昼夜语义 LUT、Bayer 4×4 屋顶透视遮挡、`0` 静态错误、`0` 密钥泄漏，以及干净宿主工程 drop-in 实机验收。 |

### 1. 静帧逼近 0 像素偏差 & 真正可拖拽编辑（零孔洞）

在 Godot 编辑器里直接拖动**公会钟楼（`+226 px`）**、**酒馆（`-200 px`）**或**垂柳（`+86 px`）**——双掩码零漂移剥离（`object_mask` 保留 100% 内部像素防孔洞，`inpaint_mask` 擦净阴影并修补墙面/石板路）让底图完整如初：

![0 像素偏差与可拖拽物件实机证明](docs/media/proof_0px_and_movable.png)

### 2. 两层氛围架构：256 色语义 LUT + 阶梯式 `Q_fixed` 2D 点光源

绝不用半透明黑膜糊屏幕。1 张共享的 `P × 40` 语义 LUT 让地面、树叶、水面、砖墙、暖光窗和霓虹按各自材质规律平滑过渡，**零重画 1 帧热切换** `Teal Mist`（青雾）、`Winter Frost`（冬霜）等主题；叠加轮廓 EDT 法线与 `Q_fixed` 局部点光源，路灯与窗光在夜色下依然泛出干脆的像素色阶暖光：

![昼夜语义 LUT 与 Q_fixed 局部灯光实机证明](docs/media/proof_day_night_lighting.png)

### 3. 三域严格互斥锁定（石板路/石岸/建筑 `0 px` 绝对静止）

地形底图每个像素只归属一个运动域：`HARD_LOCKED`（石板路、石墙、圆石、桥墩外扩 `≥ 1 px` 护城河，铁律 **`0 px` 静止**）、`OPEN_WATER`（贴图级细化 + 仅对陆地内缩 `1 px`）、`GROUND_FOLIAGE`（草坪与被草包围的野花）；高芦苇整簇连根剥离并留足 `--pad-x 4` 摆动透明边距、同时修补底图（**彻底消灭静态重影**）：

![三域互斥运动隔离实机证明](docs/media/proof_3domain_motion.png)

---

## 快速上手：Codex 桌面版 vs Claude Code

> **通用前置条件**
> - **Python 3.10+** 与 **`Pillow`**（`pip install Pillow`）—— 零 CUDA / PyTorch / 第三方重型 SDK 依赖。
> - **强烈建议顺手安装 `pixelfixer`（自动修复 AI 假像素）**：AI 原图通常是 `1672×941` 等高分假像素（含几十万杂色），提前装好 MIT 开源的 [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer)（`git clone https://github.com/Retro-Diffusion/pixel-art-fixer && pip install -e pixel-art-fixer/python`），Phase 1 脚本会自动抽取修复成标准 `640×360` 像素网格！
> - **Godot 4.3+**（已在 **Godot 4.7.2** `gl_compatibility` 与 `forward_plus` 实机验证），用于运行场景与 Tier-2 真机 GPU 验收。
> - **推荐使用真实目录复制（`cp -R`）而非软链接**：桌面端沙箱（如 Codex Desktop）经常拒绝跨目录追踪软链。

### 方式 A — Codex 桌面版（零 API Key，装完直接用！）

Codex Desktop 本身就是 ChatGPT 桌面版，自带原生生图与修图能力（`host_native` 模式）。**无需配置 `.env.local`，无需 `OPENAI_API_KEY`，也不调用外部 OpenAI Images API！**

1. 将本仓库完整复制到 Codex 全局技能目录（注意：**不要**同时复制到 `~/.codex/skills/` 和 `~/.agents/skills/`，避免重复注册）：
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.codex/skills/concept-to-godot-pixel-scene
   ```
2. 重启或新建一个 Codex Desktop 会话，打开你的空项目文件夹。
3. 直接用 `$concept-to-godot-pixel-scene` 放入一张 `640×360` 概念图（或让 Codex 先按 `references/01-concept-intake-and-peeling.md` 里的提示词模板原生生成一张概念图），并告知其按 **`host_native` 零 API Key 模式**执行即可（如安装了虚拟环境，顺手指定带 `Pillow` 的 Python 路径与 Godot 路径）。

### 方式 B — Claude Code / 命令行代理（项目目录 `.env.local` 配置 BYOK 密钥）

Claude Code CLI 没有内置生图工具，因此 Phase 2 背景修复与精灵表生成会通过 `scripts/image_provider.py` 调用图像接口：

1. 将本仓库复制到 Claude 全局技能目录：
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.claude/skills/concept-to-godot-pixel-scene
   ```
2. **使用 OpenAI 图像接口（默认推荐，原生支持遮罩修复与透明精灵表）**：
   在你的**具体项目文件夹根目录**下创建 `.env.local`（已被 `.gitignore` 忽略，绝不提交）：
   ```bash
   # <你的项目目录>/.env.local
   OPENAI_API_KEY="sk-..."
   ```
3. **如果你想改用 Gemini Banana（Nano Banana / Gemini 图像模型）**：
   需要把 `provider_config.example.json` 复制为项目下的 `provider_config.json`，**自行修改 `default_provider` 与 `task_routing`（`edit` / `sheet` / `reproject`）指向 `gemini_banana`（及所需的 `model` / `base_url`）**，并在项目 `.env.local` 中填入 **`GEMINI_API_KEY`**：
   ```bash
   # <你的项目目录>/.env.local
   GEMINI_API_KEY="AIza..."
   ```
   *(工具链内置 OpenAI 遮罩极性自动翻转、Gemini 边界绿幕/品红去底、SHA-256 磁盘缓存复跑零花费、`--dry-run` 演练与单次运行调用次数上限保护。)*

---

## 开箱即用提示词模板（把概念图丢给 AI 后直接复制）

把你的概念图（例如 `concept.png`）放进一个空项目文件夹，用 **Codex 桌面版** 或 **Claude Code** 打开该目录，直接复制下面对应场景的提示词即可。

### 模板 1（最推荐）—— 你已经有一张概念图（带 Phase 1 人工确认门禁）

> 先过 Phase 1 质检并给你看洗干净的 `640×360` 母版，确认满意后再全自动跑 30–40 分钟生成完整 Godot 4 场景，避免拿脏图白跑。

```text
请使用 `concept-to-godot-pixel-scene` Skill，基于当前目录的 `./concept.png` 生成 Godot 4 像素游戏场景。

运行环境：
- 图像模式：host_native（Codex 桌面版内置生图/修图，零 API Key）
  【如果你用的是 Claude Code，请把上面这行改成：BYOK REST，使用当前目录的 ./.env.local】
- 带 Pillow 的 Python：python3 【如用虚拟环境请填 .venv/bin/python】
- Godot 4 路径：/Applications/Godot.app/Contents/MacOS/Godot 【Windows/Linux 填对应路径】
- 目标档位：640x360（16:9）

第一步（Phase 1 门禁，跑完先停下来给我看）：
1. 运行 `scripts/pixel_clean.py --input ./concept.png --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png` 检查像素网格与色数。
2. 如果因为 AI 原图是高分假像素或缺少 pixelfixer 而触发 CONCEPT_REJECTED，请在当前 Python 环境安装 `Retro-Diffusion/pixel-art-fixer`，将原图抽回标准 640x360 并锁定 ≤160 色，重新跑 Phase 1 直到 CONCEPT_PASS。
3. 把 `work/approved_master.png` 预览图和检测结果发给我确认，等我回复“满意，继续”再进入 Phase 2。

第二步（等我确认后再执行）：
按 v4.0 完整流程跑完 Phase 2–5：双掩码 0 漂移剥离建筑/树木/高芦苇、烘焙 GPU 风动树、6-step 水波（石板与石岸 0px 抖动）、高光比电影级 5 档语义 LUT（`--contrast-profile cinematic`）与柔光窗池/动态灯光、按题材布设 3–5 项活物生态（蒸汽/摆动灯笼/雨丝/鸟群/水洼倒影等）、组装干净可移植的 `packs/<场景名>/Environment.tscn` 与 `scenes/PlayableDemo.tscn`，并跑通 `qa_round.py` 真机 GPU 视觉轮次打磨与 `handover` 交接验收。
```

### 模板 2 —— 确认母版后的一句话全自动启动（或已有真 `640×360` 像素图直接跑）

```text
母版 `work/approved_master.png` 很满意，请直接全自动执行 Phase 2–5：
- 对前景建筑、主树与河岸/广场芦苇做双掩码 0 漂移剥离与无痕底图修补（0 孔洞）；
- 自动接入 GPU 风动树木、6-step 水面波纹（硬地表石块 0px 抖动）、5 档连续昼夜语义 LUT、可独立开关的路灯/窗光与可通行地面/桥梁；
- 交付干净解耦的 `packs/<场景名>/Environment.tscn`（不含硬编码玩家和 HUD）、`HOST_INTEGRATION.md` 与 `scenes/PlayableDemo.tscn`，并完成 Godot 4 真机 GPU 验收与静态检查。
```

### 模板 3 —— 还没有概念图，让 AI 从零画图 + 自动修复 + 建场景

```text
请使用 `concept-to-godot-pixel-scene` Skill（Codex 桌面版请走 host_native 免 Key 模式 / Claude Code 请走项目 .env.local）。
先帮我生成一张 16:9 像素风游戏场景概念图，主题是：【替换成你的场景描述，例如：黄昏时分的奇幻运河广场，左侧哥特公会钟楼、中间翠绿橡树与粉色樱花树、石拱桥横跨运河、右侧酒馆，街道空旷干净、门口无路人遮挡】。
保存为 `./concept.png` 后，立刻跑 Phase 1 `pixel_clean.py --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png`（若未通过请用 pixelfixer 抽回标准 640x360、≤160 色）。
先给我看母版图与质检结果，等我确认满意后再自动跑完 Phase 2–5。
```

---

## 实盘使用必须注意的 5 件事

1. **AI 生图往往不是标准 `640×360` —— 30 秒快速修复过 Phase 1 门禁**：
   - 市面主流 AI 生图模型（ChatGPT / GPT Image / Gemini / Midjourney）直接出的“像素风”几乎都是高分抗锯齿假像素——比如我们实测生成暮色运河城时，原图就是 `1672×941`、含 **`771,061` 种杂色（熵值 `98.34%`）**。
   - `pixel_clean.py --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png` 会在 Phase 1 主动拦截（`CONCEPT_REJECTED`），防止拿脏图浪费 30–40 分钟和修图额度。
   - **如果原图构图已经很满意，3 种最快的修复方式**：
     1. **一劳永逸自动修（推荐）**：在当前 Python 环境里装好 MIT 开源的 [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer)（`git clone https://github.com/Retro-Diffusion/pixel-art-fixer && pip install -e pixel-art-fixer/python`），装完 `pixelfixer` 后 `pixel_clean.py --auto-fix-out` 会全自动抽取还原网格！
     2. **零安装网页一键修**：把原图丢进官方免费网页版 [retrodiffusion.ai/tools/pixel-art-fixer](https://www.retrodiffusion.ai/tools/pixel-art-fixer)（或 [`Tezumie/Image-to-Pixel`](https://github.com/Tezumie/Image-to-Pixel)）抽成真像素网格再喂回给代理。
     3. **一句话让 AI 代理现场修**：看到 `找不到 pixelfixer` 拦截时，直接回复 Codex / Claude Code：**“请在当前虚拟环境安装 Retro-Diffusion/pixel-art-fixer，把这张图抽成标准 640×360 并用 pixel_clean.py 锁定 ≤160 色，重新跑 Phase 1 质检给我确认。”**（我们的运河城正是这样 1 步从 `1672×941 / 771,061 色` 洗成了锐利的 `640×360 / 160 色` `CONCEPT_PASS` 母版！）
   - `640×360` 是 PC 16:9 黄金基准档位（`720p ×2`、`1080p ×3`、`1440p ×4`、`4K ×6` 全整数等宽像素；Steam Deck `1280×800` 为 16:10，保留 16:9 构图时上下留 `40 px` 黑边）。生成概念图时建议加 `quiet empty plaza with NO crowds blocking doorways`，避免路人挡门。
2. **显式指定装好 `Pillow` 的 Python 与 Godot 路径**：
   - macOS/Linux 系统自带 `python3` 通常没有 `Pillow`；如用虚拟环境，在提示词里写明 `.venv/bin/python` 与 Godot 可执行文件路径（如 `/Applications/Godot.app/Contents/MacOS/Godot`）最省心。
3. **Codex 原生修图注意保持 `16:9` 比例**：
   - ChatGPT/Codex 原生生图有时默认输出 `3:2`（`1536×1024`），`scripts/plate_stitch.py` 会自动检测长宽比偏差并报 `aspect_warning`——修图时务必明确要求与底图一致的 `16:9` 构图。
4. **密钥安全与仓库隔离**：
   - `.gitignore` 已屏蔽 `.env.local`、`provider_config.json`、`work/`、`runs/`、`qa/`、`.godot/`；`check_godot_project.py lint` 也会在验收时自动扫描阻止误泄 `sk-*` / `AIza*` 密钥。
5. **定位边界（给你搭好可扩框架，而非黑盒死场景）**：
   - 本 Skill 交付的是**结构干净、可自由二次开发的 Godot 4 场景框架**（`packs/<scene_slug>/Environment.tscn` + `objects/*.tscn` + `HOST_INTEGRATION.md` + 可选 `PlayableDemo.tscn`），自带风动树、水面、昼夜 LUT、局部灯光、立体桥通行与屋顶透视遮挡；具体剧情任务、战斗数值和音频系统保持完全解耦，可直接融入你现有的 Godot 4 游戏工程。

---

## 内置确定性脚本一览（`scripts/`）

| 脚本 | 职责 |
| :--- | :--- |
| `pixel_clean.py` | 两阶段 Phase-1 概念图准入检查、可选 `pixel-art-fixer` 修复、OKLab `≤ 256` 精确锁色与硬二值 Alpha |
| `image_provider.py` | `host_native` 零密钥交接 + `chroma-clean` 精灵表去底 + BYOK REST 客户端（OpenAI / Gemini / 兼容网关）含 SHA-256 缓存与预算上限 |
| `plate_stitch.py` | 零漂移掩码底板拼接（掩码外 `0 px` 变更 + 比例失配告警） |
| `diff_extract.py` | 双掩码（`object_mask` 零孔洞）与多连通域扣图 + `layers.json` 脚底锚点生成 |
| `sheet_slicer.py` | 精灵表切图（`auto` / `grid`）+ 外部全画布图层自动裁边（`layers`） |
| `tree_split.py` | 阔叶树分水岭分簇（`树干 + 内核 + 10-14 叶簇`）与针叶树紧致图集打包（`clump_id < 64`，100% 静帧一致） |
| `edt_normal.py` | 1px 透明补边 Felzenszwalb 2D 精确轮廓 EDT 法线烘焙 |
| `water_sdf.py` | 贴图细化水面 `shore_sdf.png` 烘焙（`--refine-plate --erode-px 1 --debug-overlay`），彻底杜绝河岸石头闪烁 |
| `terrain_motion_masks.py` | 三域互斥分割（`HARD_LOCKED` / `OPEN_WATER` / `GROUND_FOLIAGE`）+ 补边完整剥草去重影（`peel-clump --pad-x 4`） |
| `lut_builder.py` | 8 材质角色 × 5 情绪 OKLab 语义 LUT（支持 `--contrast-profile cinematic` 高光比夜景与 `cinematic_noir`/`rainy_neon`/`amber_hearth` 主题一键切换）与 8 路独立自发光索引贴图烘焙 |
| `contact_sheet.py` | 4 倍品红/青色棋盘孔洞质检图、叶簇假色图与 A/B 差异热力图 |
| `check_godot_project.py` | Godot 4.3+ 静态检查（摇摆草边距、`1:1` 默认相机、零密钥泄漏、`ref_route.py` 规则指引）、干净宿主 `install-pack`、Tier-2 GPU 验收（含 `--sweep` 光照扫描）与 `verify-acceptance` 门禁 |
| `qa_round.py` | v4.0 视觉迭代打磨引擎：自动生成 `rNN/sheet.png` + `vs-prev.png`，量化明暗对比度与 16×9 画面动态覆盖率（`motion_cover`），区分 `GATE` 与 `ADVICE`，维护 `ROUND_LOG.md` 并执行 `handover` 唯一交接门禁 |
| `ref_route.py` | v4.0 按题材与阶段文档路由器（减少上下文浪费，并将 lint/QA 警告精准指向对应规则章节） |
| `record_pixel_video.py` | v4.0 偶数倍整数放大（`×2`/`×4`）/ `yuv444p` 像素无损 MP4 & GIF 录屏编码器，内置首尾帧无缝循环（`SEAM_EXACT`/`SEAM_OK`）与步进节奏（`CADENCE_OK`）检测 |

### v4.0 电影氛围与活物生态配方（`recipes/godot4/`）
- **高光比灯光与后处理**：无核平顶柔光窗池（`soft = true`）、椭圆光池 `aspect`、10 步 2D 遮挡投射阴影（`occluder_texture`）、暖色 GI 反弹溢光、5 FPS 步进灯火闪烁（`world_light_manager.gd`），以及像素安全阶梯 Bloom 与压暗框景后处理（`pixel_bloom_grade.gdshader`）。
- **体积光、水洼倒影与景深雾**：像素阶梯体积光柱/探照灯/电车头灯光锥（`volumetric_light_shaft.gdshader`）、免 SubViewport 实时屏幕镜像雨夜水洼反射+雨滴涟漪（`puddle_reflection.gdshader`）、图层空间刚性空气雾（`depth_haze_band.gdshader`）。
- **生态活物与叙事动态**：连贯暖光蒸汽烟雾柱（`coherent_steam.gd`）、二阶弹簧滞后摆动灯笼与随行点光（`hanging_sway_prop.gd`）、悬链波浪晾衣绳/旗帜（`wave_cloth_line.gd`）、双景深带水花雨丝与仅限光柱内显现的浮尘（`ambient_weather_rain.gd`）、栖息/惊飞鸟群与鱼群（`ambient_critters.gd`）、循环对齐的电车/小船/探照灯巡航载具（`transit_mover.gd`）。

---

## 运行离线单元测试（零 API 花费）

全部 18 项离线测试覆盖原有全部能力 + v4.0 高光比 LUT、`qa_round.py` 视觉轮次与交接门禁、`ref_route.py` 路由、`record_pixel_video.py` 循环/节奏校验与全部新增 Godot 着色器静态 Lint：

```bash
python3 tests/test_toolkit.py
```

## 更新日志与开源协议

完整版本演进详见 [CHANGELOG.md](CHANGELOG.md)；采用 MIT License，详见 [LICENSE](LICENSE) 与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
