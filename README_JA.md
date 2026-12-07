<div align="center">

# concept-to-godot-pixel-scene (v4.0)

**1枚のコンセプトアートから、プレイ可能でエディタ編集できる映画調の Godot 4.3+ 2D ドット絵ゲームシーンを自動生成 —— 静止フレーム ~0px 誤差ロック、高コントラスト映画調 OKLab LUT、ソフト窓光＋2D 遮蔽シャドウ＋ピクセルブルーム、ボリュメトリック光柱、雨夜の水たまりリアルタイム鏡面反射、生き物・環境モーション、GPU 風揺れ樹木、6-step 水面波紋まで一括構築。**

[![Release: v4.0.0](https://img.shields.io/badge/Version-v4.0.0-f59e0b.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Godot 4.3+](https://img.shields.io/badge/Godot-4.3%2B%20(検証済%204.7.2)-478cbf.svg)](https://godotengine.org/)
[![Python 3.10+ Pillow](https://img.shields.io/badge/Python-3.10%2B%20%2B%20Pillow-3776ab.svg)](https://python-pillow.org/)
[![Claude Code & Codex Desktop](https://img.shields.io/badge/Agents-Claude%20Code%20%7C%20Codex%20Desktop-a855f7.svg)](#クイックスタートcodex-desktop-vs-claude-code)

[English](README.md) | [简体中文](README_CN.md) | **日本語** | [한국어](README_KO.md) | [更新履歴 (v4.0.0)](CHANGELOG.md)

<br/>

![Godot 4.7.2 実機ショーケース — 静止コンセプト PNG から動くトワイライト運河都市へ](docs/media/hero_showcase.gif)

<sub>Godot 4.7.2 実機 GPU キャプチャ —— <b>1枚の静止 <code>640×360</code> コンセプト PNG → <code>0 diff px (100.0%)</code> Godot 4 ロック</b> → GPU 風揺れ樹木・運河の波紋・歩行可能な石橋 → 連続した夕暮れ→ブルーアワー→夜＋街灯＆携帯ランタン動的ライティング → 夜明け→昼サイクル → ギルドハウスをエディタで <code>+226 px</code> ドラッグ移動（背景石畳の破綻・穴 <code>0</code>）。</sub>

<br/>

[![1080p60 フル動画を見る](docs/media/video_poster.jpg)](docs/media/concept-to-godot-pixel-scene-launch.mp4)

<sub>▶️ 上のサムネイルをクリックして 26 秒・1080p60 の実機ショーケース動画（<code>docs/media/concept-to-godot-pixel-scene-launch.mp4</code>）を確認できます。</sub>

</div>

---

## この Skill が解決する課題

静止画のコンセプトアートを **「実際に遊べて、Godot エディタ上でオブジェクトを自由に動かせる」** 2D ピクセルアートシーンへ変換する際、通常の手法では次の 3 点で破綻します：

1. **AI 生成の「偽ピクセル」と色の濁り**：一見ドット絵に見える AI 出力も、実態は `100,000+` 色が混ざった非整数ミクセル画像であることが多く、昼夜シェーダーや法線ライティングで画面が泥のように濁ります。
2. **モーション干渉（モグラ叩きバグ）**：水面を揺らすと川岸の石まで液体のように歪み、葦を揺らすと背景に残像（ゴースト）が残って石畳までぐにゃぐにゃ動いてしまいます。
3. **再利用できない 1 枚絵出力**：木や建物を少し移動しただけで、背後に真っ黒な穴や影の残骸・欠けた壁が露出します。

**`concept-to-godot-pixel-scene`** は、**AI エージェント + 決定論的 Python 数学ツール群 + Godot 4 硬化レシピ** の厳格な分業でこれらを根本解決します：
- **コーディングエージェント（Codex Desktop / Claude Code / Antigravity）**：シーンの視覚分解、デュアルマスク戦略、Godot `.tscn` 組み立て、反復ビジュアル QA を担当。
- **16 本の純 Python 3.10+ & Pillow スクリプト（`scripts/`）**：ピクセルグリッド検収、OKLab パレット固定（`<= 256` 色）、マスク外 `0 px` ドリフト合成、穴なしオブジェクト抽出、タイトアトラス樹木分割、陸地侵食ウォーター SDF、3 ドメイン排他モーションロック、1px 余白付き EDT 法線、標準＆シネマティック LUT ベイク、Godot 静的リント、反復ルックラウンド（`qa_round.py`）、オンデマンド参照ルーティング（`ref_route.py`）、ドット劣化ゼロ動画/GIF 書き出し（`record_pixel_video.py`）を決定論的に処理。
- **34 個の Godot 4.3+ ドロップインレシピ（`recipes/godot4/`）**：ハードコードされたプレイヤーやデバッグ HUD を含まないクリーンな `packs/<scene_slug>/Environment.tscn` + 個別パーツ `objects/*.tscn`（v4.0 シネマティックシェーダー＆環境エコシステム同梱）と、任意の `scenes/PlayableDemo.tscn` を構築。

---

## 実機エンドツーエンド検証（Godot 4.7.2 GPU）

![2大スタジオシーン実機比較 — 昼・夕景 vs 夜の動的ポイントライト](docs/media/showcase_worlds.png)

### ワンショット構築時間と実測値

| 検証済みエージェント＆モデル | 画像バックエンド | 合格コンセプトからの構築時間 | 実測ハイライト |
| :--- | :--- | :--- | :--- |
| **Codex Desktop (`Codex GPT 6.2 Astra Max`)** | **`host_native`（API キー不要）** | **約 30〜40 分** | `640×360` トワイライト運河都市：**静止フレーム差分 `0 px`（`100.0%` 完全一致）**、硬質石畳・橋の揺れ `0 / 197,558 px`、受入チェック `10/10 PROVEN`、ギルドハウス（`+226 px`）＆酒場（`-200 px`）移動時も補修済み広場と `0` 誤差。 |
| **Claude Code (`Claude Opus 5.5 Ex High`)** | **BYOK REST (`.env.local`)** | **約 30〜40 分** | 多段剥離・GPU 風揺れ樹木・草原波打ち・5 段階昼夜 LUT・Bayer 4×4 屋根透過・リントエラー `0`・秘密鍵漏洩 `0`・クリーンなホストプロジェクト組込検証を全自動通過。 |

### 1. ~0px 静止忠実度 ＆ エディタでの自由移動（穴・破綻ゼロ）

Godot エディタ上で **ギルドハウス（`+226 px`）**、**酒場（`-200 px`）**、**枝垂れ柳（`+86 px`）** をそのままドラッグ可能。デュアルマスク剥離（`object_mask` と `inpaint_mask` の分離）により背面の壁・石畳・影を完全に修復します：

![0px 静止忠実度とオブジェクト移動の証明](docs/media/proof_0px_and_movable.png)

### 2. 二層アトモスフィア：256 色セマンティック LUT + 階段状 `Q_fixed` 2D ライト

画面全体を灰青色に潰すだけの単純な乗算は行いません。1 枚の `P × 40` セマンティック LUT が素材ロール（地面・植生・水・石造・暖色発光・ネオン）ごとに独立した色カーブを描き、**絵を 1 ピクセルも描き直さずに 1 フレームでバイオーム/天候テーマを切替**。さらに `Q_fixed`＋EDT 法線のローカル光源が壁や石畳をくっきりしたピクセル帯で照らし出します：

![昼夜セマンティック LUT と段階的 Q_fixed ライティング](docs/media/proof_day_night_lighting.png)

### 3. 3 ドメイン排他モーションロック（石・建物の揺れ `0 px`）

地面プレートの全ピクセルを厳密に 1 つの所有者へ排他分類：`HARD_LOCKED`（石畳・壁・橋＋`>= 1 px` 保護帯 → **`0 px` 不動保証**）、`OPEN_WATER`（プレート細化＋陸地側 `1 px` 侵食）、`GROUND_FOLIAGE`（草地・花）。背の高い葦や草むらは `--pad-x 4` の揺れ余白付きで完全剥離＆下地修復するため、**静止残像ゴーストが発生しません**：

![3 ドメイン排他モーション分離の実証](docs/media/proof_3domain_motion.png)

---

## クイックスタート：Codex Desktop vs Claude Code

> **共通の前提環境**
> - **Python 3.10+** ＋ **`Pillow`**（`pip install Pillow`）—— PyTorch / CUDA 等の重い依存は不要です。
> - **AI 生成コンセプトアートを使う場合の強く推奨**：MIT の [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer) を導入しておくと（`git clone https://github.com/Retro-Diffusion/pixel-art-fixer && pip install -e pixel-art-fixer/python`）、`scripts/pixel_clean.py` が高解像度・ぼやけた AI 画像から自動でクリーンな `640×360` ドットグリッドを抽出します。
> - **Godot 4.3+**（**Godot 4.7.2** `gl_compatibility` / `forward_plus` 検証済み）
> - **シンボリックリンクではなく実ディレクトリコピー（`cp -R`）を推奨**：サンドボックス化されたデスクトップエージェントが `scripts/`・`recipes/`・`references/` を確実に読めるようにするためです。

### Option A — Codex Desktop（API キー不要・そのまま動作！）

Codex Desktop（ChatGPT Desktop）は画像生成・編集機能を内蔵しているため（`host_native` モード）、**`.env.local` や `OPENAI_API_KEY`、外部 Images API 課金は一切不要です。**

1. 本リポジトリを Codex の個人スキルフォルダへコピー（重複登録を避けるため、`~/.codex/skills/` と `~/.agents/skills/` の両方には置かないでください）：
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.codex/skills/concept-to-godot-pixel-scene
   ```
2. Codex Desktop で空の作業フォルダを開き、新しいセッションを開始します。
3. `$concept-to-godot-pixel-scene` を呼び出し、**`host_native` モード** を指定してコンセプト画像を渡してください（下のテンプレートをそのままコピペできます）。

### Option B — Claude Code / ヘッドレス CLI（`.env.local` による BYOK）

Claude Code CLI には内蔵画像生成がないため、Phase 2 の背景修復とスプライト生成は `scripts/image_provider.py` 経由で自身の API キーを使用します：

1. 本リポジトリを Claude の個人スキルフォルダへコピー：
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.claude/skills/concept-to-godot-pixel-scene
   ```
2. **シーン作成用ワークスペースのルート**に `.gitignore` 対象の **`.env.local`** を作成し、OpenAI API キーを記入：
   ```bash
   # <your_project_folder>/.env.local  （絶対にコミットしないでください！）
   OPENAI_API_KEY="sk-..."
   ```
3. **Google Gemini（"Nano Banana"）を使いたい場合**：
   `provider_config.example.json` を `provider_config.json` としてコピーし、`default_provider` と `task_routing` を `"gemini_banana"` へ変更して `.env.local` に `GEMINI_API_KEY="AIza..."` を設定してください（SHA-256 キャッシュにより再実行は `$0`、呼び出し回数上限ガード付き）。

---

## コピペで使えるプロンプトテンプレート

空のプロジェクトフォルダにコンセプト画像（例：`concept.png`）を置き、**Codex Desktop** または **Claude Code** で開いて以下を貼り付けるだけで開始できます。

### テンプレート 1（最推奨）— コンセプト画像が手元にある場合（Phase 1 確認ゲート付き）

> 30〜40 分のフル生成に入る前に、Phase 1 で綺麗に整えた `640×360` マスター画像を目視確認できます。

```text
このワークスペースの `./concept.png` に対して `concept-to-godot-pixel-scene` スキルを実行してください。

環境設定:
- 画像モード: host_native（Codex Desktop 内蔵の画像ツールを使用・API キー不要）
  [Claude Code の場合はこちらに置換: BYOK REST（./.env.local を使用）]
- Pillow 入り Python: python3   [仮想環境がある場合は .venv/bin/python を指定]
- Godot 4 実行ファイル: /Applications/Godot.app/Contents/MacOS/Godot   [または godot4]
- 目標解像度ティア: 640x360 (16:9)

Step 1（Phase 1 検収ゲート — 完了後に一度停止して確認させてください）:
1. `scripts/pixel_clean.py --input ./concept.png --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png` を実行。
2. AI 原画が高解像度/ぼやけや pixelfixer 不在で CONCEPT_REJECTED になった場合、現行 Python 環境に `Retro-Diffusion/pixel-art-fixer` を導入して真の 640x360 グリッド（OKLab <=160 色）を抽出し、CONCEPT_PASS まで Phase 1 を再実行。
3. `work/approved_master.png` と検収メトリクスを私に提示し、OK が出るまで Phase 2 へ進まないでください。

Step 2（「OK、続行」と返信した後）:
v4.0 の Phase 2〜5 を一気通貫で実行：主要建物・樹木・高い葦をマスク外 0px ドリフトで剥離修復、GPU 風揺れ樹木、6-step 水波（石畳・岸石 0px 揺れ）、高コントラスト映画調 5 段階 LUT（`--contrast-profile cinematic`）＋ソフト窓光/動的ライト＋シーンに合う 3〜5 種の環境エコシステム（蒸気・揺れるランタン・雨・鳥魚・水たまり反射など）を組み込み、クリーンな `packs/<slug>/Environment.tscn` と `scenes/PlayableDemo.tscn` を出力して、`qa_round.py` の実機 GPU ルックラウンドと `handover` を完了してください。
```

### テンプレート 2 — マスター承認後の全自動ワンショット実行

```text
`work/approved_master.png` は問題ありません！`concept-to-godot-pixel-scene` (v4.0) で Phase 2〜5 を最後まで自動実行してください：
- 前景の建物・メイン樹木・岸辺の葦をデュアルマスク 0px ドリフト（穴 0）で剥離＆背景修復。
- GPU 風揺れ樹木、6-step 水面波紋（硬質石畳 0px 揺れ）、高コントラスト 5 段階昼夜 LUT、ソフト窓光＆切替可能な街灯/窓明かり、シーンに合った活物・環境エフェクト、歩行可能な地面・橋を接続。
- プレイヤー/HUD を混入させない再利用可能な `packs/<slug>/Environment.tscn`、`HOST_INTEGRATION.md`、`scenes/PlayableDemo.tscn` を納品し、Godot 4 実機 GPU QA・`qa_round.py handover`・静的リントをすべて通過させてください。
```

### テンプレート 3 — コンセプトアート生成からゼロベースで開始

```text
このワークスペースで `concept-to-godot-pixel-scene` を使用してください（Codex Desktop は host_native / Claude Code は .env.local）。
まず 16:9 のピクセルアート・コンセプト画像を生成してください。テーマ：【ここにシーン内容を入力。例：「黄昏のヨーロッパ風運河広場、左手にゴシック時計台ギルドハウス、中央に緑のオークと桜の木、石造アーチ橋、右手に酒場、入口を塞ぐ人混みのない静かな石畳」】
`./concept.png` として保存後、すぐに Phase 1 `pixel_clean.py --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png` を実行し（必要に応じて pixelfixer を使用）、合格した 640x360 マスター画像と結果を見せてください。私の OK を待ってから Phase 2〜5 を開始してください。
```

---

## 実行前に知っておきたい 5 つの注意点

1. **AI 生成画像はそのままでは真の `640×360` ではない（Phase 1 で 30 秒修復）**：
   - 主要な AI 画像生成モデルの出力は高解像度のアンチエイリアス偽ドット絵になりがちです（実測例：`1672×941`・`771,061` 色）。Phase 1 は意図的に `CONCEPT_REJECTED` で停止して手戻りを防ぎます。`Retro-Diffusion/pixel-art-fixer`（ローカル導入または無料 Web 版 [retrodiffusion.ai/tools/pixel-art-fixer](https://www.retrodiffusion.ai/tools/pixel-art-fixer)）で真のドットグリッドへ抽出してから進めてください。
   - `640×360` は PC 16:9 の黄金解像度です（`720p ×2`、`1080p ×3`、`1440p ×4`、`4K ×6` の完全整数倍）。
2. **`Pillow` 入り Python と Godot 実行パスを明記する**：
   - macOS / Linux のシステム `python3` には `Pillow` が入っていない場合が多いため、仮想環境パスと Godot パスをプロンプトで明示するのが確実です。
3. **Codex 内蔵編集のアスペクト比（`16:9` 維持）**：
   - 一部の画像編集ツールは `16:9` 入力でも `3:2`（`1536×1024`）を返すことがあります。`scripts/plate_stitch.py` が自動で `aspect_warning` を検知します。
4. **API キーの保護と `.gitignore`**：
   - `.env.local`・`provider_config.json`・`work/`・`runs/`・`qa/`・`.godot/` は `.gitignore` 済み。さらに `check_godot_project.py lint` が生成プロジェクト内の誤混入キー（`sk-*`, `AIza*`）を自動スキャンします。
5. **納品範囲（ゲーム本体と綺麗に分離）**：
   - 出力されるのは拡張しやすい環境フレームワーク（`packs/<scene_slug>/Environment.tscn` + `objects/*.tscn` + `HOST_INTEGRATION.md` + `scenes/PlayableDemo.tscn`）であり、ストーリー・戦闘・UI・サウンドは既存ゲーム側と疎結合に保たれます。

---

## 同梱の決定論的 Python ツール群（`scripts/` 全 16 本）

| スクリプト | 役割 |
| :--- | :--- |
| `pixel_clean.py` | 2 段階 Phase-1 コンセプト検収（`640×360` / `480×270`）、`pixel-art-fixer` 自動復旧、OKLab パレット固定（`<= 256` 色）、二値 Alpha 化 |
| `image_provider.py` | `host_native` ゼロキー連携 ＋ `chroma-clean` 透過整理 ＋ BYOK REST クライアント（OpenAI / Gemini / 互換ゲートウェイ、SHA-256 キャッシュ＆上限管理） |
| `plate_stitch.py` | ゼロドリフト・マスク合成（マスク外 `0 px` 変化 ＋ アスペクト比異常診断） |
| `diff_extract.py` | デュアルマスク（`object_mask` 穴ゼロ）抽出 ＋ `layers.json` 足元アンカー自動生成 |
| `sheet_slicer.py` | スプライトシート自動分割（`auto` / `grid`）＋ 外部フルキャンバス・レイヤー自動トリミング（`layers`） |
| `tree_split.py` | 広葉樹ウォーターシェッド分割（幹＋内部＋10〜14 葉塊）＆針葉樹タイトアトラス生成（`clump_id < 64`、静止一致 100%） |
| `edt_normal.py` | 1px 透明パディング付き Felzenszwalb 2D 厳密 EDT 輪郭法線マップ生成 |
| `water_sdf.py` | プレート細化 `shore_sdf.png` 生成（`--refine-plate --erode-px 1 --debug-overlay`）で岸辺石のちらつき `0 px` 化 |
| `terrain_motion_masks.py` | 3 ドメイン排他分割（`HARD_LOCKED` / `OPEN_WATER` / `GROUND_FOLIAGE`）＋ 余白付き草むら剥離（`peel-clump --pad-x 4`） |
| `lut_builder.py` | 8 ロール × 5 時間帯 OKLab セマンティック LUT（`--contrast-profile standard\|cinematic` ＋ `cinematic_noir`/`rainy_neon`/`amber_hearth` 即時切替）＆ 8 系統独立発光インデックス生成 |
| `contact_sheet.py` | 4 倍マゼンタ/シアン市松ピンホール検収図、葉塊フォールスカラー図、A/B 差分ヒートマップ |
| `check_godot_project.py` | Godot 4.3+ 静的リント（余白・`1:1` カメラ・鍵漏洩・`ref_route.py` 案内）、`TileMapLayer` 変換、ホスト `install-pack`、Tier-2 GPU QA（`--sweep`）、`verify-acceptance` |
| `qa_round.py` | **v4.0** 反復ビジュアル・ルックラウンド：`rNN/sheet.png`＋`vs-prev.png` 生成、明暗構造と 16×9 GPU `motion_cover` 計測、`GATE`/`ADVICE` 分離、`ROUND_LOG.md` 記録、`handover` 承認ゲート |
| `ref_route.py` | **v4.0** シーン種別＆フェーズ別オンデマンド参照ルーター（コンテキスト節約＆警告コードから該当ルールへ直結） |
| `record_pixel_video.py` | **v4.0** 偶数倍整数拡大（`×2`/`×4`）または `yuv444p` によるドット劣化ゼロ MP4 & GIF エンコーダー（ループ継ぎ目 `SEAM_EXACT`/`SEAM_OK`・歩調 `CADENCE_OK` 検査付き） |

### v4.0 シネマティック演出＆生き物エコシステム・レシピ（`recipes/godot4/` 全 34 ファイル）
- **ライティング＆ポスト処理**：フラットトップの柔らかな窓光プール（`soft = true`）、楕円光 `aspect`、10 ステップ 2D 遮蔽レイマーチ影（`occluder_texture`）、暖色 GI バウンス、段階的ゆらぎ（`world_light_manager.gd`）、量子化ピクセルブルーム＆周辺減光グレード（`pixel_bloom_grade.gdshader`）。
- **大気表現＆水面反射**：段階的ピクセル・ゴッドレイ／サーチライト／列車ヘッドライト（`volumetric_light_shaft.gdshader`）、SubViewport 不要のリアルタイム画面ミラー水たまり＋雨粒波紋（`puddle_reflection.gdshader`）、奥行き別リジッド空気遠近フォグ（`depth_haze_band.gdshader`）。
- **生き物＆環境モーション**：先細りの連続ピクセル蒸気（`coherent_steam.gd`）、2 次減衰振り子の揺れるランタン＆連動ライト（`hanging_sway_prop.gd`）、懸垂線ウェーブの洗濯物・旗（`wave_cloth_line.gd`）、2 層雨筋＋水しぶき＋光柱内ダスト（`ambient_weather_rain.gd`）、留まり＆飛び立つ鳥群・魚群（`ambient_critters.gd`）、ループ同期の路面電車・小舟・サーチライト（`transit_mover.gd`）。

---

## オフライン単体テスト（API 課金 `$0`）

全 18 テスト（BYOK モック、`host_native` ゼロキー連携、`chroma-clean`、`0 px` 合成、`tree_split` 静止 100% 一致、EDT 法線対称性、`Q_fixed` ゼロライト安全性、3 ドメイン分離、2 段階検収自動修復、ホスト導入、v4.0 シネマティック LUT コントラスト、`qa_round.py`、`ref_route.py`、`record_pixel_video.py`、v4.0 全シェーダー静的リント）を実行：

```bash
python3 tests/test_toolkit.py
```

## 更新履歴・ライセンス

詳細なバージョン履歴は [CHANGELOG.md](CHANGELOG.md) をご覧ください。MIT License — 詳細は [LICENSE](LICENSE) および [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) を参照してください。
