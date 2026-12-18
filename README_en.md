🌐 **[日本語](README.md)** | **English**

[![License](https://img.shields.io/badge/license-MIT-green.svg)](License.txt)

<p align="center">
  <img src="repo_resources/brand_image.jpg" alt="TSF Closet" width="720" />
</p>

# TSF Closet

> **TSF Closet** is an interactive dress-up game forked from [nata-water/wakuwaku-transform-magic](https://github.com/nata-water/wakuwaku-transform-magic), specialized for the TSF (gender transformation) theme.

Give natural-language instructions to change character outfits and watch AI transform the image while depicting the character's psychological changes in real-time. The game features parameter fluctuations, critical-point events, and a visual-novel-style game system.

---

This README describes the implementation on `develop`. For packaged versions, see [Releases](https://github.com/grind-hash/tsf_closet/releases).

## Screenshots

### Gameplay

|                    Initial Screen                     |                      After Dress-Up                       |
| :---------------------------------------------------: | :-------------------------------------------------------: |
| ![Game screen (initial)](repo_resources/screen01.png) | ![After dress-up (princess)](repo_resources/screen02.png) |

### Play Summary & Title

|                  Before Generation                  |                  After Generation                  |                     Share Preview                      |
| :-------------------------------------------------: | :------------------------------------------------: | :----------------------------------------------------: |
| ![Before generation](repo_resources/screen05_0.png) | ![After generation](repo_resources/screen05_1.png) | ![Share preview save](repo_resources/screen05_1_2.png) |

### Inpaint (Partial Changes)

|                   Mask Editing                    |                      Generating                      |                      Result                      |
| :-----------------------------------------------: | :--------------------------------------------------: | :----------------------------------------------: |
| ![Inpaint editing](repo_resources/screen05_2.png) | ![Inpaint generating](repo_resources/screen05_3.png) | ![Inpaint result](repo_resources/screen05_4.png) |

### Gallery

|                      Session List                      |                      Image List                      |
| :----------------------------------------------------: | :--------------------------------------------------: |
| ![Gallery (session list)](repo_resources/screen04.png) | ![Gallery (image list)](repo_resources/screen05.png) |

### First-Time Setup (NovelAI)

|                    API Key Consent                    |                 Subscription Warning                 |
| :---------------------------------------------------: | :--------------------------------------------------: |
| ![API key consent modal](repo_resources/screen06.png) | ![Subscription warning](repo_resources/screen07.png) |

---

## Key Features

| Feature                   | Description                                                                                                                                         |
| ------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Character Selection**   | Bundled characters, or characters made on the Characters screen (an uploaded image can be the portrait)                                             |
| **Dress-Up Execution**    | Natural language outfit instructions (e.g. "Change into a bunny suit")                                                                              |
| **AI Image Generation**   | Switch between ComfyUI / OpenRouter / NovelAI / NanoGPT providers                                                                                   |
| **Mood Text Generation**  | Vision LLM + Text LLM stream character reactions in real-time                                                                                       |
| **Parameter System**      | Bloom, Shame, and Adaptation fluctuate based on outfits                                                                                             |
| **Critical-Point Events** | Special dialogue triggers when Bloom reaches thresholds                                                                                             |
| **Achievement System**    | 12 achievements auto-detected                                                                                                                       |
| **Gallery**               | Browse past transformation images and completed endings                                                                                             |
| **Play Summary & Title**  | LLM auto-generates a summary and title (epithet) from play history                                                                                  |
| **Share Preview**         | Save summary card as OGP-style image (1200×630) or copy to clipboard                                                                                |
| **Inpaint / Masks**       | Partial outfit changes (system / history / preset masks)                                                                                            |
| **Character Chat**        | In-game chat plus a separate chat screen for Serena, characters from past sessions, and scenario partners                                           |
| **Live2D / VRM Display**  | Choose a 2D portrait, VRM, or Serena-specific Live2D in character chat; dress / princess / bunny Live2D outfits (Core must be installed separately) |
| **Self Mode**             | Play dress-up, actions, and reality alteration using your profile without parameter tracking                                                        |
| **TSF Scenario**          | Novel-game mode starting from a transformed state, with 5 mission types incl. romance sim                                                           |
| **Face-to-Face Mode**     | One turn = one exchange with the partner; 3D model (VRM) display and voice input (experimental)                                                     |
| **Prompt Expander**       | Expand natural-language instructions into NovelAI prompts and generate images independently (experimental)                                          |
| **Speech Synthesis**      | Reads lines aloud via AivisSpeech (experimental)                                                                                                    |
| **NAI Diffusion V5**      | Per-NSFW/SFW model selection and remaining-usage display                                                                                            |
| **Memory**                | Preference memory (across plays) and play memory (within a play) feed generation                                                                    |
| **Favorite Outfits**      | Star history images, label them, and resume from the favorites tab                                                                                  |
| **Branch / Compare**      | Start a new session from any history image; Before/After slider                                                                                     |
| **Export**                | Save chat history as Markdown / novel-style HTML ZIP                                                                                                |
| **Multiple Characters**   | Persistent appearances across sessions and character presets (experimental)                                                                         |
| **Multilingual**          | Japanese / English switching (with conversation language validation)                                                                                |

---

## Architecture

```mermaid
flowchart TD
    Browser["Browser: React / Live2D / VRM"] -->|HTTP / SSE| Backend["FastAPI :8000"]
    Backend --> Data["SQLite / images / avatars"]
    Backend --> Images["Images: ComfyUI / OpenRouter / NovelAI / NanoGPT"]
    Backend --> Text["Text: LiteLLM + Ollama / OpenRouter / NovelAI / NanoGPT"]
    Backend --> Speech["Speech: AivisSpeech / VOICEVOX-compatible engine"]
    Backend --> Optional["Optional: Jev / Tavily / weather"]
```

### Tech Stack

| Layer     | Technology                                                   |
| --------- | ------------------------------------------------------------ |
| Frontend  | React 19 + TypeScript + Vite                                 |
| Backend   | FastAPI + Python 3.12                                        |
| Database  | SQLite (aiosqlite + SQLAlchemy + Alembic)                    |
| Image Gen | ComfyUI (Qwen Image Edit) / OpenRouter / NovelAI / NanoGPT   |
| Text Gen  | LiteLLM Proxy → Ollama / OpenRouter / NovelAI Text / NanoGPT |
| i18n      | i18next (ja / en)                                            |
| Container | Docker Compose (7 services)                                  |

---

## Quick Start

### Play a Packaged Version

Choose the package for your OS from [Releases](https://github.com/grind-hash/tsf_closet/releases) (`tsf_closet_vX.Y.Z.zip` for Windows, `tsf_closet_vX.Y.Z_linux.tar.gz` for Linux) and extract it. Set `NOVELAI_API_KEY` in `config.env` (to use NanoGPT, edit `config.env` in the same package), then run `start.bat` on Windows or `bash start.sh` on Linux. Open `http://127.0.0.1:8000/`. See the README bundled with the package for details. For selfhost or OpenRouter, choose the package whose name ends in `_selfhost` or `_openrouter`.

There are three ways to use NovelAI and NanoGPT. We recommend option 2.

|              | 1. NovelAI only | 2. NovelAI + NanoGPT (recommended) | 3. NanoGPT only (experimental) |
| ------------ | --------------- | ---------------------------------- | ------------------------------ |
| Package | `tsf_closet_vX.Y.Z.zip` | Same (add a NanoGPT API key) | Same (edit `config.env`) |
| Subscription | NovelAI (Opus recommended: $25 a month) | NovelAI (Opus recommended: $25 a month) and NanoGPT ($12 a month) | NanoGPT ($12 a month) |
| Text | NovelAI | NanoGPT | NanoGPT |
| Images | NovelAI | NovelAI | NanoGPT |
| Pros | No extra subscription<br>Every image feature is available | Every image feature is available<br>Text is generated in sequence from a single action (the same flow as up to v0.11)<br>Better text quality | No NovelAI subscription needed<br>Text and images are generated in sequence from a single action<br>Up to 100 images a day within the subscription allowance |
| Cons | Text is generated once per action (feelings and the like are generated when you press a button)<br>Pictures are drawn one per click<br>Preference memory generation is not available | The NanoGPT subscription costs an extra $12 a month<br>Pictures are drawn one per click | Inpainting, precise reference, scenery images, and Prompt Expander are not available<br>As a rule, not tested in a live environment for each release |

Prices and allowances are as of December 2026. Option 2 can also keep the main prose on NovelAI and send only the other text generation to NanoGPT. The setup for option 2 is just below; for how to set up option 3 and its limits, see "Notes for NanoGPT" under [Image Generation Providers](#image-generation-providers).

#### Recommended setup (`FEELING_PROVIDER=nanogpt`): text with NanoGPT, images with NovelAI

In the developer's own play, this setup (option 2 in the table above), which generates text with NanoGPT and images with NovelAI, gave the best quality. On top of the NovelAI subscription, subscribe to NanoGPT ($12 a month as of December 18, 2026) and edit `config.env`.

1. Subscribe to NanoGPT and create an API key at <https://nano-gpt.com/api>. We recommend the "Subscription only" key type, which never pays from your balance even after the allowance runs out.
2. In `config.env`, change `FEELING_PROVIDER=novelai` to `FEELING_PROVIDER=nanogpt`. Leave `IMAGE_PROVIDER` and `IMAGE_DESCRIPTION_PROVIDER` as `novelai`.
3. In the same file, remove the leading `# ` from the line `# NANOGPT_API_KEY=your_api_key_here`, replace `your_api_key_here` with your NanoGPT API key, and save.
4. Restart TSF Closet. Choose the text model under "NanoGPT" in Settings.

After the edit, `config.env` looks like this (relevant lines only).

```env
IMAGE_PROVIDER=novelai
IMAGE_DESCRIPTION_PROVIDER=novelai
FEELING_PROVIDER=nanogpt
NOVELAI_API_KEY=(your NovelAI API key)
NANOGPT_API_KEY=(your NanoGPT API key)
```

When running from source, make `.env` match.

> **Support policy**
>
> From v0.13.0 onward, development and testing focus on the NovelAI edition (including the setup that adds NanoGPT for text).
>
> Using NanoGPT only is experimental, offered from v0.13.0. There is no separate package: edit `config.env` instead. Its image features are limited, and as a rule it is not tested in a live environment for each release.
>
> The Selfhost and OpenRouter editions remain available, but as a rule they are not tested in a live environment for each release.
>
> Bugs are handled depending on development status and what is feasible.

### Prerequisites for Running from Source

- Git, Python 3.12+, and Node.js 24 (the development and CI baseline)
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- Image and text generation: a NovelAI API key, a NanoGPT API key, an OpenRouter API key, or a self-hosted ComfyUI + LiteLLM / Ollama environment
- The examples below use Windows PowerShell. NovelAI / NanoGPT / OpenRouter do not require a local GPU for image generation.

### 1. Prepare the Repository and Environment

```powershell
git clone --branch develop https://github.com/grind-hash/tsf_closet.git
cd tsf_closet

# For NovelAI: set NOVELAI_API_KEY in .env after copying
Copy-Item .env.example.novelai .env
```

For NanoGPT, copy `.env.example.nanogpt`; for OpenRouter, copy `.env.example.openrouter`; for selfhost, copy `.env.example.selfhost`. If `.env` already exists, update the required settings instead of overwriting it. The generic `.env.example` defaults to selfhost. Keep `.env` at the repository root.

### 2. Prepare Dependencies and the Database

```powershell
# Start at the repository root
cd backend
uv sync --frozen
New-Item -ItemType Directory -Force data | Out-Null
uv run alembic upgrade head
cd ../frontend
npm ci
cd ..
```

On Linux, use `cp` instead of `Copy-Item` and `mkdir -p data` to create the data directory.

### 3. Start the Application

Open each terminal at the repository root.

```powershell
# Terminal 1: backend (port 8000)
cd backend
uv run uvicorn gateway.app:app --host 0.0.0.0 --port 8000 --reload
```

```powershell
# Terminal 2: frontend (port 3000)
cd frontend
npm run dev
```

Open `http://localhost:3000/`. API documentation is available at `http://localhost:8000/docs`, and the health check at `http://localhost:8000/health`.

---

## Docker Deployment

The bundled `compose.yaml` is a GPU-based selfhost configuration. Review `.env` (Compose / LiteLLM) and `.env.docker` (backend) at the repository root before starting. The backend loads `.env.docker`, so place any cloud API keys used by the backend there. Open `http://localhost/` after startup.

```powershell
docker compose up -d
# Apply backend database migrations
docker compose exec backend uv run alembic upgrade head
```

> **Note**: ComfyUI model downloads may take over an hour. Monitor progress with `docker compose logs -f comfyui`.

| Service      | Description              | Port  |
| ------------ | ------------------------ | ----- |
| `frontend`   | React + nginx            | 80    |
| `backend`    | FastAPI                  | 8000  |
| `litellm`    | LiteLLM Proxy            | 4000  |
| `litellm_db` | PostgreSQL 16            | 5432  |
| `ollama`     | Local LLM (GPU)          | —     |
| `comfyui`    | Image Gen (GPU)          | 8188  |
| `aivis`      | AivisSpeech Engine (GPU) | 10101 |

**System Requirements** (Docker):

- NVIDIA GPU (ollama, comfyui, aivis)
- Storage: 100 GB+ free space
- Memory: 64 GB+ recommended

---

## Portable Build

Build portable packages for Windows / Linux. Run the commands below from the repository root.

### Windows

```powershell
.\scripts\build_portable.ps1 -Version "dev" -Provider novelai
```

| Parameter       | Description                                       | Default   |
| --------------- | ------------------------------------------------- | --------- |
| `-Version`      | Version string                                    | `dev`     |
| `-Provider`     | `novelai` / `selfhost` / `openrouter`             | `novelai` |
| `-Force`        | Overwrite existing output                         | —         |
| `-NoZip`        | Skip ZIP creation                                 | —         |
| `-SkipFrontend` | Skip frontend build                               | —         |
| `-SkipPython`   | Skip Python environment setup                     | —         |

Output: `dist/tsf_closet_v{Version}/` (`dist/tsf_closet_v{Version}_{Provider}/` for providers other than `novelai`)

### Linux

```bash
bash scripts/build_portable_linux.sh --version dev --provider novelai
```

`--provider` accepts `novelai`, `selfhost`, or `openrouter`. Other options include `--force`, `--no-archive`, `--skip-frontend`, and `--skip-python`. Building requires Node.js / npm, curl, tar, bc, and related system tools.

Output: `dist/tsf_closet_v{Version}_linux/` (`dist/tsf_closet_v{Version}_{Provider}_linux/` for providers other than `novelai`; archived as `.tar.gz`).

There is no separate package for using NanoGPT only. Edit `config.env` in the package built with `novelai` instead (the steps are in the `config.env` comments and the bundled README).

Both OS packages include Python and the built frontend. Generation APIs, selfhost servers, and speech engines must be provided separately.

Dependencies are installed at the exact versions recorded in `backend/uv.lock` and `frontend/package-lock.json` (uv is required on both OSes). If you change `pyproject.toml` or `package.json`, update the lock first with `uv lock` (run in `backend`) or `npm install`. The build reinstalls the frontend `node_modules` with `npm ci`, so stop the dev server before running it.

---

## Image Generation Providers

Switch via the `IMAGE_PROVIDER` environment variable:

| Provider     | Example Env Var                          | Requirements                   |
| ------------ | ---------------------------------------- | ------------------------------ |
| `selfhost`   | `COMFYUI_BASE_URL=http://127.0.0.1:8188` | NVIDIA GPU + ComfyUI           |
| `openrouter` | `OPENROUTER_API_KEY=sk-...`              | OpenRouter API key             |
| `novelai`    | `NOVELAI_API_KEY=pst-...`                | NovelAI API key (Opus rec.)    |
| `nanogpt`    | `NANOGPT_API_KEY=...`                    | NanoGPT API key (subscription) |

Text generation (mood text) can also be switched via `FEELING_PROVIDER`. When NovelAI draws the images, we recommend `FEELING_PROVIDER=nanogpt`, which generates the text with NanoGPT (see "Recommended setup" under [Play a Packaged Version](#play-a-packaged-version) for the steps).

> **OpenRouter Notes**
>
> - R18 / NSFW image generation and editing are **not supported** (no compatible models found at this time).
> - Since nano banana is used internally, some prompts like "bunny girl" may trigger content filters and cause image generation errors.

> **NAI Diffusion V5**
>
> - The image models used for NSFW and SFW (V4.5 Full / V5 Full / V4.5 Curated / V5 Curated) can each be selected in the settings screen.
> - Remaining V5 usage is displayed (generation after the cap consumes Anlas).
> - Precise reference is available with V4.5 and V5 (Full / Curated); V5 Full economy mode is not supported. With V5 you can choose the "Outfit" reference type and "Also reference outfit", and strength goes up to 5.0 (fidelity was removed in V5). It cannot be combined with V5 inpainting.

> **Notes for NanoGPT**
>
> - It is designed for use with a subscription (a weekly allowance of input tokens and a daily allowance of images). We recommend the "Subscription only" API key type, which never pays from your balance even after the allowance runs out. The subscription is for personal use; sharing one API key among several people is not a good fit.
> - Choose the text model (GLM 5.4 / 5.3 / 4.7 / 4.6, DeepSeek V4 Pro / V4 Flash, MiMo V2.6 Pro, Gemma 4 31B) and the image model (Chroma / Z-Image Turbo / Qwen Image / HiDream) under "NanoGPT" in Settings. GLM 5.4 and DeepSeek V4 Pro count input tokens double.
> - Every screen shows this week's input tokens, today's remaining images, and the cost (a pay-as-you-go estimate and the amount actually charged). Before an action that generates two or more images at once, the app asks you to confirm the number of images.
>
> **Together with NovelAI**
>
> - Pictures are drawn by NovelAI, so inpainting, precise reference, scenery images, and Prompt Expander work the same as with NovelAI alone.
> - Setting `NANOGPT_API_KEY` lets you choose NanoGPT as the destination under "Auxiliary text generation" in Settings. Text other than the main prose is generated by NanoGPT; the main prose and the pictures stay with NovelAI.
> - **Recommended setup:** Setting `NANOGPT_API_KEY` and changing only `FEELING_PROVIDER` to `nanogpt` (leave `IMAGE_PROVIDER` and `IMAGE_DESCRIPTION_PROVIDER` as `novelai`) generates all text with NanoGPT and the pictures with NovelAI. The image tags are written by NanoGPT too, so NovelAI receives only image generation and Prompt Expander. Pictures are drawn one per click.
>
> **NanoGPT only (experimental)**
>
> - Set `IMAGE_PROVIDER`, `IMAGE_DESCRIPTION_PROVIDER`, and `FEELING_PROVIDER` all to `nanogpt` to generate both text and images with NanoGPT. In the portable release, edit `config.env` in `tsf_closet_vX.Y.Z.zip` this way and set `NANOGPT_API_KEY` (you can leave `NOVELAI_API_KEY` as the template value).
> - Qwen Image is the only image model that can redraw from the current image. With the other image models, in normal play a vision-capable model (GLM 5.4) looks at the current image and writes the prompt for the next one.
> - Inpainting, precise reference, scenery images, and Prompt Expander are not available.

---

## Game System

### Parameters

| Parameter  | Range     | Description                                                |
| ---------- | --------- | ---------------------------------------------------------- |
| Bloom      | 0 – 100   | Adaptation to feminization. Increases with outfit exposure |
| Shame      | 0 – 100   | Rises with revealing outfits. Affects bloom speed          |
| Adaptation | -50 – +50 | Positive = accepting, Negative = resisting                 |

### Difficulty

| Difficulty            | Initial Shame | Bloom Rate | Adaptation Rate |
| --------------------- | ------------- | ---------- | --------------- |
| Easy (more resistant) | 70            | 0.5x       | 1.0x            |
| Normal                | 50            | 1.0x       | 1.0x            |
| Hard (falls quickly)  | 30            | 1.5x       | 1.2x            |

### Critical-Point Events

When Bloom reaches certain thresholds, the character delivers special dialogue:

| Threshold | Description                                   |
| --------- | --------------------------------------------- |
| 25%       | Becomes aware of discomfort with feminization |
| 50%       | Torn between resistance and pleasure          |
| 75%       | Begins to accept feminine sensations          |
| 100%      | Fully adapted as female                       |

### Endings (4 Types)

| Ending               | Condition Summary                         |
| -------------------- | ----------------------------------------- |
| Pleasure Bloom End   | Bloom 100 + most transforms are revealing |
| Self-Acceptance End  | Bloom 100 + most transforms are cute      |
| Resistance Limit End | 15+ transforms + Bloom below 50           |
| Curiosity Gone Wild  | Bloom 100 + distributed tags              |

### Achievement System (12 Types)

Achievements are automatically unlocked based on conditions such as transform count, cross-dressing count, collection count, and bloom level.

---

## TSF Scenario (Adventure Mode)

Start an independent novel-game scenario from a transformed state (any point of a session). Open "TSF Scenario" from the main menu; it can be hidden in Settings.

- **Missions**: 5 types — Romance Simulation, Infiltration, Escape & Return, Negotiation, and Impersonation & Dress-Up. Stage, goal, and constraints can be AI-generated, entered directly, or chosen from a bundled story scenario
- **Romance Simulation**: day-based progression (day/night), affection, money, part-time jobs, a gift shop, confession, and an epilogue after the ending. The protagonist can use an image from another session or Prompt Expander, and you can set the name the partner calls the protagonist
- **Reality Alteration**: declare world rules with "reality: ..." that apply to every later judgement (attributes can also be granted without spending a turn)
- **Talk**: free chat that does not spend a turn. Affection, money, and days stay the same, and the conversation carries into the next scene
- **Auto BGM**: picks background music to match the scene (tracks made with Suno AI); a BGM test screen is available
- **Narration & Speech Styles**: choose the narrative person (first / second / third) and the speech styles of the protagonist and the partner
- **More**: turn rewind, scene-image prompt editing and regeneration, a log view, and Anlas cost estimates
- Playable with NanoGPT / OpenRouter / selfhost (ComfyUI) in addition to NovelAI (some features are limited depending on the provider)

See [docs/adventure-flow.md](docs/adventure-flow.md) for the detailed processing flow (Japanese).

<!-- TODO: screenshot repo_resources/screen08_adventure_title.png (mission select) / repo_resources/screen09_adventure_sim.png (romance sim HUD) -->

### Face-to-Face Mode

A mode available in the romance simulation (off by default). The partner stands right in front of you and one turn becomes one exchange. There is no day/night split; the outcome settles after the configured number of exchanges.

- Only the partner's portrait and the background (when the location changes) are generated. Selfhost (ComfyUI) generates the background with a txt2img workflow (`COMFYUI_TXT2IMG_WORKFLOW_PATH`)
- Line read-aloud is supported: only the partner's scripted lines are played via AivisSpeech, and the BGM is ducked while a line plays
- Microphone voice input is supported (Chrome / Edge). It uses the browser's speech recognition, so in Chrome your voice is sent to Google's servers

<!-- TODO: screenshot repo_resources/screen10_adventure_companion.png (face-to-face mode + 3D model) -->

---

## Character Chat / Live2D

Enable "Character Chat" under "Experimental" in Settings to open `/talk` from the menu.

- **Serena, the guide**: chats using preference memory and past play history, and suggests a play to try next.
- **Characters from past sessions**: start a conversation using a history image and the character's mood and context. Conversations with TSF Scenario partners are also supported.
- **Appearance and voice**: choose a 2D portrait, registered VRM, or Serena-specific Live2D, with AivisSpeech read-aloud. Live2D supports dress / princess / bunny outfits, full-body / close-up views, expressions, blinking, and mouth movement.
- **Lookups**: Serena's web search requires `TAVILY_API_KEY` and enabling the feature in Settings. Set the weather location with `WEATHER_LOCATION`.

Live2D Cubism Core is not included in the repository. Follow the [installation instructions](frontend/public/live2d/vendor/README.md) to place `live2dcubismcore.min.js` in `frontend/public/live2d/vendor/` for source builds or `backend/static/live2d/vendor/` for packaged builds. Without it, 2D portraits remain available. Consult the respective distributors for Live2D Core and model usage terms.

---

## 3D Model (VRM) Avatars

In face-to-face mode, a 3D model (VRM 0.x / 1.0) can replace the partner's portrait. Register models by drag & drop under "3D Model (VRM)" in the settings screen.

- The mouth moves in sync with the phoneme timing of the read-aloud voice, and the expression and gesture change with every reply
- Files named like `CharacterName_Outfit_HairVer.vrm` are auto-classified into characters and outfit variants. With two or more variants of the same character, the model switches to match outfit changes in the story
- A preview of registered models lets you check expressions and gestures
- Convert FBX or PMX to VRM before registering, and follow each model's distribution terms

<!-- TODO: screenshot repo_resources/screen13_avatar_preview.png (3D model preview) -->

---

## Prompt Expander

An experimental screen that expands natural-language instructions into NovelAI prompts with an LLM and generates images independently of the game. Enable "Prompt Expander" under "Experimental" in the settings screen to show it in the main menu.

- Output format is selectable (Japanese text / tags). History is managed per session with restore, regenerate, use-as-i2i-source, and hand-off to normal play / TSF Scenario
- Character prompts are supported (up to 22 slots on V5 models, 6 on V4.5). Preferred character ideas can be suggested from memory and inserted into slots
- Manga (panel) mode (NAI Diffusion V5 models only): choose panel count, layout, reading order (Japanese right-to-left by default), and dialogue language. A synopsis can be drafted into notation-annotated script
- Inpainting (partial fixes), precise reference (all models except V5 Full economy mode; each reference costs additional Anlas; cannot be combined with inpainting on V5), transparent backgrounds, and drag & drop onto the screen are supported

<!-- TODO: screenshot repo_resources/screen11_prompt_expander.png (manga mode) -->

---

## Speech Synthesis (AivisSpeech)

An experimental feature that reads lines aloud with the AivisSpeech engine. Enable it under "Speech Synthesis (AivisSpeech)" in the settings screen.

- Supports chat read-aloud in normal play, automatic line playback in the TSF Scenario (face-to-face mode), and character chat replies
- VOICEVOX-compatible engines can also be connected
- The default voice volume is 50%; volume and playback speed are adjustable

<!-- TODO: screenshot repo_resources/screen12_settings_tts.png (speech synthesis settings) -->

---

## Memory (Preference Memory / Play Memory)

- **Preference Memory**: analyzes past play logs and auto-generates your preferred situations. Freely editable, and applied across plays to instructions, suggestions, and image generation
- **Play Memory (experimental)**: automatically summarizes the course of each play and feeds it back into generation within that play. Settings you want to keep can be written as a user memo. When enabled, an auto memo is generated per chat, so responses may take longer

---

## API Endpoints

Selected endpoints are listed below. For current request and response schemas, see `http://localhost:8000/docs` or `/openapi.json` after starting the backend. A path of `/` in the tables means the prefix itself, without a trailing slash.

### Game (`/api/game`)

| Method   | Path            | Description                                               |
| -------- | --------------- | --------------------------------------------------------- |
| `POST`   | `/start`        | Start game session                                        |
| `POST`   | `/start-preset` | Start session with a character from the Characters screen |
| `POST`   | `/play/stream`  | Execute dress-up (SSE streaming)                          |
| `GET`    | `/characters`   | Get character list                                        |
| `GET`    | `/session`      | Get active session                                        |
| `GET`    | `/sessions`     | List sessions (paginated)                                 |
| `DELETE` | `/session`      | Reset session                                             |
| `GET`    | `/chat/stream`  | Chat with character (SSE streaming)                       |
| `GET`    | `/endings`      | List endings                                              |
| `GET`    | `/masks`        | Get mask list                                             |

### Gallery (`/api/gallery`)

| Method   | Path                             | Description                                  |
| -------- | -------------------------------- | -------------------------------------------- |
| `GET`    | `/`                              | List gallery items                           |
| `GET`    | `/sessions`                      | Gallery by session                           |
| `GET`    | `/{item_id}`                     | Item details (with prev/next nav)            |
| `DELETE` | `/{item_id}`                     | Delete item                                  |
| `GET`    | `/sessions/{session_id}/summary` | Get play summary & title                     |
| `POST`   | `/sessions/{session_id}/summary` | Generate play summary & title (`?language=`) |

### Achievements (`/api/achievements`)

| Method | Path                | Description            |
| ------ | ------------------- | ---------------------- |
| `GET`  | `/`                 | List achievements      |
| `GET`  | `/{achievement_id}` | Get achievement detail |

### Settings (`/api/settings`)

| Method | Path    | Description          |
| ------ | ------- | -------------------- |
| `GET`  | `/user` | Get user settings    |
| `PUT`  | `/user` | Update user settings |

### Other Routers (Overview)

| Prefix                 | Description                                                                                               |
| ---------------------- | --------------------------------------------------------------------------------------------------------- |
| `/api/adventure`       | TSF Scenario (runs / templates / turn SSE / talk SSE / reality rules / rewind / BGM)                      |
| `/api/prompt-expander` | Prompt Expander (sessions / entries / expansion / generation / manga script / settings)                   |
| `/api/character-chat`  | Character chat threads, deletion, conversation SSE, appearance / model selection, and portrait generation |
| `/api/avatars`         | 3D model (VRM) registration, auto-classification, and file serving                                        |
| `/api/aivisspeech`     | Speech synthesis (`/synthesize`, `/synthesize-timed` with viseme timeline, engine mgmt.)                  |
| `/api/memory`          | Preference memory generation jobs and text editing                                                        |
| `/api/favorites`       | Favorite outfits (list / add / relabel)                                                                   |
| `/api/game` (multi)    | Session characters and character presets                                                                  |

### SSE Events (`/api/game/play/stream`)

| Event         | Data                                       |
| ------------- | ------------------------------------------ |
| `text`        | Character mood text (chunked)              |
| `image`       | Generated image Base64 data                |
| `tags`        | Outfit tag info (category, exposure level) |
| `stats`       | Parameter change values                    |
| `critical`    | Critical-point dialogue                    |
| `ending`      | Ending judgment result                     |
| `achievement` | Achievement unlock notification            |
| `complete`    | Processing complete                        |

Additional events include cost (`cost`), Anlas balance (`anlas`), and processing errors (`error`).

---

## Environment Variables

<details>
<summary>Click to expand</summary>

### Common

| Variable                     | Description                                                                                | Default    |
| ---------------------------- | ------------------------------------------------------------------------------------------ | ---------- |
| `PORT`                       | Server port                                                                                | `8000`     |
| `LOG_LEVEL`                  | Log level                                                                                  | `info`     |
| `IMAGE_PROVIDER`             | Image gen provider (`selfhost` / `openrouter` / `novelai` / `nanogpt`)                     | `selfhost` |
| `IMAGE_DESCRIPTION_PROVIDER` | Image description provider                                                                 | `selfhost` |
| `FEELING_PROVIDER`           | Mood text provider                                                                         | `selfhost` |
| `ENABLE_PROMPT_PREVIEW`      | Prompt preview feature for the TSF Scenario                                                | `false`    |
| `TAVILY_API_KEY`             | Tavily API key for Serena's web search in character chat (used with the Settings toggle)   | (none)     |
| `WEATHER_LOCATION`           | City name for Serena's weather lookup in character chat, e.g. `Tokyo` (Open-Meteo, no key) | (none)     |
| `LMSTUDIO_API_KEY`           | LM Studio API token (fallback when none is entered in Settings; LM Studio is set up under Auxiliary text generation in Settings) | (none)     |
| `LMSTUDIO_REQUEST_TIMEOUT`   | Seconds to wait for an LM Studio response                                                  | `600`      |
| `JEV_PROVIDER`               | Structured judgment transport (`off` / `openrouter` / `typesafe` / `nanogpt`)              | `off`      |
| `JEV_LIVE_TARGETS`           | Judgments where Jev's answer actually changes behaviour (empty = log only)                 | (none)     |
| `TYPESAFE_API_KEY`           | API key for calling TypeSafe AI directly                                                   | (none)     |

### ComfyUI (selfhost)

| Variable                          | Default                                                                                                                                                                                                           |
| --------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `COMFYUI_BASE_URL`                | `http://127.0.0.1:8188`                                                                                                                                                                                           |
| `COMFYUI_WORKFLOW_PATH`           | `workflows/qwen_image_edit_template.json`                                                                                                                                                                         |
| `COMFYUI_TXT2IMG_WORKFLOW_PATH`   | When unset, the `COMFYUI_WORKFLOW_PATH` file name with `image_edit` replaced by `image_txt2img` (falls back to `workflows/qwen_image_txt2img_template_local.json`)                                                |
| `COMFYUI_GAME_WORKFLOW_PATH`      | Workflow for the dress-up game. Defaults to `workflows/qwen_image_edit_template_local.json` (for ~8 GB VRAM, use the GGUF version `workflows/qwen_image_edit_template_local_gguf.json`)                           |
| `COMFYUI_GAME_NSFW_WORKFLOW_PATH` | Workflow for the dress-up game when NSFW is on. Defaults to `workflows/qwen_image_edit_template_local_nsfw.json` (for ~8 GB VRAM, use the GGUF version `workflows/qwen_image_edit_template_local_nsfw_gguf.json`) |
| `COMFYUI_REQUEST_TIMEOUT`         | `180`                                                                                                                                                                                                             |

### LiteLLM (selfhost)

| Variable                | Default (.env.example)                        |
| ----------------------- | --------------------------------------------- |
| `LITELLM_BASE_URL`      | `http://127.0.0.1:4000`                       |
| `LITELLM_LLAVA_MODEL`   | `ollama/ministral-3:14b-instruct-2512-q4_K_M` |
| `LITELLM_LLM_MODEL`     | `ollama/ministral-3:14b-instruct-2512-q4_K_M` |
| `LITELLM_FEELING_MODEL` | `ollama/ministral-3:14b-instruct-2512-q4_K_M` |

In the selfhost configuration (`.env.example.selfhost`) the default for all three models is `gemma4:e4b`.

### OpenRouter

| Variable                  | Default (.env.example)          |
| ------------------------- | ------------------------------- |
| `OPENROUTER_API_KEY`      | (required)                      |
| `OPENROUTER_IMAGE_MODEL`  | `google/gemini-2.5-flash-image` |
| `OPENROUTER_VISION_MODEL` | `google/gemini-3-flash-preview` |
| `OPENROUTER_LLM_MODEL`    | `google/gemini-3-flash-preview` |

### NanoGPT

To generate text with NanoGPT, you need `FEELING_PROVIDER=nanogpt` in addition to `NANOGPT_API_KEY` (the recommended setup: leave `IMAGE_PROVIDER` and `IMAGE_DESCRIPTION_PROVIDER` as `novelai` so that NovelAI draws the images). Setting only `NANOGPT_API_KEY` leaves the main prose on NovelAI (it lets you choose NanoGPT as the destination under "Auxiliary text generation" in Settings). To draw the images with NanoGPT as well (experimental), also set `IMAGE_PROVIDER` and `IMAGE_DESCRIPTION_PROVIDER` to `nanogpt`.

| Variable                | Default               |
| ----------------------- | --------------------- |
| `FEELING_PROVIDER`      | (required: `nanogpt`) |
| `NANOGPT_API_KEY`       | (required)            |
| `NANOGPT_TEXT_TIMEOUT`  | `120`                 |
| `NANOGPT_IMAGE_TIMEOUT` | `180`                 |
| `NANOGPT_VISION_MODEL`  | `z-ai/glm-5.4`        |

The text model and the image model are chosen under "NanoGPT" in Settings, not through environment variables. `NANOGPT_VISION_MODEL` is the model used to read images when the chosen text model cannot read them.

### TypeSafe AI (Jev) — experimental

Jev is a judgment-only model that generates no text. Gender congruence, Serena's
real-world lookups and transformation tag classification can ask it typed questions
instead of asking a general-purpose LLM to write JSON. It is an axis of its own, so it
can be added without changing `IMAGE_PROVIDER` and friends.

It defaults to `off` and **is never used just because an API key is present**. Turning it
on bills the transport you pick (`openrouter` uses `OPENROUTER_API_KEY`). See
`.env.example.jev` for a worked configuration.

`nanogpt` calls NanoGPT's decision models with `NANOGPT_API_KEY`. Models included in the
subscription run inside the weekly input-token allowance (nothing is billed), and the
usage shows up in the NanoGPT usage display. With `JEV_MODEL` empty it uses a default
per use: `perplexity-ai/pplx-decider-v1.3` for Serena's lookups and the web-search safety
screen, and `eu-jev/eu-jeff-1.0.0` for gender congruence and transformation tag
classification (the last two receive adult instructions and appearance text as they are,
so the defaults are split to match each provider's terms). Jev (`typesafe/jev-1.13` and
others) can be named as well. `.env.example.jev` lists the models that work and the ones
that do not. Going through NanoGPT does not change the terms of use of each model's own
provider.

The model can be set per use with `JEV_MODEL_CHAT` (Serena's lookups and the search
safety screen), `JEV_MODEL_CONGRUENCE` (gender congruence) and `JEV_MODEL_TAGS`
(transformation tag classification), on any transport. A use set to `off` never calls the
judgment model and sends it nothing.

| Variable                       | Default                     |
| ------------------------------ | --------------------------- |
| `JEV_PROVIDER`                 | `off`                       |
| `JEV_MODEL`                    | (per-transport default)     |
| `JEV_MODEL_CHAT`               | (empty = `JEV_MODEL`)       |
| `JEV_MODEL_CONGRUENCE`         | (empty = `JEV_MODEL`)       |
| `JEV_MODEL_TAGS`               | (empty = `JEV_MODEL`)       |
| `JEV_TIMEOUT`                  | `10`                        |
| `JEV_LIVE_TARGETS`             | (empty = shadow everywhere) |
| `JEV_HIGH` / `JEV_LOW`         | `0.7` / `0.3`               |
| `JEV_MIN_CONFIDENCE`           | `0.5`                       |
| `JEV_INPUT_PRICE_USD_PER_MTOK` | `0.042`                     |

While `JEV_LIVE_TARGETS` is empty, Jev runs alongside the existing judgment and only
writes the comparison to the log (lines starting with `jev_shadow`); behaviour is
unchanged. Check the agreement rate first, then add `congruence`, `chat_lookup`,
`search_policy` and `tags` one at a time. The inputs are sent to the judgment model even
while it only logs; set `JEV_MODEL_CHAT` and friends to `off` for a use you do not want
to send.

### NovelAI

| Variable                        | Default                                |
| ------------------------------- | -------------------------------------- |
| `NOVELAI_API_KEY`               | (required)                             |
| `NOVELAI_MODEL`                 | `nai-diffusion-4-5-full`               |
| `NOVELAI_INPAINT_MODEL`         | `nai-diffusion-4-5-full-inpainting`    |
| `NOVELAI_CURATED_MODEL`         | `nai-diffusion-4-5-curated`            |
| `NOVELAI_CURATED_INPAINT_MODEL` | `nai-diffusion-4-5-curated-inpainting` |
| `NOVELAI_STEPS`                 | `28`                                   |
| `NOVELAI_SCALE`                 | `5.0`                                  |
| `NOVELAI_I2I_STRENGTH`          | `0.9`                                  |
| `NOVELAI_TEXT_MODEL`            | `glm-4-6`                              |

### Data Persistence

| Variable             | Default                |
| -------------------- | ---------------------- |
| `DATABASE_PATH`      | `data/database.sqlite` |
| `HISTORY_IMAGES_DIR` | `data/history_images`  |
| `HISTORY_MAX_COUNT`  | `50`                   |
| `CHARACTERS_DIR`     | `images/characters`    |

</details>

---

## Adding Characters

Edit [backend/images/characters/characters.json](backend/images/characters/characters.json) and place images in the same directory:

```json
[
  {
    "id": "char1",
    "name": "Protagonist",
    "image_path": "images/characters/char1.png",
    "description": "A 22-year-old office worker with short black hair and black eyes, wearing a white T-shirt and black shorts.",
    "base_tags": "short black hair, black eyes, white t-shirt, black shorts",
    "pronoun": "I",
    "personality": "Shy and serious",
    "gender": "man",
    "tsf_attitude": "Feels awkward about dressing as a girl, but is secretly curious about cute clothes."
  }
]
```

`id`, `name`, `image_path`, and `description` are required; the rest are optional (`gender` is `man` or `woman`, defaulting to `man`). `base_tags` are English appearance tags used for image generation. You don't need to add a gender tag there, because one is added from `gender`.

To play with your own image, upload it as the portrait on the Characters screen and start with "Play as this character".

---

## Frontend Screens

| Path                      | Screen                                     |
| ------------------------- | ------------------------------------------ |
| `/` `/play`               | Main game screen                           |
| `/gallery`                | Gallery                                    |
| `/achievements`           | Achievement list                           |
| `/endings`                | Ending list                                |
| `/adventure`              | TSF Scenario (can be hidden in Settings)   |
| `/bgm-test`               | BGM test (with TSF Scenario enabled)       |
| `/prompt-expander`        | Prompt Expander (enabled via Experimental) |
| `/talk` `/talk/:threadId` | Character chat (enabled via Experimental)  |
| `/guide`                  | Usage guide                                |
| `/settings`               | Settings                                   |

---

## Development

Read [AGENTS.md](AGENTS.md) and the [Constitution](.specify/memory/constitution.md) before making changes. See Quick Start for startup commands.

Run each code block from the repository root. Scope validation to the files and behavior you change.

```powershell
# Frontend
cd frontend
npm run lint
npm run build
npm run test
# Install the browser before running E2E tests
npx playwright install chromium
npm run e2e:test
```

```powershell
# Backend
cd backend
uv run ruff check .
uv run pytest
```

```powershell
# README formatting (Markdown uses Prettier)
cd frontend
npx prettier --check ../README.md ../README_en.md
```

### Running E2E against the portable build

E2E tests target the dev server (`http://localhost:3000`) by default. Set the `E2E_BASE_URL` environment variable to run them against the portable build instead (`start.bat` serves it at `http://127.0.0.1:8000`).

```powershell
# Start the portable build with start.bat first
cd frontend
$env:E2E_BASE_URL = "http://127.0.0.1:8000"
npm run e2e:test
Remove-Item Env:E2E_BASE_URL
```

Tests that do not mock the API (such as `regression-core-flow.spec.ts`) call the real APIs configured in the portable build's `config.env` and write to its `backend\data\`. Point them at a copy of the portable build extracted to a separate folder, and narrow the run to specific files with `npm run e2e:test -- tests/e2e/<file name>`.

### Migrations

```powershell
cd backend
uv run alembic revision --autogenerate -m "migration_comment"
uv run alembic upgrade head
```

### Data and Backups

SQLite, generated images, and registered models are normally stored in `backend/data/`. Stop the app before backing up the entire directory. If environment variables override storage paths, back up those locations as well. Docker stores backend data in the `tsf_closet_backend_data` volume.

---

## Differences from the Original Fork

This project was forked from [wakuwaku-transform-magic](https://github.com/nata-water/wakuwaku-transform-magic) by nata-water (a kid-friendly transformation dress-up app), with the following changes:

- Complete rewrite for the TSF (gender transformation) theme
- Parameter system redesign (Excitement → Bloom / Shame / Adaptation)
- Ending condition redesign
- NovelAI provider added (including NAI Diffusion V5 support)
- NanoGPT provider added
- Inpaint / mask feature added
- Achievement system added
- Gallery feature expanded (favorite outfits, transform comparison, keyword search, session branching)
- In-game conversation, independent character chat, and Live2D display added
- Multilingual support (i18next)
- Windows / Linux portable build scripts
- Image quality improvements
- TSF Scenario (adventure mode) added
- Face-to-face mode and 3D model (VRM) avatars added
- Prompt Expander added
- Speech synthesis (AivisSpeech) added
- Preference memory / play memory added
- Persistent multiple characters and character presets added

---

## License

[MIT License](License.txt) - Copyright (c) 2026 grind-hash (portions from the original fork source, wakuwaku-transform-magic: Copyright (c) 2026 nata-water)
