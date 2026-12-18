============================================
  TSF Closet  ─  Read Me First
============================================

  Thank you for downloading TSF Closet.

  This file explains how to set up and
  start playing for first-time users.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Initial Setup (Required before first use)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  This game uses NovelAI services
  for image and text generation.
  You need a NovelAI "API Key" to play.

  * If you have no NovelAI subscription and
    play with NanoGPT only, skip the steps
    on this page and follow "How to set up
    option 3" in "Choosing How to Play".

  ── How to get a NovelAI API Key ──

  1. Log in to the NovelAI website
     https://novelai.net

  2. Click the gear icon at the top left
     and open "Account" settings

  3. Click "Get Persistent API Token"

  4. The long string displayed (starting with pst-)
     is your API key. Copy it.

     * The API key is shown only once.
       We recommend saving it in a text file.
     * Do not share this key with anyone.

  ── How to set up config.env ──

  1. Right-click the "config.env" file
     in this folder and open it with Notepad

     * If asked to choose a program,
       select "Notepad"

  2. Find the following line in the file:

       NOVELAI_API_KEY=your_api_key_here

  3. Replace "your_api_key_here" with
     the API key you copied

     Example:
       NOVELAI_API_KEY=pst-abc123xxxxx...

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
  - NovelAI paid plan (subscription)
    * With NanoGPT only, a NanoGPT
      subscription instead
  - Microsoft Visual C++ Redistributable

  * Image and text generation will not work
    without a NovelAI paid subscription.
  * Each image generation consumes NovelAI Anlas.
    The Opus plan offers unlimited
    normal-size generation.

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
  About NovelAI Plans
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  We recommend the "Opus" plan
  for the best experience.

  Reasons:
  - Unlimited normal-size image generation
  - Text generation (character thoughts) available
  - No need to worry about Anlas balance

  Tablet / Scroll plans also work,
  but each image generation consumes Anlas,
  so watch your monthly usage.


━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Choosing How to Play (with NanoGPT)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  There are three ways to use NovelAI and
  NanoGPT. We recommend option 2.

  ── 1. NovelAI only ──
     (this package as shipped)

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
     (this package with NanoGPT added)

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
     (this package with config.env edited)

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

  ── How to set up option 2 (recommended) ──

  In the developer's own play, this setup,
  which generates text with NanoGPT and
  images with NovelAI, gave the best quality.
  On top of the NovelAI subscription,
  subscribe to NanoGPT ($12 a month as of
  December 18, 2026) and set it up as follows.

  1. Subscribe to NanoGPT and create
     an API key
     https://nano-gpt.com/api

     * We recommend the "Subscription only"
       key type. It never pays from your
       balance, even after the subscription
       allowance runs out.

  2. Open config.env (the same way as in
     "Initial Setup") and change

       FEELING_PROVIDER=novelai

     to

       FEELING_PROVIDER=nanogpt

     * Leave IMAGE_PROVIDER and
       IMAGE_DESCRIPTION_PROVIDER
       set to novelai

  3. In the same file, remove the "# " at
     the start of this line:

       # NANOGPT_API_KEY=your_api_key_here

     Replace "your_api_key_here" with your
     NanoGPT API key, then save the file

  4. Restart TSF Closet. Choose the text
     model in Settings (⚙) under "NanoGPT"

  * You can also keep the main prose on
    NovelAI and send only the other text
    generation (judgments, image tags and
    so on) to NanoGPT. In that case, skip
    step 2, do step 3, and choose NanoGPT
    under "Auxiliary text generation" in
    the "Using NovelAI" section of Settings.

  ── How to set up option 3 ──

  1. Subscribe to NanoGPT and create
     an API key
     https://nano-gpt.com/api

     * We recommend the "Subscription only"
       key type. It never pays from your
       balance, even after the subscription
       allowance runs out.
     * The subscription is for personal use.
       Do not share one API key among
       several people.

  2. Open config.env (the same way as in
     "Initial Setup") and change these
     three lines

       IMAGE_PROVIDER=novelai
       IMAGE_DESCRIPTION_PROVIDER=novelai
       FEELING_PROVIDER=novelai

     to

       IMAGE_PROVIDER=nanogpt
       IMAGE_DESCRIPTION_PROVIDER=nanogpt
       FEELING_PROVIDER=nanogpt

  3. In the same file, remove the "# " at
     the start of this line:

       # NANOGPT_API_KEY=your_api_key_here

     Replace "your_api_key_here" with your
     NanoGPT API key, then save the file

     * You can leave NOVELAI_API_KEY as
       your_api_key_here

  4. Restart TSF Closet. Choose the text
     and image models in Settings (⚙)
     under "NanoGPT"

  * The subscription has a weekly allowance
    of input tokens (60 million) and a daily
    allowance of images (100). What is left
    is shown at the top of the game screen.
  * The image allowance resets every day at
    00:00 UTC. Once it runs out, text still
    works.
  * Some text models count input tokens
    double (shown in Settings).
  * Before an action that generates two or
    more images at once, the game asks you
    to confirm the number of images.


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

  NOVELAI_STEPS
    Image generation steps (default: 28).
    Higher values may improve quality
    but increase generation time.

    * IMPORTANT *
    Even on the Opus plan, setting steps
    to 29 or higher will consume Anlas.
    28 or below is Anlas-free.
    Leave it at 28 unless you have
    a specific reason to change it.

  NOVELAI_I2I_STRENGTH
    Image variation strength (default: 0.90).
    Closer to 1.0 = more change.
    Closer to 0.0 = closer to original image.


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
     - Is NOVELAI_API_KEY set correctly
       in config.env?
     - Is your NovelAI subscription active
       (not expired)?
     - Are you connected to the internet?
     - Do you have Anlas remaining?
       * Opus plan has unlimited normal-size
     - With NanoGPT only, check
       NANOGPT_API_KEY in config.env and
       today's remaining images at the top
       of the game screen

  ─────────────────────

  Q: I lost my API key

  A: Log in to the NovelAI website,
     go to Account > "Get Persistent API Token"
     to generate a new key.
     For NanoGPT, create a new key at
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

  Using NanoGPT only (option 3 in "Choosing
  How to Play") is experimental, offered from
  v0.13.0. There is no separate package: edit
  config.env instead. Its image features are
  limited, and as a rule it is not tested in
  a live environment for each release.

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
