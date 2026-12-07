<div align="center">

# concept-to-godot-pixel-scene (v4.0)

**단 한 장의 컨셉 아트를 플레이 가능하고 에디터에서 자유롭게 편집할 수 있는 시네마틱 Godot 4.3+ 2D 픽셀아트 게임 씬으로 변환 — 정지 프레임 ~0px 오차 락, 고대비 시네마틱 OKLab LUT, 소프트 창문 빛 + 2D 차폐 그림자 + 픽셀 블룸, 볼류메트릭 갓레이, 비 오는 밤 물웅덩이 실시간 반사, 생동감 있는 환경 모션, GPU 바람 나무, 6-step 수면 물결까지 일괄 구축.**

[![Release: v4.0.0](https://img.shields.io/badge/Version-v4.0.0-f59e0b.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Godot 4.3+](https://img.shields.io/badge/Godot-4.3%2B%20(검증%204.7.2)-478cbf.svg)](https://godotengine.org/)
[![Python 3.10+ Pillow](https://img.shields.io/badge/Python-3.10%2B%20%2B%20Pillow-3776ab.svg)](https://python-pillow.org/)
[![Claude Code & Codex Desktop](https://img.shields.io/badge/Agents-Claude%20Code%20%7C%20Codex%20Desktop-a855f7.svg)](#빠른-시작codex-desktop-vs-claude-code)

[English](README.md) | [简体中文](README_CN.md) | [日本語](README_JA.md) | **한국어** | [업데이트 로그 (v4.0.0)](CHANGELOG.md)

<br/>

![Godot 4.7.2 실기 쇼케이스 — 정지 컨셉 PNG에서 살아 움직이는 황혼 운하 도시로](docs/media/hero_showcase.gif)

<sub>실제 Godot 4.7.2 GPU 캡처 —— <b>정지 <code>640×360</code> 컨셉 PNG 1장 → <code>0 diff px (100.0%)</code> Godot 4 정밀 락</b> → GPU 바람 나무·운하 물결·보행 가능한 돌다리 → 연속 황혼→블루아워→야간 + 가로등 및 휴대 랜턴 동적 조명 → 새벽→주간 순환 → 에디터에서 길드하우스 <code>+226 px</code> 드래그 이동(바닥 돌길 구멍 <code>0</code>).</sub>

<br/>

[![1080p60 풀 쇼케이스 영상 보기](docs/media/video_poster.jpg)](docs/media/concept-to-godot-pixel-scene-launch.mp4)

<sub>▶️ 위 썸네일을 클릭하면 26초 1080p60 풀 실기 데모 영상(<code>docs/media/concept-to-godot-pixel-scene-launch.mp4</code>)을 확인할 수 있습니다.</sub>

</div>

---

## 이 Skill이 해결하는 문제

정적인 컨셉 아트를 **실제로 플레이하고 Godot 에디터에서 오브젝트를 자유롭게 배치·수정할 수 있는 2D 픽셀아트 게임 씬**으로 만들 때, 기존 방식은 보통 세 가지 벽에 부딪힙니다.

1. **AI의 "가짜 픽셀"과 탁한 색상**: 겉보기에 도트처럼 보이는 AI 이미지도 실제로는 `100,000+`개 색상이 섞인 비정수 믹셀(mixel)인 경우가 많아, 낮/밤 셰이더나 노멀 조명에 넣으면 화면이 지저분하게 뭉개집니다.
2. **모션 간섭(두더지 잡기 버그)**: 수면에 물결을 넣으면 강가 돌까지 액체처럼 일렁이고, 갈대를 흔들면 배경에 정적 잔상(고스트)이 남거나 돌길이 같이 휘어집니다.
3. **수정 불가능한 1장짜리 출력**: 나무나 건물 하나만 옮겨도 뒤에 시커먼 구멍이나 그림자 찌꺼기, 뚫린 벽면이 드러납니다.

**`concept-to-godot-pixel-scene`** 은 **AI 에이전트 + 결정론적 Python 수학 툴킷 + Godot 4 하드닝 레시피** 의 엄격한 역할 분담으로 이를 해결합니다.
- **코딩 에이전트(Codex Desktop / Claude Code / Antigravity)**: 씬 시각 분해, 듀얼 마스크 전략, Godot `.tscn` 조립, 반복 비주얼 QA를 담당합니다.
- **16개의 순수 Python 3.10+ & Pillow 스크립트(`scripts/`)**: 픽셀 그리드 검수, OKLab 팔레트 잠금(`<= 256`색), 마스크 외부 `0 px` 드리프트 합성, 구멍 없는 오브젝트 추출, 타이트 아틀라스 나무 분할, 육지 침식 워터 SDF, 3도메인 상호 배타 모션 락, 1px 패딩 EDT 노멀, 표준/시네마틱 시맨틱 LUT 베이크, Godot 정적 린트, 반복 룩 라운드(`qa_round.py`), 온디맨드 문서 라우팅(`ref_route.py`), 픽셀 무손실 영상/GIF 인코딩(`record_pixel_video.py`)을 결정론적으로 처리합니다.
- **34개의 Godot 4.3+ 드롭인 레시피(`recipes/godot4/`)**: 하드코딩된 플레이어/디버그 HUD가 섞이지 않은 깔끔한 `packs/<scene_slug>/Environment.tscn` + 개별 오브젝트 `objects/*.tscn`(v4.0 시네마틱 셰이더 및 생태 모션 포함)과 선택적 `scenes/PlayableDemo.tscn`을 조립합니다.

---

## 실제 엔드투엔드 쇼케이스 (Godot 4.7.2 GPU 검증)

![트윈 스튜디오 월드 실기 비교 — 주간/황혼 vs 야간 동적 포인트 라이트](docs/media/showcase_worlds.png)

### 원샷 빌드 시간 및 실측 수치

| 검증된 에이전트 & 모델 | 이미지 백엔드 | 합격 컨셉 이후 1회 빌드 시간 | 실측 하이라이트 |
| :--- | :--- | :--- | :--- |
| **Codex Desktop (`Codex GPT 6.2 Astra Max`)** | **`host_native` (API 키 불필요)** | **약 30~40분** | `640×360` 황혼 판타지 운하 도시: **정지 프레임 차이 `0 px` (`100.0%` 완전 일치)**, 단단한 돌길/다리 흔들림 `0 / 197,558 px`, 인수 체크 `10/10 PROVEN`, 길드하우스(`+226 px`) & 주점(`-200 px`) 이동 시에도 복원된 광장과 오차 `0`. |
| **Claude Code (`Claude Opus 5.5 Ex High`)** | **BYOK REST (`.env.local`)** | **약 30~40분** | 다단계 오브젝트 분리, GPU 바람 나무, 풀 물결, 5단계 주야간 LUT, Bayer 4×4 지붕 투시, 린트 오류 `0`, 시크릿 유출 `0`, 클린 호스트 프로젝트 드롭인 검증 자동 통과. |

### 1. ~0px 정지 충실도 및 자유 이동 가능한 오브젝트 (구멍 0)

Godot 에디터에서 **길드하우스(`+226 px`)**, **주점(`-200 px`)**, **수양버들(`+86 px`)** 을 그대로 드래그해 옮겨도 듀얼 마스크 분리(`object_mask` vs `inpaint_mask`) 덕분에 뒤쪽 벽면·돌길·그림자가 흔적 없이 복원됩니다.

![0px 정지 충실도와 이동 가능한 오브젝트 증명](docs/media/proof_0px_and_movable.png)

### 2. 2레이어 애트모스피어: 256색 시맨틱 LUT + 계단식 `Q_fixed` 2D 조명

화면 전체에 칙칙한 회청색 틴트를 덮지 않습니다. 단일 `P × 40` 시맨틱 LUT가 재질 역할(지면·식생·물·석조·따뜻한 발광·네온)마다 독립된 색 곡선을 적용해 **아트를 1픽셀도 다시 그리지 않고 1프레임 만에 바이옴/날씨 테마를 즉시 전환**하며, `Q_fixed` + EDT 노멀 로컬 조명이 벽과 광장을 선명한 픽셀 대역으로 비춥니다.

![주야간 시맨틱 LUT 및 계단식 Q_fixed 조명](docs/media/proof_day_night_lighting.png)

### 3. 3도메인 배타 모션 락 (돌·건물 흔들림 `0 px`)

지형 픽셀은 반드시 하나의 영역에만 속합니다: `HARD_LOCKED`(돌길·벽·다리 + `>= 1 px` 보호 띠 → **`0 px` 부동 보장**), `OPEN_WATER`(플레이트 정제 + 육지 측 `1 px` 침식), `GROUND_FOLIAGE`(잔디·들꽃). 키 큰 갈대와 풀숲은 `--pad-x 4` 여유 폭을 두고 완전히 분리한 뒤 하단 지형을 복원해 **정적 잔상(고스팅)이 전혀 생기지 않습니다**.

![3도메인 배타 모션 분리 증명](docs/media/proof_3domain_motion.png)

---

## 빠른 시작: Codex Desktop vs Claude Code

> **공통 사전 준비**
> - **Python 3.10+** + **`Pillow`** (`pip install Pillow`) — 무거운 PyTorch/CUDA 의존성 없음!
> - **AI 생성 컨셉 아트 사용 시 강력 권장**: MIT 라이선스 [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer)를 설치해 두면(`git clone https://github.com/Retro-Diffusion/pixel-art-fixer && pip install -e pixel-art-fixer/python`) `scripts/pixel_clean.py`가 흐릿한 고해상도 AI 이미지에서 깔끔한 `640×360` 픽셀 그리드를 자동 복원합니다.
> - **Godot 4.3+** (**Godot 4.7.2** `gl_compatibility` 및 `forward_plus` 검증 완료)
> - **심볼릭 링크 대신 실제 디렉터리 복사(`cp -R`) 권장**: 샌드박스 데스크톱 에이전트가 `scripts/`, `recipes/`, `references/`를 문제없이 읽을 수 있습니다.

### Option A — Codex Desktop (API 키 불필요 · 바로 실행!)

Codex Desktop(ChatGPT Desktop)은 자체 이미지 생성·편집 도구를 내장하고 있어(`host_native` 모드) **`.env.local`, `OPENAI_API_KEY`, 외부 Images API 과금이 전혀 필요 없습니다.**

1. 본 저장소를 Codex 개인 스킬 디렉터리로 복사합니다(중복 등록 방지를 위해 `~/.codex/skills/`와 `~/.agents/skills/` 둘 다에 복사하지 마세요):
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.codex/skills/concept-to-godot-pixel-scene
   ```
2. Codex Desktop에서 빈 프로젝트 폴더를 열고 새 세션을 시작합니다.
3. `$concept-to-godot-pixel-scene`을 호출해 **`host_native` 모드**와 컨셉 이미지를 전달하세요(아래 템플릿 복사·붙여넣기 가능).

### Option B — Claude Code / 헤드리스 CLI (`.env.local` BYOK)

Claude Code CLI에는 내장 이미지 생성기가 없으므로 Phase 2 배경 복구 및 스프라이트 시트 생성에 `scripts/image_provider.py`와 본인 API 키를 사용합니다.

1. 본 저장소를 Claude 개인 스킬 디렉터리로 복사합니다:
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.claude/skills/concept-to-godot-pixel-scene
   ```
2. **씬 작업 폴더 루트**에 `.gitignore`로 제외되는 **`.env.local`** 파일을 만들고 OpenAI API 키를 입력합니다:
   ```bash
   # <your_project_folder>/.env.local  (절대 커밋하지 마세요!)
   OPENAI_API_KEY="sk-..."
   ```
3. **Google Gemini("Nano Banana")를 사용하고 싶다면**:
   `provider_config.example.json`을 `provider_config.json`으로 복사한 뒤 `default_provider`와 `task_routing`을 `"gemini_banana"`로 바꾸고 `.env.local`에 `GEMINI_API_KEY="AIza..."`를 입력하세요(SHA-256 디스크 캐시로 재실행 비용 `$0`, 호출 횟수 상한 보호 포함).

---

## 복사해서 바로 쓰는 프롬프트 템플릿

빈 프로젝트 폴더에 컨셉 이미지(예: `concept.png`)를 넣고 **Codex Desktop** 또는 **Claude Code**에서 해당 폴더를 연 뒤 아래 템플릿을 그대로 붙여넣으세요.

### 템플릿 1 (가장 추천) — 컨셉 이미지가 이미 있는 경우 (Phase 1 검수 게이트 포함)

> 30~40분 풀 빌드를 돌리기 전에 Phase 1에서 정제된 `640×360` 마스터 이미지를 먼저 눈으로 확인할 수 있습니다.

```text
현재 워크스페이스의 `./concept.png`에 `concept-to-godot-pixel-scene` 스킬을 적용해 주세요.

실행 환경:
- 이미지 모드: host_native (Codex Desktop 내장 이미지 도구 사용, API 키 불필요)
  [Claude Code 사용 시 이 줄을 다음으로 교체: BYOK REST (./.env.local 사용)]
- Pillow가 설치된 Python: python3   [가상환경이 있으면 .venv/bin/python 경로 입력]
- Godot 4 실행 경로: /Applications/Godot.app/Contents/MacOS/Godot   [또는 godot4]
- 목표 해상도 티어: 640x360 (16:9)

Step 1 (Phase 1 검수 게이트 — 여기서 멈추고 먼저 보여주세요):
1. `scripts/pixel_clean.py --input ./concept.png --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png` 실행.
2. AI 원본이 고해상도/흐림이거나 pixelfixer 미설치로 CONCEPT_REJECTED가 나오면, 현재 Python 환경에 `Retro-Diffusion/pixel-art-fixer`를 설치해 표준 640x360 그리드(OKLab <=160색)로 추출하고 CONCEPT_PASS가 될 때까지 Phase 1 재실행.
3. `work/approved_master.png`와 검수 지표를 보여주고, 제가 "OK, 계속 진행"이라고 답할 때까지 Phase 2를 시작하지 마세요.

Step 2 (제가 승인한 뒤 실행):
v4.0 Phase 2~5를 끝까지 자동 실행해 주세요: 주요 건물·나무·큰 갈대를 마스크 외부 0px 드리프트로 분리 및 배경 복원, GPU 바람 나무, 6-step 수면 물결(돌길/강가 돌 0px 흔들림), 고대비 시네마틱 5단계 LUT(`--contrast-profile cinematic`) + 소프트 창문 빛/동적 조명 + 씬에 어울리는 3~5종 환경 생태 모션(수증기·흔들리는 랜턴·비·새/물고기·물웅덩이 반사 등) 배치, 깔끔한 드롭인 `packs/<slug>/Environment.tscn` 및 `scenes/PlayableDemo.tscn` 조립 후 `qa_round.py` 실기 GPU 룩 라운드와 `handover`까지 통과시켜 주세요.
```

### 템플릿 2 — 마스터 승인 후 원샷 자동 진행

```text
`work/approved_master.png` 마음에 듭니다! `concept-to-godot-pixel-scene` (v4.0)로 Phase 2~5를 끝까지 자동 진행해 주세요:
- 전경 건물, 메인 나무, 강가/광장 갈대를 듀얼 마스크 0px 드리프트(구멍 0)로 분리 및 바닥 복원.
- GPU 바람 나무, 6-step 수면 물결(단단한 지면 0px 흔들림), 고대비 5단계 주야간 LUT, 소프트 창문 빛 및 온/오프 가능한 가로등·창광, 씬에 맞는 생동감 있는 환경 모션, 보행 가능한 지면/다리 연결.
- 플레이어/HUD가 섞이지 않은 깔끔한 `packs/<slug>/Environment.tscn`, `HOST_INTEGRATION.md`, `scenes/PlayableDemo.tscn`을 전달하고 Godot 4 실기 GPU QA, `qa_round.py handover`, 정적 린트를 모두 통과시켜 주세요.
```

### 템플릿 3 — 컨셉 아트 생성부터 처음부터 시작

```text
이 워크스페이스에서 `concept-to-godot-pixel-scene` 스킬을 사용해 주세요 (Codex Desktop은 host_native / Claude Code는 .env.local).
먼저 16:9 픽셀아트 게임 씬 컨셉 이미지를 생성해 주세요. 주제: [원하는 씬 설명 입력. 예: "황혼 무렵 유럽풍 운하 광장, 왼쪽 고딕 시계탑 길드하우스, 중앙 초록 참나무와 벚꽃나무, 돌 아치교, 오른쪽 주점, 출입구를 가리는 군중이 없는 한적한 돌바닥"]
`./concept.png`로 저장한 즉시 Phase 1 `pixel_clean.py --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png`(필요 시 pixelfixer 사용)를 실행하고, 통과한 640x360 마스터 이미지와 결과를 먼저 보여주세요. 제 확인 후 Phase 2~5를 시작합니다.
```

---

## 실행 전 반드시 알아둘 5가지 팁

1. **AI 컨셉 아트는 대부분 진짜 `640×360`이 아닙니다 (Phase 1에서 30초 만에 복구)**:
   - 주요 AI 이미지 모델 출력은 고해상도 안티앨리어싱 가짜 픽셀인 경우가 많습니다(실측 예: `1672×941`, `771,061`색). Phase 1은 시간 낭비를 막기 위해 의도적으로 `CONCEPT_REJECTED`로 중단합니다. [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer) 로컬 설치 또는 무료 웹 도구([retrodiffusion.ai/tools/pixel-art-fixer](https://www.retrodiffusion.ai/tools/pixel-art-fixer))로 진짜 픽셀 그리드를 추출하세요.
   - `640×360`은 PC 16:9 황금 기준입니다(`720p ×2`, `1080p ×3`, `1440p ×4`, `4K ×6` 완전 정수 배율).
2. **`Pillow`가 설치된 Python과 Godot 경로 명시**:
   - macOS/Linux 기본 `python3`에는 `Pillow`가 없는 경우가 많으므로 가상환경 경로와 Godot 실행 경로를 프롬프트에 명시하는 것이 안전합니다.
3. **Codex 내장 편집의 16:9 비율 유지**:
   - 일부 내장 이미지 편집기는 `16:9` 입력에도 `3:2`(`1536×1024`)를 반환할 수 있습니다. `scripts/plate_stitch.py`가 `aspect_warning`으로 자동 감지합니다.
4. **API 키 보안 및 `.gitignore` 격리**:
   - `.env.local`, `provider_config.json`, `work/`, `runs/`, `qa/`, `.godot/`은 `.gitignore` 처리되어 있으며 `check_godot_project.py lint`가 생성된 프로젝트 내 시크릿 유출(`sk-*`, `AIza*`)을 자동 검사합니다.
5. **결과물 범위 (게임 로직과 깔끔한 분리)**:
   - 본 스킬은 기존 게임에 바로 붙일 수 있는 모듈형 환경 프레임워크(`packs/<scene_slug>/Environment.tscn` + `objects/*.tscn` + `HOST_INTEGRATION.md` + `scenes/PlayableDemo.tscn`)를 출력하며, 퀘스트·전투·사운드·UI는 프로젝트 고유의 영역으로 남깁니다.

---

## 포함된 결정론적 Python 툴킷 (`scripts/` 16종)

| 스크립트 | 역할 |
| :--- | :--- |
| `pixel_clean.py` | 2단계 Phase-1 컨셉 검수(`640×360` / `480×270`), `pixel-art-fixer` 자동 복원, OKLab 팔레트 잠금(`<= 256`색), 이진 Alpha 처리 |
| `image_provider.py` | `host_native` 제로 키 연동 + `chroma-clean` 스프라이트 배경 제거 + BYOK REST 클라이언트(OpenAI / Gemini / 호환 게이트웨이, SHA-256 캐시 & 예산 상한) |
| `plate_stitch.py` | 제로 드리프트 마스크 합성(마스크 외부 `0 px` 변경 + 비율 불일치 진단) |
| `diff_extract.py` | 듀얼 마스크(`object_mask` 구멍 0) 추출 및 `layers.json` 발바닥 앵커 생성 |
| `sheet_slicer.py` | 스프라이트 시트 자동 슬라이싱(`auto` / `grid`) + 외부 풀캔버스 레이어 크롭(`layers`) |
| `tree_split.py` | 활엽수 워터셰드 분할(줄기 + 내부 + 10~14 잎 덩어리) 및 침엽수 타이트 아틀라스 패킹(`clump_id < 64`, 정지 프레임 100% 일치) |
| `edt_normal.py` | 1px 투명 패딩 포함 Felzenszwalb 2D 정밀 EDT 외곽 노멀맵 베이크 |
| `water_sdf.py` | 플레이트 정제 `shore_sdf.png` 베이크(`--refine-plate --erode-px 1 --debug-overlay`)로 강가 돌 깜빡임 `0 px` 달성 |
| `terrain_motion_masks.py` | 3도메인 배타 분할(`HARD_LOCKED` / `OPEN_WATER` / `GROUND_FOLIAGE`) + 여백 포함 풀숲 분리(`peel-clump --pad-x 4`) |
| `lut_builder.py` | 8재질 × 5시간대 OKLab 시맨틱 LUT(`--contrast-profile standard\|cinematic` + `cinematic_noir`/`rainy_neon`/`amber_hearth` 테마 즉시 교체) 및 8슬롯 독립 발광 인덱스 베이크 |
| `contact_sheet.py` | 4배 마젠타/시안 체커보드 핀홀 검수표, 잎 덩어리 가색상 뷰, A/B 차이 히트맵 |
| `check_godot_project.py` | Godot 4.3+ 정적 린트(여백, `1:1` 카메라, 키 유출 차단, `ref_route.py` 가이드), `TileMapLayer` 인코더, 호스트 `install-pack`, Tier-2 GPU QA(`--sweep`), `verify-acceptance` |
| `qa_round.py` | **v4.0** 반복 비주얼 룩 라운드 엔진: `rNN/sheet.png` + `vs-prev.png` 생성, 명암 대비 및 16×9 GPU `motion_cover` 측정, `GATE`/`ADVICE` 분리, `ROUND_LOG.md` 기록, `handover` 최종 승인 게이트 |
| `ref_route.py` | **v4.0** 씬 유형·단계별 온디맨드 문서 라우터(에이전트 컨텍스트 절약 및 린트 경고→규칙 섹션 직결) |
| `record_pixel_video.py` | **v4.0** 짝수 정수 확대(`×2`/`×4`) 또는 `yuv444p` 픽셀 무손실 MP4 & GIF 인코더(루프 심 `SEAM_EXACT`/`SEAM_OK` & 스텝 리듬 `CADENCE_OK` 검증) |

### v4.0 시네마틱 애트모스피어 & 생태 모션 레시피 (`recipes/godot4/` 34종)
- **조명 및 포스트 그레이딩**: 평탄 상단 소프트 창문 빛 풀(`soft = true`), 타원형 빛 `aspect`, 10스텝 2D 차폐 레이마칭 그림자(`occluder_texture`), 따뜻한 GI 바운스, 단계적 깜빡임(`world_light_manager.gd`), 양자화 픽셀 블룸 + 프레이밍 그레이드(`pixel_bloom_grade.gdshader`).
- **대기 효과 및 반사**: 계단식 픽셀 갓레이/서치라이트/전차 헤드라이트(`volumetric_light_shaft.gdshader`), SubViewport 없는 실시간 화면 미러 물웅덩이 + 빗방울 파문(`puddle_reflection.gdshader`), 레이어별 리지드 공기 원근 안개(`depth_haze_band.gdshader`).
- **살아 있는 환경 모션**: 자연스럽게 가늘어지는 연속 픽셀 수증기(`coherent_steam.gd`), 2차 감쇠 진자 운동 랜턴 + 연동 광원(`hanging_sway_prop.gd`), 현수선 파동 빨랫줄/깃발(`wave_cloth_line.gd`), 2중 깊이 빗줄기 + 물보라 + 빛기둥 내부 먼지(`ambient_weather_rain.gd`), 앉았다 날아오르는 새 떼·물고기 떼(`ambient_critters.gd`), 루프 동기화 전차/보트/탐조등(`transit_mover.gd`).

---

## 오프라인 단위 테스트 (API 비용 `$0`)

총 18개 오프라인 테스트(BYOK 모킹, `host_native` 제로 키 연동, `chroma-clean`, `0 px` 합성, `tree_split` 정지 100% 일치, EDT 노멀 대칭성, `Q_fixed` 제로 라이트 안전성, 3도메인 분리, 2단계 검수 자동 복원, 호스트 설치, v4.0 시네마틱 LUT 대비, `qa_round.py`, `ref_route.py`, `record_pixel_video.py`, v4.0 전체 셰이더 정적 린트) 실행:

```bash
python3 tests/test_toolkit.py
```

## 업데이트 로그 및 라이선스

전체 버전 이력은 [CHANGELOG.md](CHANGELOG.md)에서 확인할 수 있습니다. MIT License — [LICENSE](LICENSE) 및 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 참고.
