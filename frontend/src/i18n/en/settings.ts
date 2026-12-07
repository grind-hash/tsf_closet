export const settings = {
  title: "Settings",
  gameSection: "Game Settings",
  novelaiSection: "Using NovelAI",
  novelaiSectionNote:
    "When NovelAI is used, each action makes at most one image and one text generation, following NovelAI's API usage policy. Sending auxiliary text generation to a provider other than NovelAI brings the text flow closer to the previous one.",
  novelaiPreviousBehaviorOn: "Previous behavior ON",
  novelaiNotInUse:
    "NovelAI is not used in the current setup, so this setting has no effect.",
  openNovelaiSettings: 'Open "Using NovelAI" in Settings',
  difficulty: "Difficulty",
  easy: "Easy",
  easyDesc: "Transformation effects are gentle",
  normal: "Normal",
  normalDesc: "Standard difficulty",
  hard: "Hard",
  hardDesc: "Transformation effects are intense",
  bloomCalcMethod: "Bloom Calculation Method",
  bloomCalcMethodDesc: "Choose how bloom increases per transformation",
  bloomCalcLegacy: "Legacy",
  bloomCalcLegacyDesc: "Same growth balance as before",
  bloomCalcNew: "New",
  bloomCalcNewDesc:
    "Bloom grows gently, making the resistance ending reachable",
  feelingMode: "Feeling Generation Mode",
  feelingModeDesc:
    "Choose how monologues are written after dress-up/actions. Keep Legacy if you want existing play unchanged",
  feelingModeLegacy: "Legacy (TSF resistance)",
  feelingModeLegacyDesc:
    "Same as before: resistance, shame, and bloom-driven monologues",
  feelingModeGenderAware: "Gender-aware",
  feelingModeGenderAwareDesc:
    "For outfits natural to the original gender (e.g. men's suit, pajamas), suppress unnecessary gender-discomfort lines and bloom gains (keyword rules)",
  genderCongruenceLlm: "Advanced gender-congruence judgment (LLM)",
  genderCongruenceLlmDesc:
    "Available when Feeling Mode is Gender-aware. Uses conversation context for judgment. Adds an LLM call; keyword rules apply when off",
  nsfwMode: "NSFW Mode",
  nsfwDesc: "Enable adult content",
  language: "Language",
  ja: "Japanese",
  jaDesc: "Display UI and chat in Japanese",
  en: "English",
  enDesc: "Display UI and chat in English",
  imageSection: "Image Generation",
  imageProvider: "Image Provider",
  providerReadonly: "(set via config.env - read only)",
  selfhost: "Self-hosted (Local ComfyUI)",
  openrouter: "OpenRouter (Cloud API)",
  novelai: "NovelAI (NovelAI API)",
  notifySection: "Notifications",
  achievementNotify: "Achievement Notifications",
  achievementNotifyDesc: "Show toast when an achievement is unlocked",
  realityAttributeNotify: "Reality Change Auto-Attribute Notification",
  realityAttributeNotifyDesc:
    "Show a toast when attributes are auto-added by reality change",
  realityAttributeAdded: "Attribute auto-added",
  realityAttributeAddedMsg:
    '"{{attr}}" has been added to attributes. You can adjust it from the attributes section in the side panel.',
  realityAttributeAddedLink: "Disable this notification → Settings",
  experimentalSection: "Experimental Features",
  experimentalPromptExpander: "Prompt Expander",
  experimentalPromptExpanderDesc:
    "Show a standalone screen that expands natural-language instructions into NovelAI prompts and generates images outside of gameplay",
  characterChatSection: "Character Chat",
  characterChatEnabled: "Character Chat",
  characterChatEnabledDesc:
    "Show the one-on-one conversation screen in the menu and a Talk button on the Characters screen. You can also talk with the guide character Serena or a character brought back from a past session. The Characters screen (creating characters and starting a play) stays available when this is off",
  experimentalSalon: "Salon Management",
  experimentalSalonDesc:
    "Show a mode in the menu where you run a dress-up salon in seasons of 4 or 12 weeks, turning customers into the look they wish for. Serving uses the same rules as request mode (3 styling turns, 2 questions), and the satisfaction at checkout decides sales and reputation",
  experimentalHakoniwa: "Dollhouse",
  experimentalHakoniwaDesc:
    "Show a dollhouse mode in the menu where you watch over the residents of a boarding house. There is no goal or set objective: press Advance the day to bring about events, and step in with transformations or rules as you like. Characters you made on the Characters screen can join as residents",
  hakoniwaSection: "Dollhouse",
  hakoniwaSectionNote:
    "Used when Dollhouse (experimental) is on. Here you set the defaults for new worlds and the opening. Each world's own settings can be changed on that world's Settings tab.",
  hakoniwaWebSearch: "Use web search in new worlds",
  hakoniwaWebSearchDesc:
    "In new worlds, conversations search the web (Tavily) when needed, and about one event among residents a day brings in recent topics. Only topic keywords are sent, never the text of conversations or events. You are asked to agree to the terms when turning this on. Each search uses 1 Tavily credit. You can switch it per world on the Settings tab.",
  hakoniwaWebSearchUnavailable:
    "TAVILY_API_KEY is not set on the server, so no searches are made even when this is on. Set it in .env (config.env in the release build) and restart the server.",
  hakoniwaPlayerName: "Your name",
  hakoniwaPlayerNameDesc:
    'The name residents call you by in new worlds (up to 20 characters). If empty, they speak to you as "you" without a name. You can change it per world on the Settings tab.',
  hakoniwaPlayerNamePlaceholder: "e.g. Yu",
  hakoniwaPresence: "You and the residents",
  hakoniwaPresenceKnown: "Familiar face",
  hakoniwaPresenceKnownDesc:
    "The residents know you from the start. A look you give them in chat raises their feelings toward you if they wanted it, or lowers them if not.",
  hakoniwaPresenceHidden: "Unseen presence",
  hakoniwaPresenceHiddenDesc:
    "The residents cannot see you, and your words reach them as a mysterious voice. As world strangeness grows, they start looking for its source.",
  hakoniwaDissonance: "Use world strangeness",
  hakoniwaDissonanceDesc:
    "Rule switches and transformations make residents notice the rewrites (investigation and the confrontation happen only in Unseen presence worlds). You can also switch it when creating a world.",
  hakoniwaRandomPortraits: "Generate portraits for random residents",
  hakoniwaRandomPortraitsDesc:
    "When a world has random residents, their portrait and dress look are generated one resident at a time during the opening (two images each). You can also switch it under Advanced settings when creating a world.",
  hakoniwaOpening: "Play the opening when a world is created",
  hakoniwaOpeningDesc:
    'Right after you create a world, a full-screen opening introduces its residents and "You and the residents" one scene at a time (click to advance; you can skip). You can replay it anytime from each world\'s Settings tab.',
  hakoniwaOpeningGuide: "Include how to play in the opening",
  hakoniwaOpeningGuideFirst: "First world only",
  hakoniwaOpeningGuideFirstDesc:
    "Adds the explanation of rules, chat and transformations, and the flow of a day only when you create your first world.",
  hakoniwaOpeningGuideAlways: "Every time",
  hakoniwaOpeningGuideAlwaysDesc:
    "Adds the how-to-play explanation every time you create a world.",
  hakoniwaOpeningGuideNever: "Never",
  hakoniwaOpeningGuideNeverDesc:
    'The opening only introduces the residents and "You and the residents".',
  hakoniwaOpeningGuideUnused:
    'The opening is turned off, so this setting is not used. "Replay the opening" on each world\'s Settings tab always shows it with the explanation.',
  hakoniwaWebSearchTransmission: {
    heading: "3. Information that is sent",
    paragraphs: [
      "Web search does not send the text of conversations or events itself. Only the search keywords that TSF Closet creates from it are sent to Tavily.",
      'You can check the keywords that were sent under "Referenced information" below the reply or event. When a search is skipped because it may violate the terms, a note says so there.',
    ],
  },
  characterChatWebSearch: "Let Serena search the web",
  characterChatWebSearchDesc:
    "In Character Chat, Serena searches the web (Tavily) only when you ask about recent events or real-world topics. Only the topic keywords are sent, never the conversation text. Searches that may go against Tavily's terms, such as sexually explicit topics, are skipped (Serena tells you when this happens). You are asked to agree to the terms when turning this on. Each search uses 1 Tavily credit.",
  characterChatWebSearchUnavailable:
    "TAVILY_API_KEY is not set on the server, so no search runs even when this is on. Set it in .env (config.env for the packaged build) and restart the server.",
  characterChatWebSearchNovelaiOnly:
    'With the current settings no search runs even when this is on. Whether to search and the search terms are decided by a text generation separate from the reply, and with NovelAI text generation is kept to one per action. Choose a provider other than NovelAI under "Auxiliary text generation" to enable searching.',
  characterChatWebSearchTerms: {
    title: "About the web search feature",
    summary: [
      "This feature uses your own Tavily API key.",
      "Please comply with Tavily's Terms of Service and Acceptable Use Policy when using it.",
      "It cannot be used to search for content that Tavily prohibits (such as pornography or sexually explicit content).",
      "To deter searches that violate the terms, TSF Closet may refuse or restrict searches.",
      "In addition, the accuracy and completeness of search results obtained from external services are not guaranteed.",
    ],
    details: "Detailed notes",
    intro: [
      "The web search feature uses the external service Tavily.",
      "To use this feature, you need to set a Tavily API key that you obtained yourself. Your use of Tavily is subject to Tavily's Terms of Service and Acceptable Use Policy (AUP).",
    ],
    sections: [
      {
        heading: "1. Complying with Tavily's terms",
        paragraphs: [
          "When using the web search feature, you agree to comply with Tavily's Terms of Service and Acceptable Use Policy.",
          "You must not use this feature to search for, obtain, generate, or otherwise process any content that Tavily prohibits.",
          "This includes, for example:",
        ],
        items: [
          "Pornography or sexually explicit content",
          "Content that sexualizes minors, or other content that is harmful or inappropriate for minors",
          "Content that promotes, assists, or gives specific instructions for illegal activities",
          "Harmful content, including discrimination, harassment, threats, or incitement to violence",
          "Personal information, authentication credentials, and other information that Tavily restricts from being obtained or processed",
          "Any other content prohibited by Tavily's Terms of Service or Acceptable Use Policy",
        ],
        after: [
          "For details of prohibited content, check Tavily's latest Terms of Service and Acceptable Use Policy.",
        ],
      },
      {
        heading: "2. Safeguards",
        paragraphs: [
          "To deter searches that violate Tavily's terms, TSF Closet may apply safeguards such as inspecting and refusing search queries and restricting what is searched.",
          "As a result, regardless of the conversation, the web search alone may not run, or search queries may be restricted or changed.",
          "However, these safeguards do not guarantee that every inappropriate or terms-violating input or search result will be detected or prevented.",
          "You remain responsible for complying with Tavily's terms, whether or not safeguards are in place.",
        ],
      },
      {
        heading: "3. Information that is sent",
        paragraphs: [
          "Web search does not send the conversation text itself. Only the search keywords that TSF Closet creates from the conversation are sent to Tavily.",
          'You can check the keywords that were sent under "Looked up" in Serena\'s reply. When a search is skipped because it may violate the terms, the keywords that were not sent are shown there as well.',
          'Weather lookups ("Let Serena check the weather") use Open-Meteo instead of Tavily and send only the configured location.',
        ],
      },
      {
        heading: "4. API key and fees",
        paragraphs: [
          "Web search uses the Tavily API key that you obtained and set yourself.",
          "You are responsible for managing your API key, your Tavily account, API usage, fees, and anything else arising from your agreement with Tavily.",
          "TSF Closet makes no guarantees regarding Tavily fees, API usage limits, account suspension, or anything else arising from your agreement with Tavily.",
        ],
      },
      {
        heading: "5. Web search results",
        paragraphs: [
          "Web search results are obtained from information provided by Tavily and third parties on the internet.",
          "TSF Closet does not guarantee the accuracy, completeness, timeliness, legality, safety, non-infringement, appropriateness, or fitness for a particular purpose of search results.",
          "Search results may contain inaccurate, inappropriate, or unintended information, or information that may infringe the rights of third parties.",
          "When using search results, check the content yourself and, where necessary, consult primary sources or other reliable sources.",
        ],
      },
      {
        heading: "6. Restrictions",
        paragraphs: [
          "TSF Closet may refuse or restrict web searches when it determines that they may violate these terms or Tavily's terms.",
          "TSF Closet may also change the specifications or terms of this feature in response to changes in Tavily's specifications, Terms of Service, Acceptable Use Policy, or other external services.",
        ],
      },
    ],
    consent:
      'By selecting "Agree and turn on", you agree to the above and to the detailed notes.',
    link: "Tavily Acceptable Use Policy",
    accept: "Agree and turn on",
    cancel: "Cancel",
    read: "Read the web search terms",
    close: "Close",
  },
  characterChatWeather: "Let Serena check the weather",
  characterChatWeatherDesc:
    "Serena checks the current weather at the configured location only when you ask about the weather or what to wear. Weather data comes from Open-Meteo and needs no API key.",
  characterChatWeatherUnavailable:
    "WEATHER_LOCATION (e.g. Tokyo) is not set on the server, so the weather is not checked even when this is on. Set it in .env (config.env for the packaged build) and restart the server.",
  adventureSection: "TSF Scenario",
  adventureEnabled: "Show TSF Scenario in the menu",
  adventureEnabledDesc:
    "Shows the standalone visual-novel mode that starts from a transformed state in the main menu. When off, its screens (including the BGM test) cannot be opened.",
  adventureEnableCompositeScene:
    "Draw background and character together (default)",
  adventureEnableCompositeSceneDesc:
    "Default for new Adventure scenarios. When on, the full composite scene (background + character) is also regenerated in series after each sprite update, so each turn runs two image generations and takes longer. Can be overridden per scenario on the creation screen.",
  experimentalPlayMemory: "Play Memory",
  experimentalPlayMemoryDesc:
    "Use session history and user notes as context for future generations.",
  experimentalPlayMemoryWarning:
    "When Play Memory is enabled, automatic memory is generated after each chat, so completion may take 5 seconds or more longer than before.",
  nanogptSection: "NanoGPT",
  nanogptSectionNote:
    "Settings for generating with a NanoGPT subscription (a weekly input token allowance for text and a daily image allowance). They are used when TSF Closet generates text or images with NanoGPT, or when NanoGPT is chosen under “Auxiliary text generation”.",
  nanogptProviderName: "NanoGPT (NanoGPT API)",
  nanogpt: {
    status: "Connection and usage",
    statusDesc:
      "The API key goes in NANOGPT_API_KEY in the config file (.env; config.env in the portable build).",
    statusUnset: "The API key is not set",
    statusUnsetDesc: "It becomes available once you finish the steps below.",
    statusInUse: "Generating with NanoGPT",
    statusInUseDesc: "Usage is also shown at the top of each screen.",
    statusNotInUse: "The API key is set",
    statusNotInUseDesc:
      "The current setup does not generate with NanoGPT. Choose NanoGPT under “Auxiliary text generation” to use it for auxiliary generation.",
    usageTokens: "Input tokens (this week)",
    usageTokensValue: "{{used}} / {{limit}} (resets at {{reset}})",
    usageImages: "Images left (today)",
    usageImagesValue: "{{remaining}} / {{limit}} (resets at {{reset}})",
    usageCost: "Cost",
    usageCostValue: "Pay-as-you-go: about {{reference}} / Charged {{charged}}",
    usageUnknown: "Not available",
    keyKind: "API key type",
    keySubscriptionOnly:
      "Subscription only (nothing is paid from your balance even after the allowance runs out)",
    keyOverflow: "A key that can also pay from your balance",
    keyOverflowWarning:
      "With this API key, generation is paid from your NanoGPT balance once the subscription allowance runs out. To avoid charges beyond the allowance, create a “Subscription only” API key on NanoGPT and replace NANOGPT_API_KEY.",
    refresh: "Reload usage",
    restartStep:
      "Restart TSF Closet and reload this page. Setup is finished when the status above says “The API key is set” or “Generating with NanoGPT”.",
    textModel: "Text model",
    textModelDesc: "The model that generates text on NanoGPT.",
    textModelNote: "Some models may tone down or decline adult content.",
    defaultMark: "(default)",
    inputMultiplier: "(input tokens ×{{multiplier}})",
    inputMultiplierShort: "(input ×{{multiplier}})",
    inputMultiplierNote:
      "{{model}} counts input tokens ×{{multiplier}}, so the weekly allowance runs down {{multiplier}} times as fast.",
    visionNote:
      "Only the generation that reads the current picture (making the next image prompt in normal play) uses {{model}}, which can read images.",
    visionNoteMultiplier:
      "Only the generation that reads the current picture (making the next image prompt in normal play) uses {{model}}, which can read images (its input tokens count ×{{multiplier}}).",
    imageModel: "Image model",
    imageModelDesc: "The model that draws pictures on NanoGPT.",
    editMark: "(edits the current picture)",
    imageModelNote:
      "Only {{model}} can redraw from the current picture, and attaching a costume image works only with {{model}}. The other models draw from the prompt every time, and normal play reads the current picture to write the next prompt. Expression variants are drawn with {{model}} whichever model you choose. How adult content is handled depends on the model.",
    notInUse:
      "The current setup does not generate with NanoGPT, so this setting has no effect.",
    imageNotInUse:
      "The current setup does not generate images with NanoGPT, so this setting has no effect.",
    saveFailed: "Could not save. Please choose again.",
  },
  auxTextProvider: "Auxiliary text generation",
  auxTextProviderDesc:
    'Sends the text generation that goes to NovelAI besides the main text (planning, judging, converting to image tags, summaries, JSON repair and so on) to the provider you choose. The main text (story, feelings, replies and so on) stays on NovelAI. While NovelAI generates the text, Preference Memory generation stays off until you choose a provider here, to follow NovelAI’s API usage policy. Normal play, Character Chat, TSF Scenario, Salon Management and Dollhouse stay available and switch to a flow with one text generation per action (feelings and conversation summaries are written with a button, in TSF Scenario the first press of Draw reads the scene, in Salon Management "Show the customer" gives the reaction to a styling turn, and in Dollhouse "Watch the reactions" writes the reactions to a transformation).',
  auxTextProviderDefault: "Keep NovelAI",
  auxTextProviderDefaultDesc:
    "As before, auxiliary generation also runs on NovelAI.",
  auxTextProviderOpenrouter: "OpenRouter",
  auxTextProviderOpenrouterDesc:
    "Generates with a model on OpenRouter. API fees apply for what you use.",
  auxTextProviderOpenrouterNotReady:
    "OpenRouter is not set up yet, so auxiliary generation still runs on NovelAI. Follow the steps under “Set up OpenRouter” below.",
  auxTextProviderLmstudio: "LM Studio",
  auxTextProviderLmstudioDesc:
    "Generates with LM Studio running on your own PC. There are no API fees.",
  auxTextProviderLmstudioNotReady:
    "LM Studio is not set up yet, so auxiliary generation still runs on NovelAI. Press “Set up” below.",
  auxTextProviderSelfhost: "Your own server (LiteLLM)",
  auxTextProviderSelfhostDesc:
    "Generates with the LiteLLM Proxy that you run yourself.",
  auxTextProviderSelfhostNotReady:
    "Your own server (LiteLLM) is not set up yet, so auxiliary generation still runs on NovelAI. Follow the steps under “Set up your own server (LiteLLM)” below.",
  auxTextProviderNanogpt: "NanoGPT",
  auxTextProviderNanogptDesc:
    "Generates with your NanoGPT subscription. There is no extra fee within the allowance.",
  auxTextProviderNanogptNotReady:
    "NanoGPT is not set up yet, so auxiliary generation still runs on NovelAI. Follow the steps under “Set up NanoGPT” below.",
  configSetup: {
    statusReady: "Configured",
    statusUnset: "Not configured",
    unsetDesc: "It becomes available once you finish the steps below.",
    readyNotSelected:
      "Choose this provider to use it for auxiliary generation.",
    models: "Model: {{models}}",
    baseUrl: "Server: {{url}}",
    fileStep:
      "Add the following lines to the config file (.env; config.env in the portable build). If a line with the same name already exists, change that line instead.",
    restartStep:
      "Restart TSF Closet and reload this page. Setup is finished when the status above says “Configured”.",
    openrouter: {
      title: "Set up OpenRouter",
      intro:
        "OpenRouter is a service that gives access to models from many companies with one API key. It generates with the OPENROUTER_LLM_MODEL model from the config file. API fees apply for what you use and are added to the cost display. Some models may decline adult content.",
      keyStep: "Create an API key on OpenRouter.",
      openKeyPage: "Open the OpenRouter API keys page",
      editStep:
        "Put the API key you created after OPENROUTER_API_KEY= in the lines you added.",
      note: "The model name in OPENROUTER_LLM_MODEL is an example. You can change it to the name of any model on OpenRouter.",
    },
    selfhost: {
      title: "Set up your own server (LiteLLM)",
      intro: "For people who run a LiteLLM Proxy themselves.",
      editStep:
        "Change LITELLM_BASE_URL to the address of your LiteLLM Proxy, and the two model names to the names registered in your LiteLLM Proxy. If your LiteLLM Proxy has no API key, the LITELLM_API_KEY line is not needed.",
      note: "Auxiliary generation uses both LITELLM_LLM_MODEL and LITELLM_FEELING_MODEL, depending on the kind of generation.",
    },
    nanogpt: {
      title: "Set up NanoGPT",
      intro:
        "NanoGPT is a service that gives access to text and image models with a monthly subscription. Auxiliary generation uses the text model chosen under “NanoGPT” in Settings and counts toward the weekly input token allowance of the subscription. Some models may tone down or decline adult content.",
      keyStep:
        "Create an API key on NanoGPT. If you make it a “Subscription only” key, nothing is paid from your balance even after the allowance runs out.",
      openKeyPage: "Open the NanoGPT API key page",
      editStep:
        "Put the API key you created after NANOGPT_API_KEY= in the line you added.",
      note: "The NanoGPT subscription is meant for personal use. It does not suit sharing one API key among several people.",
    },
  },
  lmstudio: {
    title: "Set up LM Studio",
    intro:
      "LM Studio is a free app that runs text generation models on your own PC. Speed depends on the PC. Some models may tone down or decline adult content. Press “Set up” to do every step below that can be done from here.",
    speedGuideSummary: "Speed guide (reference values)",
    speedGuideDesc:
      "Rough times from sending an instruction in Normal play until the picture appears. They change with the PC, the model and the length of the instruction.",
    speedGuideModel: "Model: {{model}}",
    speedGuideModelDefault: "Model: {{model}} (default)",
    speedGuideRoomyTime: "~20 sec",
    speedGuideRoomySpec:
      "CPU Intel Core i9-12900K / 128 GB of memory (plenty free) / GPU RTX 3070",
    speedGuideGpuTime: "~30 sec",
    speedGuideGpuSpec:
      "CPU Intel Core i9-12900K / 32 GB of memory / GPU RTX 3070",
    speedGuideCpuTime: "~1 min",
    speedGuideCpuSpec: "CPU Intel Core i9-12900K / 16 GB of memory / no GPU",
    speedGuideIgpuTime: "~20 sec",
    speedGuideIgpuSpec:
      "CPU AMD Ryzen 7 7840HS / 32 GB of memory / GPU AMD Radeon 780M (integrated)",
    speedGuideSmallTime: "~30 sec",
    speedGuideSmallSpec:
      "CPU Intel Core i3-5010U (2.10 GHz) / 16 GB of memory / no GPU",
    speedGuideSmallNote:
      "It is a small model, so the result follows the instruction less closely.",
    speedGuideOtherModel:
      "A model other than the default can be chosen under “Model to use” below once it has been downloaded in LM Studio.",
    location: "Where LM Studio runs",
    locationLocal: "This PC",
    locationLocalDesc: "LM Studio runs on the same PC as TSF Closet.",
    locationRemote: "Another PC on the LAN",
    locationRemoteDesc:
      "LM Studio runs on another PC at home and is used over the network.",
    model: "Model to use",
    modelIsRecommended: "This is the default model.",
    modelRecommendedIs: "The default model is {{name}}.",
    url: "URL of the other PC",
    urlPlaceholder: "http://192.168.1.20:1234",
    urlHint:
      "Enter the IP address and port of the other PC. To find the IP address, run ipconfig in Command Prompt on that PC and look for “IPv4 Address”.",
    token: "API token",
    tokenPlaceholder: "sk-lm-…",
    tokenPlaceholderSet: "Enter only to change it",
    tokenSet: "Set",
    tokenUnset: "Not set",
    tokenFromEnv: "Using LMSTUDIO_API_KEY from the config file",
    tokenHint:
      "A saved token is never shown on screen. It is also saved when you press “Set up”.",
    tokenSave: "Save token",
    tokenClear: "Remove token",
    localAuthSummary: "If authentication is turned on in LM Studio",
    localAuthHint:
      "Enter a token made in “Manage Tokens” only if “Require Authentication” is on under Developer → Local Server → Server Settings in LM Studio.",
    prepare: "Set up",
    processing: "Setting up…",
    refresh: "Check again",
    copy: "Copy",
    copied: "Copied",
    openDownloadPage: "Open the LM Studio download page",
    stepsTitle: "Steps",
    stepStateDone: "Done",
    stepStateActive: "In progress",
    stepStateTodo: "Not yet",
    stepInstallLocal: "Install LM Studio and start it once",
    stepInstallLocalDesc:
      "After you install it and start it once, it can be controlled from here. Once it has started, press “Check again”.",
    stepInstallRemote: "Install LM Studio on the other PC and start it once",
    stepServerLocal: "Start the LM Studio server",
    stepServerLocalDesc: "Press “Set up” to start it.",
    stepServerRemote: "Start the server on the other PC",
    stepServerRemoteDesc:
      "Run this command in Command Prompt (or PowerShell) on the other PC. If Windows Firewall asks, allow private networks.",
    stepAuthRemote:
      "Turn on authentication on the other PC and create a token (recommended)",
    stepAuthRemoteDesc:
      "In LM Studio on the other PC, open Developer → Local Server → Server Settings and turn on “Require Authentication”. Then choose “Manage Tokens” → “Create new token” and copy the token.",
    stepAuthRemoteNote:
      "It also works with authentication off, but then anyone on the same network can use that LM Studio.",
    stepConnectRemote: "Enter the URL and the token",
    stepDownload: "Download the model",
    stepDownloadDesc:
      "Press “Set up” to download it (the default model is about 6.3 GB; depending on the situation, it can take more than an hour).",
    stepDownloadProgress: "{{percent}}% ({{done}} / {{total}} GB)",
    stepDownloadPaused: "The download is paused. Resume it in LM Studio.",
    stepLoad: "Load the model",
    stepLoadDesc:
      "It is loaded with a context length of {{length}} so that long prompts fit.",
    stepLoadReduced:
      "Loaded with a context length of {{length}}. It gets shorter when memory is tight, and long prompts may not fit.",
    stepTest: "Run a test generation",
    stepTestDesc: "Generates one short text to confirm that it works.",
    manualSummary: "If it does not work (commands to run by hand)",
    manualLocalDesc:
      "Run these in Command Prompt (or PowerShell), from top to bottom. Then press “Check again”.",
    manualRemoteDesc:
      "Run these in Command Prompt (or PowerShell) on the other PC, from top to bottom. Then press “Check again”.",
    bannerChecking: "Checking the status",
    bannerBusy: "Setting up",
    bannerReady: "Ready to use",
    bannerReadyDesc: "{{model}} (context length {{length}})",
    bannerReadyDescNoLength: "{{model}}",
    bannerReadyNotSelected:
      "Choose this provider to use it for auxiliary generation.",
    bannerNeedsUrl: "Enter the URL of the other PC",
    bannerNeedsUrlDesc: "Enter it in step 4, then press “Set up”.",
    bannerNotInstalled: "LM Studio was not found",
    bannerNotInstalledDesc:
      "Install LM Studio, start it once, then press “Check again”.",
    bannerStopped: "The LM Studio server is not running",
    bannerStoppedDesc: "Press “Set up” to start it.",
    bannerUnreachable: "Cannot reach LM Studio on the other PC",
    bannerUnreachableDesc:
      "Check that the server is running on the other PC and that the URL is correct.",
    bannerUnauthorized: "Authentication is required",
    bannerUnauthorizedNoToken:
      "Authentication is on in LM Studio. Enter the API token.",
    bannerUnauthorizedWrongToken:
      "The API token is wrong. Enter the token you created in LM Studio again.",
    bannerUnexpected: "LM Studio returned an unexpected response",
    bannerUnexpectedDesc: "Check that the address is an LM Studio server.",
    bannerIncomplete: "Setup is not finished",
    bannerIncompleteDesc: "Press “Set up” to do the remaining steps.",
    bannerDownloading: "Downloading the model",
    bannerFailed: "Setup failed",
    bannerFailedHint:
      "If it still does not work, press “Check again” or reload the page, then try again.",
    actionSaving: "Saving your input",
    actionChecking: "Checking LM Studio",
    actionStarting: "Starting the LM Studio server",
    actionDownloading: "Downloading the model",
    actionLoading: "Loading the model (this can take about a minute)",
    actionTesting: "Running a test generation",
    errors: {
      lmstudio_url_invalid:
        "The URL is not valid. Enter it like http://192.168.1.20:1234.",
      lmstudio_url_not_local:
        "Only addresses on your local network are allowed (not servers on the internet).",
      lmstudio_url_unspecified:
        "0.0.0.0 is a listen address. Enter the IP address of the other PC.",
      lmstudio_not_configured: "The URL of the other PC is not entered.",
      lmstudio_unreachable:
        "Could not reach the LM Studio server. Check that the server is running.",
      lmstudio_timeout: "LM Studio did not respond in time.",
      lmstudio_unauthorized: "The API token is wrong or missing.",
      lmstudio_model_not_found:
        "The model was not found. Check the model name.",
      lmstudio_model_not_downloaded: "The model is not downloaded yet.",
      lmstudio_empty_response:
        "The model returned an empty response. Try again or choose another model.",
      lmstudio_cli_not_found:
        "LM Studio was not found. Install LM Studio and start it once.",
      lmstudio_start_failed:
        "Could not start the server. Open LM Studio and try again.",
      lmstudio_not_local:
        "The server can be started only when LM Studio runs on this PC.",
      lmstudio_download_failed:
        "The download failed. Check free disk space and your network, then try again.",
      lmstudio_download_paused:
        "The download is paused. Resume it in LM Studio, then press “Set up” again.",
      lmstudio_download_unsupported:
        "This LM Studio cannot download from here. Download the model in LM Studio, then try again.",
      lmstudio_unexpected:
        "LM Studio returned an unexpected response. Check that the address is an LM Studio server.",
      lmstudio_error: "LM Studio reported an error: {{message}}",
      unknown: "An error occurred: {{message}}",
    },
  },
  auxTextProviderNotInUse:
    "With the current setup no text is generated with NovelAI, so this setting has no effect.",
  novelaiAutoGeneration: "Use the previous behavior with NovelAI",
  novelaiAutoGenerationChip: "Caution",
  novelaiAutoGenerationCaution:
    "Turning this on may get your NovelAI account suspended or otherwise restricted.",
  novelaiAutoGenerationDesc:
    "With NovelAI, each press of Draw draws exactly one image and NovelAI text generation runs only once per action, following NovelAI's API usage policy (Preference Memory generation is turned off). When on, automatic and batch generation work as in earlier versions and Preference Memory generation is available again.",
  novelaiAutoGenerationWarning:
    "NovelAI's API usage policy asks that every generation be started by a person. The behavior turned on here includes generation that does not follow this policy, so your NovelAI account may be suspended or otherwise restricted.",
  novelaiAutoGenerationDisclaimer:
    "TSF Closet and its author accept no liability for any damage or loss arising from using the app with this setting turned on.",
  novelaiAutoGenerationConfirmTitle: "Switch back to the previous behavior?",
  novelaiAutoGenerationConfirmBody:
    "Please read this and decide for yourself. You can turn it off again at any time.",
  novelaiAutoGenerationConfirm: "Turn on",
  novelaiAutoGenerationCancel: "Cancel",
  experimentalSurroundings: "Generate Surroundings Image",
  experimentalSurroundingsDesc:
    "Generate an additional image showing the surrounding environment after action instructions. Currently paused: under NovelAI's policy, one action draws at most one image.",
  experimentalSurroundingsPeople: "Include bystanders in surroundings",
  experimentalSurroundingsPeopleDesc:
    "Include 2-3 reactive bystanders in the surroundings image.",
  experimentalClothingColor: "Clothing Color Consistency",
  experimentalClothingColorDesc:
    "Always specify clothing colors during transformation and preserve them during actions.",
  respectClothingLayers: "Respect Clothing Layers",
  respectClothingLayersDesc:
    "Keep underwear and covered body attributes hidden beneath normally worn outer clothing. Explicit sheer fabric, lifted clothing, or undressing instructions remain visible in the requested area.",
  linkChatToImage: "Link Chat to Image",
  linkChatToImageDesc:
    "Scroll to the corresponding chat message when navigating image history.",
  enableMultiplePeople: "Multiple People (Experimental)",
  enableMultiplePeopleDesc:
    "Allow multiple characters in generated images. When enabled, the LLM determines the number of characters based on your instructions.",
  historyLookbackCount: "History Lookback Count",
  historyLookbackCountDesc:
    "Number of recent history entries referenced when building prompts (5-20). Higher values improve consistency but consume more tokens.",
  historyLookbackTargets: "Use History Lookback For",
  historyLookbackTargetsDesc:
    "Include the configured number of recent instructions and messages in prompts for the selected operations.",
  historyLookbackTargetAction: "Action",
  historyLookbackTargetConversation: "Conversation",
  historyLookbackTargetDressUp: "Dress Up",
  historyLookbackTargetRealityAlter: "Reality Alteration",
  novelaiTextModel: "NovelAI Text Model",
  novelaiTextModelDesc:
    "Select the NovelAI model for text generation (inner monologue, prompt expansion, chat, etc.). Opus plan only.",
  novelaiTextModelGlm: "GLM 4.6 (Default)",
  novelaiTextModelXialong: "Xialong v1 (Experimental)",
  novelaiImageModelNsfw: "Image Generation Model (NSFW)",
  novelaiImageModelNsfwDesc:
    "Select the NovelAI image model used while NSFW mode is ON. V5 Full (Medium effort) uses about 40% less quota, but negative prompts are ignored for generations without a mask.",
  novelaiImageModelSfw: "Image Generation Model (Non-NSFW)",
  novelaiImageModelSfwDesc:
    "Select the NovelAI image model used while NSFW mode is OFF.",
  novelaiImageModelV45Full: "NAI Diffusion V4.5 Full (Default)",
  novelaiImageModelV5Full: "NAI Diffusion V5 Full",
  novelaiImageModelV5FullEconomy: "NAI Diffusion V5 Full (Medium effort)",
  novelaiImageModelV45Curated: "NAI Diffusion V4.5 Curated (Default)",
  novelaiImageModelV5Curated: "NAI Diffusion V5 Curated",
  novelaiUsageTitle: "V5 Usage Limit",
  novelaiUsageDesc:
    "Remaining NAI Diffusion V5 generation quota. It decreases with each generation; once exhausted, generations consume Anlas.",
  dataSection: "Data",
  reset: "Reset settings",
  resetDesc: "Reset all settings to defaults",
  resetConfirm: "Reset settings to defaults?",
  displaySection: "Display",
  fontFamily: "Font",
  fontFamilyDesc: "Change the app-wide display font",
  confirmFavoriteRemove: "Confirm favorite removal",
  confirmFavoriteRemoveDesc:
    "Show a confirmation when removing items from the favorites list. If you chose “Don’t show again”, you can re-enable it here",
  gallerySalonSessions: "Include salon visits in the gallery's All view",
  gallerySalonSessionsDesc:
    "List the sessions of customers you served in Salon mode under All in the gallery as well. When off, they are still shown under the Salon filter. Has no effect if you do not use Salon mode",
  fontPreview: "The quick brown fox jumps あいうえお 0123456789",
  fontSystem: "System Font",
  fontSystemDesc: "Use the OS system UI font",
  fontBrowserDefault: "Browser Default",
  fontBrowserDefaultDesc: "Use the browser's default font",
  fontBizUDGothicDesc: "Universal Design Gothic",
  fontNotoSansJPDesc: "Google Noto Sans for Japanese",
  fontBizUDMinchoDesc: "Universal Design Mincho (serif)",
  fontInterDesc: "Modern sans-serif for English",
  fontRobotoMonoDesc: "Monospace font (English)",
  newSettingsScreen: "Use new settings screen",
  searchPlaceholder: "Search settings…",
  searchAria: "Search settings",
  searchClear: "Clear search",
  searchNoResults: "No settings match “{{query}}”",
  categoryNavLabel: "Settings categories",
  selfProfile: {
    sectionTitle: "Character Settings for Self Mode",
    inputLabel: "Describe the personality you want to use",
    inputPlaceholder:
      "e.g. I'm a college student in my 20s who likes anime and reading. I have a laid-back personality.",
    generateButton: "Auto-generate Personality",
    generating: "Generating...",
    generateError: "Failed to generate personality",
    saved: "Settings saved",
    saveError: "Failed to save settings",
    displayName: "Display Name",
    displayNamePlaceholder: "Name shown in chat",
    personality: "Personality",
    reactionStyle: "Reaction Style",
    reactionStyles: {
      default: "Default",
      bold: "Bold",
      gentle: "Gentle",
      cheerful: "Cheerful",
      shy: "Shy",
      calm: "Calm",
      passionate: "Passionate",
    },
    pronoun: "Pronoun",
    gender: "Gender",
    genders: {
      man: "Male",
      woman: "Female",
    },
    interests: "Interests",
    interestsPlaceholder: "Comma-separated (e.g. anime, gaming, reading)",
    tsfAttitude: "TSF Attitude",
    saving: "Saving...",
    saveButton: "Save Settings",
    currentProfile: "Current Settings",
    editButton: "Edit",
  },
  memory: {
    sectionTitle: "Preference Memory",
    description:
      "Generates summaries and titles based on your most recent play sessions and saves your preferred scenarios and sexual preferences as text within the game. These saved preferences are treated as top-priority instructions when generating outfits, altering reality, and determining actions, potentially leading to the creation of more desirable scenarios.",
    sessionCountLabel: "Number of recent sessions to include",
    sessionCountAll: "All",
    regenerateLabel: "Regenerate summaries and titles that already exist",
    generateButton: "Generate Memory",
    confirmTitle: "Confirm Memory Generation",
    confirmDescription:
      "This will batch-generate summaries and titles for the selected sessions, analyze the favored situations from them, and save the result as memory text.",
    confirmRegenerateNote:
      "Existing summaries and titles will also be regenerated.",
    confirmEstimate:
      "Estimated time: about {{minutes}} min ({{count}} sessions x ~20s)",
    confirmStart: "Start Generation",
    confirmCancel: "Cancel",
    progressTitle: "Generating memory...",
    phaseSummarizing: "Generating summaries and titles",
    phaseAnalyzing: "Analyzing preferences",
    phaseMerging: "Consolidating analysis results",
    progressStatus: "{{processed}} / {{total}} processed",
    progressAnalyzing: "{{processed}} / {{total}} chunks processed",
    progressMerging: "Consolidating the analysis results...",
    progressCurrent: "Processing session: {{sessionId}}",
    progressCancel: "Cancel",
    progressCancelling: "Cancelling...",
    downloadAnalysis: "LLM analysis data",
    downloadAnalysisPreparing: "Preparing analysis data...",
    downloadAnalysisDownloading: "Saving...",
    downloadAnalysisHint:
      "Download the instructions and results for each chunk. This file contains play history and preference data, so share it carefully.",
    downloadAnalysisPreparingHint:
      "Available after the chunks have been prepared",
    downloadAnalysisError: "Failed to download analysis data",
    statusCompleted: "Memory generation completed",
    statusCompletedWithErrors:
      "Memory generation completed (some sessions had errors)",
    statusFailed: "Memory generation failed",
    statusCancelled: "Memory generation cancelled",
    textAreaLabel: "Memory content (editable)",
    textAreaPlaceholder:
      "Generated memory will appear here. You can edit it freely.",
    saveButton: "Save Memory",
    saving: "Saving...",
    saved: "Memory saved",
    saveError: "Failed to save memory",
    startError: "Failed to start memory generation",
    statusFetchError: "Failed to fetch progress",
  },
  playMemory: {
    sectionTitle: "Play Memory",
    system: "Automatic Memory",
    user: "User Memory",
    systemPlaceholder: "Generated after the next completed interaction.",
    userPlaceholder: "Enter settings or preferences to keep in this session",
    updatedAt: "Updated: {{value}}",
    regenerate: "Regenerate Automatic Memory",
    regenerating: "Regenerating Automatic Memory...",
    save: "Save User Memory",
    saving: "Saving...",
    error: "Failed to update play memory",
    updateWarning:
      "The result was saved, but the automatic memory could not be updated.",
    manualOnlyNote:
      "When NovelAI writes all text, the automatic memory is not updated after each turn. Press “Regenerate Automatic Memory” to take in the first 30 interactions.",
    continue: "Take in the rest ({{count}} left)",
    continueNote:
      "Each press adds the next 30 interactions to the current automatic memory. “Regenerate Automatic Memory” starts over from the beginning.",
  },
  live2d: {
    sectionTitle: "Live2D model",
    description:
      "Shows the guide character (Serena) as a Live2D model. The model itself ships with the app, but Live2D Cubism Core, which is needed to render it, does not. Follow the steps below to install it, then pick Live2D from Appearance in character chat. Until then the 2D portrait is used.",
    statusChecking: "Checking\u2026",
    statusReady: "Installed",
    statusMissing: "Not installed",
    recheck: "Check again",
    guideTitle: "Installing Live2D Cubism Core",
    step1: "Download the Cubism SDK for Web from the official Live2D site.",
    step2: "Take the following file out of the downloaded ZIP.",
    step3: "Place that file in the folder that matches how you run the app.",
    step3Single: "Place that file in the folder below.",
    pathPackaged: "Using the packaged build",
    pathDev: "Running from source",
    step4: "Restart the app and reload the browser.",
    step5:
      "Open \u201cTalk with Serena\u201d in character chat and pick Live2D from Appearance.",
    openDownload: "Open the download page in a browser",
    licenseNote:
      "Live2D Cubism Core is distributed under the Live2D Proprietary Software License. It is not bundled with this app, so please obtain it yourself after agreeing to the license.",
    licenseLink: "Live2D Proprietary Software License Agreement",
  },
  avatar: {
    sectionTitle: "3D models (VRM)",
    description:
      "Register 3D models shown instead of the partner in the TSF scenario face-to-face mode. Only VRM (0.x / 1.0) is supported. Convert FBX or PMX to VRM first (Unity + UniVRM, or the Blender VRM add-on). Follow each model's own license terms.",
    namingRule:
      "Outfit variants of the same character can be registered together. When a file is named “Character_Outfit_HairVer.vrm”, everything before the first “_” becomes the character name automatically (e.g. Sakura_Swimsuit_TiedHair.vrm → character “Sakura”, variant “Swimsuit TiedHair”). You can regroup any model later with “Edit character”. When a character has two or more variants, face-to-face mode switches the model to match the partner changing clothes.",
    dropZone: "Drop VRM files here, or click to choose (multiple allowed)",
    dropActive: "Drop to register",
    uploading: "Registering {{name}}…",
    uploadingProgress: "Registering {{name}}… ({{index}}/{{total}})",
    uploadPartialFailure: "{{failed}} file(s) failed to register: {{names}}",
    empty: "No 3D models are registered.",
    ungrouped: "No character set",
    variantCount: "{{total}} variants",
    summary: "{{total}} registered · {{characters}} characters",
    summaryEmpty: "No models registered",
    showVariants: "Show variants",
    hideVariants: "Hide variants",
    autoClassify: "Auto-classify from file names",
    autoClassifyHint:
      "For models whose name (the file name at registration, or the name embedded in the VRM) follows “Character_Outfit_HairVer”, fills in only a missing character or an empty variant description. Existing groupings are left unchanged.",
    autoClassifyDone: "Classified {{total}} model(s).",
    autoClassifyNone: "No model could be classified from its file name.",
    characterGroupHint:
      "In face-to-face mode the model switches among these when the partner changes clothes.",
    renameCharacter: "Rename character",
    renameCharacterPrompt:
      "New character name (applies to all {{total}} models)",
    editCharacter: "Edit character",
    modelName: "Model name",
    characterName: "Character name",
    characterNamePlaceholder: "Leave empty to ungroup",
    variantLabel: "Variant description",
    variantLabelPlaceholder: "e.g. Swimsuit, tied hair",
    variantLabelHint:
      "Used as the hint for choosing the outfit to change into. Keep it short and describe the outfit and hairstyle.",
    save: "Save",
    cancel: "Cancel",
    author: "Author",
    license: "License",
    size: "Size",
    registeredAt: "Registered",
    spec0: "VRM 0.x",
    spec1: "VRM 1.0",
    preview: "Preview",
    rename: "Rename",
    renamePrompt: "New name",
    delete: "Delete",
    deleteConfirm:
      "Delete “{{name}}”? Scenarios using this model fall back to the sprite.",
    limit: "Up to {{size}} MiB per file",
    errors: {
      notVrm: "Not a VRM file. Convert the model to VRM (.vrm) and try again.",
      tooLarge: "The file is too large.",
      failed: "Registration failed.",
      loadFailed: "Could not load the list.",
    },
    previewTitle: "3D model preview",
    previewExpression: "Expression",
    previewGesture: "Gesture",
    previewPlay: "Play gesture",
    previewHint:
      "There is no voice here, so the mouth stays still. Use this to check expressions and gestures only.",
    close: "Close",
    expressions: {
      neutral: "Neutral",
      happy: "Happy",
      sad: "Sad",
      angry: "Angry",
      surprised: "Surprised",
      relaxed: "Relaxed",
    },
    gestures: {
      idle: "None",
      nod: "Nod",
      shake_head: "Shake head",
      tilt_head: "Tilt head",
      lean_forward: "Lean forward",
      lean_back: "Lean back",
      look_away: "Look away",
      bounce: "Bounce",
      bow: "Bow",
      look_down: "Look down",
      perk_up: "Perk up",
      shrink: "Shrink",
      sway: "Sway",
      double_bounce: "Double bounce",
      wave_hand: "Wave hand",
      raise_hand: "Raise hand",
      reach_out: "Reach out",
      cheer: "Cheer",
    },
  },
  speech: {
    sectionTitle: "Speech Synthesis (AivisSpeech)",
    section1Title: "1. Engine settings",
    section2Title: "2. Model download",
    section3Title: "3. Speaker and style settings",
    quickStartTitle: "Quick start (recommended)",
    quickStartStep1:
      "Check install directory, and change it if needed (default: project-root contrib/AivisSpeech).",
    quickStartStep2:
      "Run 'Prepare engine in one click' to download, extract, and start the engine.",
    quickStartStep3:
      "Then download and install a model, and fetch speaker list.",
    quickStartStep4:
      "Select speaker/style to enable audio play and download on character replies.",
    prepareEngine: "Prepare engine in one click",
    runEnginePreparation: "Run engine preparation",
    refreshStatus: "Refresh status",
    stopEngine: "Stop engine",
    showAdvanced: "Show advanced settings",
    hideAdvanced: "Hide advanced settings",
    openModelUrl: "Open model page in browser",
    enable: "Enable Text-To-Speech",
    enableDesc:
      "When enabled, show audio play/download buttons on character replies during gameplay.",
    useGpu: "Use GPU",
    useGpuDesc: "CPU is default. Enable only when GPU runtime is available.",
    engineDir: "AivisSpeech install directory",
    enginePort: "Engine port",
    enginePortDesc:
      "Port the speech synthesis engine listens on. The default is {{port}}. Change it when that port is already used by another program. Changing it clears the selected speaker and style.",
    enginePortInvalid: "Port must be an integer between 1 and 65535.",
    engineEndpoint: "Endpoint: {{url}}",
    externalEngineTitle: "Connected to a VOICEVOX-compatible engine",
    externalEngineDesc:
      "A VOICEVOX-compatible engine is answering on this port. It is not AivisSpeech, so engine download/startup and voice model (.aivmx) installation are unavailable. Start and manage the engine on that engine's own side.",
    externalEngineTerms:
      "Complying with the terms of the connected engine and its voice libraries is your responsibility. This app does not guarantee support for any particular third-party engine.",
    actionChangeEnginePort: "Changing the engine port",
    modelDir: "Model directory",
    engineUrl: "AivisSpeech download URL",
    modelUrl: "Model download URL",
    engineZipPath: "Engine zip path",
    modelFilePath: "Model file path",
    downloadEngine: "Download engine",
    extractEngine: "Extract zip",
    startEngine: "Start engine",
    restartEngine: "Restart engine",
    gpuRestartHint: "CPU/GPU setting changed. Restart the engine to apply it.",
    gpuNextStartHint:
      "CPU/GPU setting changed. It will be applied the next time the engine starts.",
    downloadModel: "Download model",
    installModel: "Install model",
    fetchSpeakers: "Fetch speakers",
    speaker: "Speaker",
    style: "Style",
    outputFormat: "Audio format",
    notSelected: "Not selected",
    status: "Status",
    statusFailed: "Status check failed",
    statusReady: "Ready",
    statusBusy: "Processing...",
    statusError: "An error occurred",
    statusIdle: "Engine not running",
    statusIdleDesc: "Run preparation to start the engine",
    processing: "Processing...",
    engineControlsLabel: "Engine controls",
    detailsSummary: "Details (technical)",
    currentActionLabel: "Current action",
    setupStageLabel: "Progress stage",
    engineProcessLabel: "Engine process",
    engineHttpLabel: "Engine HTTP",
    enginePidLabel: "PID",
    engineManagedLabel: "Management",
    engineManagedYes: "App managed",
    engineManagedNo: "Externally started",
    actionIdle: "Idle",
    actionFailed: "Failed",
    actionDownloadEngine: "Downloading engine",
    actionExtractEngine: "Extracting zip",
    actionStartEngine: "Starting engine",
    actionRestartEngine: "Restarting engine",
    actionStopEngine: "Stopping engine",
    actionDownloadModel: "Downloading model",
    actionInstallModel: "Installing model",
    actionFetchSpeakers: "Fetching speakers",
    stage: {
      initial: "Not started",
      engine_downloaded: "Engine downloaded",
      engine_extracted: "Engine extracted",
      engine_started: "Engine started",
      model_downloaded: "Model downloaded",
      model_installed: "Model installed",
      speakers_ready: "Speakers ready",
    },
    engineDownloaded: "Engine zip saved: {{path}}",
    engineExtracted: "Engine extracted: {{runExe}}",
    engineStarted: "Engine started: {{status}} (pid: {{pid}})",
    engineAlreadyReady:
      "Engine is already running or available. Preparation was skipped.",
    engineRestarted: "Engine restarted: {{status}} (pid: {{pid}})",
    engineStopped: "Engine stopped: {{status}} (pid: {{pid}})",
    preparingStep: "Preparing engine {{step}}/{{total}}...",
    prepareDone: "Engine preparation completed (pid: {{pid}} / zip: {{path}})",
    modelDownloaded: "Model saved: {{path}}",
    modelInstalled: "Model installed",
    speakersFetched: "Fetched speakers ({{count}})",
    engineZipRequired: "Set an engine zip path first",
    modelPathRequired: "Set a model file path first",
    modelGuideOpened: "Opened manual model placement guide",
    modelGuideTitle: "Manual model download guide",
    modelGuideIntro: "Download the model from the following URL.",
    modelGuideTargetFile: "For target file {{fileName}},",
    modelGuideFolderIntro: "Open Explorer and enter the following path.",
    modelGuidePlaceFile: "Place {{fileName}} into this folder.",
    modelPlacementHint: "Place the model into this path ({{path}})",
    modelGuideClosedReadyInstall:
      "After placing {{fileName}}, run model install",
    modelDownloadBlocked:
      "Automatic model download was blocked. If Cloudflare is in front, open the model page in your browser, download manually, then set model file path and run install.",
    operationFailed: "Operation failed: {{message}}",
    actionHealthCheck: "Checking health",
    linuxNoticeTitle: "Running on Linux",
    linuxManagedDesc:
      "On Linux, the speech synthesis engine is managed via Docker Compose. It cannot be started or stopped from the app. Start the container with the command below, then use the health check to confirm connectivity.",
    linuxHealthCheck: "Run health check",
    linuxModelRestartHint:
      "After placing the model, restart the container with `{{command}}` to apply it.",
  },
};
