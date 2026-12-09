============================================
  TSF Closet  ─  Read Me First
============================================

  Thank you for downloading TSF Closet.

  This file explains how to set up and
  start playing for first-time users.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Initial Setup (Required before first use)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  This game uses NanoGPT services
  for image and text generation.
  You need a NanoGPT subscription
  and an "API Key" to play.

  ── How to get a NanoGPT API Key ──

  1. Log in to NanoGPT and subscribe
     https://nano-gpt.com

  2. Open the API key page
     https://nano-gpt.com/api

  3. Create an API key

     * We recommend the "Subscription only"
       key type. It never pays from your
       balance, even after the subscription
       allowance runs out.

  4. The string that is created is your
     API key. Copy it.

     * Do not share this key with anyone.
     * The subscription is for personal use.
       Do not share one API key among
       several people.

  ── How to set up config.env ──

  1. Right-click the "config.env" file
     in this folder and open it with Notepad

     * If asked to choose a program,
       select "Notepad"

  2. Find the following line in the file:

       NANOGPT_API_KEY=your_api_key_here

  3. Replace "your_api_key_here" with
     the API key you copied

     Example:
       NANOGPT_API_KEY=abc123xxxxx...

     * Do not add spaces around the = sign
     * Do not wrap the API key in " or '

  4. Save the file using
     File > Save in Notepad

  Initial setup is now complete!


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  How to Start the Game
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  1. Double-click "start.bat" in this folder

  2. A black console window will open.
     Wait a moment for it to finish loading.

  3. Your browser will open automatically
     and show the game screen

  4. If the browser does not open,
     enter the following URL
     in your browser's address bar:

       http://127.0.0.1:8000


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Changing the Language
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  This game supports Japanese and English.
  The default language is Japanese.

  To switch to English:

  1. Click the ⚙ (gear) icon
     at the top right of the game screen

  2. In the Settings screen, find the
     "言語" (Language) section

  3. Select "English" to switch

  The change takes effect immediately.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  How to Stop the Game
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  You can stop the game in either way:

  - Click the X button at the top right
    of the black console window

  - Press Ctrl + C on your keyboard
    while the console window is focused


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Requirements
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  - Windows 11 PC (64-bit)
  - Internet connection
  - NanoGPT subscription
  - Microsoft Visual C++ Redistributable

  * The game is designed for use with
    a NanoGPT subscription.
  * The subscription has a weekly allowance
    of input tokens and a daily allowance
    of images. What is left is shown
    at the top of the game screen.

  ── About Visual C++ Redistributable ──

  This game requires the
  "Microsoft Visual C++ Redistributable"
  package.

  Most PCs already have it installed,
  but if you see "DLL load failed" or
  "The specified module could not be found"
  errors on startup, please install it from:

    https://aka.ms/vs/17/release/vc_redist.x64.exe

  * Paste the URL above into your browser
    to start the download.
  * Run the downloaded exe file and follow
    the on-screen instructions.
  * No PC restart is required after installation.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  About the NanoGPT Subscription
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The subscription has these allowances
  (as of December 2026; check the NanoGPT
   website for the current terms).

  - Input tokens: 60 million per week
  - Images: 100 per day

  The top of the game screen shows this
  week's input tokens, today's remaining
  images, and an estimate of the cost.

  - Once the image allowance runs out,
    images cannot be generated until it
    resets (text still works). The image
    allowance resets every day at 00:00 UTC.
  - With a key other than "Subscription only",
    anything beyond the allowance is paid
    from your balance.
  - Before an action that generates two or
    more images at once, the game asks you
    to confirm the number of images.
  - Some text models count input tokens
    double (shown in Settings).


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Choosing How to Play (with NovelAI)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  There are three ways to use NovelAI and
  NanoGPT. We recommend option 2.

  ── 1. NovelAI only ──
     (uses the NovelAI package)

    Subscription: NovelAI (Opus recommended,
                  $25 a month)
    Text        : NovelAI
    Images      : NovelAI

    Pros
    - No extra subscription
    - Every image feature is available

    Cons
    - Text is generated once per action
      (feelings and the like are generated
       when you press a button)
    - Pictures are drawn one per click
    - Preference memory generation is
      not available

  ── 2. NovelAI + NanoGPT (recommended) ──
     (the NovelAI package with NanoGPT added)

    Subscription: NovelAI (Opus recommended,
                  $25 a month) and
                  NanoGPT ($12 a month)
    Text        : NanoGPT
    Images      : NovelAI

    Pros
    - Every image feature is available
    - Text is generated in sequence from
      a single action (the same flow as
      up to v0.11)
    - Better text quality

    Cons
    - The NanoGPT subscription costs an
      extra $12 a month
    - Pictures are drawn one per click

  ── 3. NanoGPT only (experimental) ──
     (this package)

    Subscription: NanoGPT ($12 a month)
    Text        : NanoGPT
    Images      : NanoGPT

    Pros
    - No NovelAI subscription needed
    - Text and images are generated in
      sequence from a single action
    - Up to 100 images a day within the
      subscription allowance

    Cons
    - Inpainting, precise reference,
      scenery images, and Prompt Expander
      are not available
    - As a rule, not tested in a live
      environment for each release

  * Prices and allowances are as of
    December 2026. Check the NovelAI and
    NanoGPT websites for the current terms.

  * If you want every image feature, use
    option 1 or 2 with the NovelAI package.
    The setup steps for option 2 are in the
    README.txt of the NovelAI package.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Customizing Settings (Advanced)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  You can change settings by editing
  config.env with a text editor.
  The defaults work fine for most users.

  PORT
    Server port number (default: 8000).
    Change only if it conflicts with
    other software.

  LOG_LEVEL
    Log verbosity (default: info).
    Change to "debug" for more detailed
    information when troubleshooting.

  The text model and the image model are
  chosen in the game's Settings (⚙ > "NanoGPT"),
  not in config.env.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Data Storage Location
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Save data and generated images
  are stored in:

    backend\data\

  To back up your data, copy this
  entire folder.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  FAQ (Troubleshooting)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  Q: Double-clicking start.bat does nothing

  A: Check the following:
     - Did you extract the ZIP file first?
       It won't work if run from inside the ZIP.
     - Does the folder path contain
       non-ASCII characters (e.g. Japanese)?
       -> Place it in an ASCII-only folder
         Example: C:\Games\TSFCloset\

  ─────────────────────

  Q: "Port is already in use" error appears

  A: Another program may be using
     the same port (8000).
     Change PORT in config.env
     to a different number (e.g. 8080).

  ─────────────────────

  Q: Browser does not open automatically

  A: Enter http://127.0.0.1:8000
     directly in your browser's address bar.

  ─────────────────────

  Q: Image generation fails / errors occur

  A: Check the following:
     - Is NANOGPT_API_KEY set correctly
       in config.env?
     - Is your NanoGPT subscription active
       (not expired)?
     - Are you connected to the internet?
     - Do you have images left for today?
       * What is left is shown at the top
         of the game screen

  ─────────────────────

  Q: I lost my API key

  A: You can create a new key on the
     NanoGPT API key page:
     https://nano-gpt.com/api
     Set the new key in config.env.

  ─────────────────────

  Q: I want to move save data to another PC

  A: Copy the entire backend\data\ folder
     and place it in the same location
     on the destination PC.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Support Policy
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  From v0.13.0 onward, development and testing
  focus on the NovelAI edition (including the
  setup that adds NanoGPT for text).

  The NanoGPT edition is experimental, offered
  from v0.13.0. Its image features are limited,
  and as a rule it is not tested in a live
  environment for each release.

  The Selfhost and OpenRouter editions remain
  available, but as a rule they are not tested
  in a live environment for each release.

  Bugs are handled depending on development
  status and what is feasible.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Credits (Audio Materials)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  The salon management sound effects use
  the following materials.

  ■ OtoLogic
    https://otologic.jp/
    License: CC BY 4.0
    https://creativecommons.org/licenses/by/4.0/
    Materials: レジ ドロワー02 (cash drawer 02),
               本03 (book 03)
    Modification: converted to OGG format

  ■ Pocket Sound (ポケットサウンド)
    https://pocket-se.info/
    Materials: ドアベル＃3「チリン」 (door bell #3)
    Modification: converted to OGG format

  All rights to each audio material belong
  to their respective owners.


============================================
