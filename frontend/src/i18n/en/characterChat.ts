export const characterChat = {
  title: "Character Chat",
  hub: {
    intro:
      "Talk one-on-one with a character outside the TSF scenario. The character keeps your tastes and past play in mind, and the appearance can be chosen from past images.",
    baseSection: "Guide character",
    baseIntro:
      "The resident guide of TSF Closet. She remembers your tastes and past play, looks things up when you ask about recent sessions or tendencies, and can talk about the app itself.",
    openBase: "Talk with Serena",
    createSection: "Talk with a character from a session",
    createIntro:
      "Bring back a character from a past play session with the feelings, history and appearance they had at that point.",
    createButton: "Create from a session",
    generatePortraitToggle: "Generate a portrait",
    generatePortraitToggleHint:
      "When on, the chosen image is not used as is; a full-body portrait is drawn from the appearance tags (image generation takes a while). When off, the chosen image becomes the appearance as is.",
    pickerTitle: "Choose the appearance and moment to talk with",
    threadsSection: "Continue a conversation",
    threadsEmpty: "No conversations yet.",
    filterLabel: "Filter conversations by kind",
    filter: {
      all: "All",
      base: "Guide",
      session: "Session",
      adventure: "Scenario",
      character: "Characters",
    },
    filterEmpty: "No conversations of this kind yet.",
    kindCharacter: "Character",
    characterSection: "Talk with a character you made",
    characterIntro:
      "Talk with a character whose name, pronoun, personality, knowledge and look you set on the Characters screen.",
    characterButton: "Choose a character",
    characterManage: "Manage characters",
    characterPickerTitle: "Choose a character to talk with",
    characterPickerEmpty:
      "No characters yet. You can create one on the Characters screen.",
    characterPickerCreate: "Create a new character",
    characterPickerLoading: "Loading characters...",
    characterPickerFailed: "Could not load characters.",
    kindBase: "Guide",
    kindAdventure: "Scenario",
    kindSession: "From a session",
    messageCount: "{{count}} messages",
    lastMessageEmpty: "(no messages yet)",
    delete: "Delete this conversation",
    deleteTitle: "Delete this conversation?",
    deleteBody:
      "The conversation with {{name}} and its portrait will be deleted. This cannot be undone.",
    deleteConfirm: "Delete",
    cancel: "Cancel",
    loading: "Loading...",
    creating: "Preparing the character...",
  },
  room: {
    back: "Back to list",
    backToScenario: "Back to the scenario",
    adventureFollow: "Follow the scenario's look",
    adventureFollowHint:
      "Returns to the default for the display mode (the latest scene image with the partner in composite mode, otherwise the latest portrait) and keeps following the scenario afterwards.",
    adventureUsePartnerPortrait: "Use the partner's portrait",
    adventureUseScene: "Use the scene image",
    adventureRedrawFromScene: "Draw a portrait from the scene image",
    adventureRedrawFromSceneHint:
      "Draws a full-body portrait from the appearance tags, using the latest scene image with the partner as the reference (image generation takes a while).",
    preciseEconomyHint:
      "Precise references are not available in V5 Full economy mode. Use a V4.5 model or a V5 model other than economy mode.",
    adventurePreciseToggle: "Use precise reference",
    adventurePreciseHint:
      "When on, the scene image is sent as a character reference, which costs extra Anlas per reference.",
    adventureAnlasBody:
      "Draws the portrait with a precise reference. Each reference costs extra Anlas. Continue?",
    adventureUnavailable:
      "This scenario has ended or been deleted. The appearance can only be changed within this chat.",
    adventureNoImage: "No image available",
    avatarSection: "Character display",
    avatarLive2d: "Live2D",
    avatarLive2dHint:
      "Serena's bundled model with expressions, blinking and speech lip sync. Switch between full and close views. While a costume is shown, that is what she is wearing; clothes changed in the conversation stay on the 2D portrait.",
    avatarLive2dCurrent: "Showing: Live2D ({{costume}})",
    // Display names of the bundled Live2D costumes; the ids live in LIVE2D_COSTUMES
    live2dCostumes: {
      dress: "Gown",
      princess: "Princess",
      bunny: "Bunny",
    },
    avatarLive2dUnavailable:
      "The Live2D SDK is not installed, so this cannot be selected. See \u201cLive2D model\u201d in Settings for the setup steps.",
    live2dSdkPathPackaged: "Packaged build: backend/static/live2d/vendor/",
    live2dSdkPathDev: "Running from source: frontend/public/live2d/vendor/",
    live2dCamera: "Live2D framing",
    live2dFull: "Full body",
    live2dPortrait: "Close up",
    live2dLoading: "Loading Live2D…",
    live2dFailed:
      "Live2D could not be displayed. Using the portrait instead. Select it again in Appearance to retry.",
    avatarCurrent: "Showing: {{name}} ({{source}})",
    avatarCurrentNone: "No 3D model (showing the 2D portrait)",
    avatarAuto: "Automatic (default)",
    avatarAutoHint:
      "Characters with a 3D model set on the Characters screen use that model, the guide uses the bundled dedicated model, scenario characters use the face-to-face model of the scenario, and otherwise a registered model whose character name matches.",
    avatarNone: "Use the 2D portrait",
    avatarRegistered: "Choose a registered model",
    avatarRegisteredLoading: "Loading the model list...",
    avatarRegisteredEmpty:
      'No 3D models are registered. You can add them under "3D Model (VRM)" in the settings screen.',
    avatarRegisteredFailed: "Could not load the model list",
    avatarSourceBundled: "bundled model",
    avatarSourceRegistered: "registered model",
    avatarSourceCharacter: "character setting",
    avatarSourceRun: "scenario setting",
    avatarMissing:
      "The chosen 3D model has been deleted, so the selection went back to automatic.",
    appearanceTagsOnly:
      'Only the appearance tags were updated. The displayed model does not change. Use "Redraw portrait" in the Appearance menu to draw the portrait.',
    portraitPendingNotice:
      'The portrait has not been drawn yet. Press "Draw new look" on the stage to draw one image.',
    portraitPendingLabel:
      "The portrait for the new look has not been drawn yet",
    changeQueuedNotice:
      'The portrait has not changed yet. Press "Draw new look" on the stage to make appearance tags from the request and draw one image.',
    changeQueuedModelNotice:
      'A model is displayed, so the look does not change. Press "Redraw portrait" in the Appearance menu to make appearance tags from the request and draw one image.',
    changeTagsBusy: "Turning the request into appearance tags...",
    pendingChangeTitle: "Outfit request (not drawn yet)",
    pendingChangeHint:
      'Press "Draw new look" or "Redraw portrait" to make appearance tags from this request and draw.',
    drawPendingPortrait: "Draw new look",
    changeAppearance: "Change appearance",
    appearancePickerTitle: "Choose an image for the appearance",
    regeneratePortrait: "Redraw portrait",
    regeneratePortraitHint:
      "Redraw the full-body portrait from the current appearance tags (image generation takes a while)",
    appearanceMenu: "Appearance",
    lightingHeading: "Lighting",
    lightingHint:
      "How light falls on the 3D model. Also applies to TSF scenarios and the settings preview.",
    lightingUnavailable:
      "Available while a 3D model is shown (has no effect on 2D portraits or Live2D).",
    lightingPresets: {
      standard: "Standard",
      bright: "Bright",
      sunset: "Sunset",
      night: "Night",
    },
    expressionMenu: "Expression",
    cameraHeading: "Camera",
    cameraFramings: {
      full: "Full body",
      upper: "Upper body",
      face: "Face",
    },
    cameraLive2dNote: "For Live2D, use the zoom toggle on the stage.",
    cameraPortraitNote: "Available while a 3D model is shown.",
    expressionHeading: "Expression",
    expressionReset: "Back to the reply's expression",
    expressionHint:
      "The chosen expression stays until the next reply arrives or you go back to the reply's expression.",
    expressionMissingNote:
      "Disabled expressions are not provided by this model. The chosen expression stays until the next reply arrives.",
    expressionLive2dNote: "Live2D supports neutral, happy, sad and angry.",
    expressionPortraitNote:
      "Draw expression variants below to try expressions on a 2D portrait.",
    expressionPortraitVariantsNote:
      "You can try the expressions you have drawn. They also switch automatically to match each reply.",
    expressionVariantsHeading: "Expression variants (2D portrait)",
    expressionVariantsHint:
      "Draws the current portrait again with only the expression changed. ✓ marks the expressions already drawn.",
    expressionVariantsNoPortrait:
      'There is no portrait to start from. Draw one first from the "Appearance" menu.',
    expressionPreciseHint:
      "When on, the current portrait is sent as a precise reference (character reference); each reference costs extra Anlas.",
    expressionVariantsProgress:
      'Drawing "{{expression}}" ({{current}}/{{total}})',
    expressionVariantsGenerate: "Draw the chosen expressions ({{count}})",
    expressionVariantsCost:
      "Generates one image per expression (this takes a while). Redraw the variants after redrawing the portrait.",
    expressionVariantsOnePerClick:
      "Draws one expression at a time (one image per press). Redraw the variants after redrawing the portrait.",
    expressionAnlasBody:
      "The expression variants will be drawn with a precise reference. Each reference costs extra Anlas. Continue?",
    gestureHeading: "Gesture",
    gestureUnavailable: "Gestures can be tried while a 3D model is shown.",
    resetAppearance: "Back to the first appearance",
    resetAppearanceHint:
      "Restores the appearance from when the character was created (the bundled portrait, or the chosen image and its tags). No image generation.",
    resetAppearanceUnavailable: "This is already the first appearance",
    generatePortrait: "Generate portrait",
    portraitMissing:
      'No portrait image. Place an image at backend/images/character_chat/{{file}}, or use "Generate portrait" to draw one from the appearance tags.',
    portraitMissingCharacter:
      'No portrait yet. Use "Generate portrait" to draw one from the appearance tags.',
    portraitBusy: "Drawing the portrait...",
    portraitBusyHint:
      "Image generation can take about a minute. It keeps running if you leave this screen and is applied when you come back.",
    appearanceUpdating: "Changing the appearance...",
    sourceBase: "Bundled portrait",
    sourceSession: "Session image",
    sourceCharacter: "character's portrait",
    sourcePromptExpander: "Prompt Expander image",
    sourceStanding: "Generated portrait",
    appearanceTitle: "Current appearance",
    appearanceTags: "Appearance tags",
    summaryTitle: "Conversation summary",
    summaryEmpty: "A summary appears here as the conversation goes on.",
    summarize: "Remember the talk so far",
    summarizeHint:
      "Adds the messages not yet summarized to the conversation summary (runs text generation once).",
    summaryDone: "The conversation so far was remembered",
    summaryDoneHint:
      'You can read it under "Conversation summary" in the right panel.',
    summaryDoneMore:
      "Some messages are still not summarized. Press again to add the rest.",
    summaryEmptyResult: "No summary text came back. Please try again.",
    sound: "Sound settings",
    voiceEnable: "Read replies aloud",
    voiceEnableHint: "Reads each reply with AivisSpeech once it is complete.",
    voiceReplay: "Read this reply aloud",
    voiceReplayHint: "Read this reply aloud (stops if playing)",
    log: "Log",
    logTitle: "Conversation log",
    close: "Close",
    details: "Character info",
    notFound: "This conversation was not found.",
  },
  thread: {
    emptyHint: "Say something to {{name}}.",
    you: "You",
    phase: {
      plan: "Checking memories...",
      search: "Looking up current information...",
      propose: "Thinking of a play to recommend...",
      reply: "Thinking about a reply...",
      portrait: "Redrawing the portrait...",
      memory: "Organizing the conversation...",
    },
    lookups: "Looked up: {{kinds}}",
    lookupWithQuery: '{{kind}} "{{query}}"',
    citationQuery: "Search terms: {{query}}",
    citationWebQuery: "Sent to web search: {{query}}",
    citationRefusedQuery: "Not sent to web search: {{query}}",
    lookupRefused: "{{kind}} (skipped under the search service's terms)",
    citationSources: "Sources",
    citationOpenSession: "Open this session in the gallery",
    citationNoText: "The content was not recorded for this reply.",
    lookupKind: {
      recent_sessions: "recent sessions",
      session_detail: "session detail",
      search_sessions: "past play search",
      tendencies: "tendencies and statistics",
      recent_adventures: "TSF scenarios",
      web_search: "web search",
      weather: "weather",
      app_updates: "release notes",
    },
    appearanceChanged: "Appearance changed",
    appearanceChangeQueued: "Outfit request received",
  },
  input: {
    placeholder: "Say something to {{name}}",
    send: "Send",
    hint: "Press Enter to send, Shift+Enter for a new line",
  },
  proposal: {
    chip: "Ask for a recommended play",
    chipHint:
      "Serena suggests one play to try next, based on your tastes and past play.",
    requestMessage: "What play would you recommend?",
    label: "Recommended play",
    character: "Character",
    selfMode: "Self Mode",
    firstInstruction: "First instruction",
    startNote:
      "Starting puts the first instruction in the input box. Check it before sending.",
    start: "Start playing with this character",
    starting: "Preparing the play...",
    startFailed: "Could not start the play.",
    legacyCharacter:
      'This character has moved to the Characters screen. Start it from "Play as this character" there.',
    selfProfileMissing:
      "Character settings for Self Mode are not configured yet, so this cannot start. Please set them up in settings first.",
  },
  panel: {
    title: "Memory and info",
    memory: "User memory",
    memoryHint:
      "Read fresh on every reply and used to pick topics and be considerate.",
    memoryEmpty:
      "No user memory yet. You can generate and edit it in Settings > Memory.",
    openSettings: "Open settings",
    summary: "Conversation summary",
    summaryHint: "Updated automatically every several messages.",
    summaryHintManual:
      'When messages pile up, "Remember the talk so far" appears above the input box. Press it to update.',
    session: "Session overview",
    sessionHint:
      "The state of the session when the character was created (it does not follow later progress).",
    sessionSummaryEmpty:
      "No summary has been generated for this session yet (you can generate one from the gallery).",
    updatedAt: "Last played: {{date}}",
    stage: "Mental stage",
    stats: "Bloom {{bloom}} / Shame {{shame}} / Adaptation {{adaptation}}",
    transformations: "Transformations: {{count}}",
    selfMode: "Self-mode session",
    selfModeDesc:
      "Parameter tracking is disabled. Replies follow the self profile and what happened in the session.",
    attributes: "Granted attributes",
    timeline: "Timeline (oldest first)",
    outfit: "Outfit",
    playMemory: "Play memo",
    appearance: "Appearance",
    avatar: "Character display",
    adventure: "Scenario status",
    adventureHint:
      "Live values of the linked TSF scenario, read fresh on every reply.",
    affection: "Affection {{value}} ({{stage}})",
    day: "Day {{day}} {{slot}}",
    dating: "Dating",
    gifts: "Gifts given",
    milestones: "Milestones reached",
    recentScenes: "Recent scenes",
    speechStyle: "Speech style",
    character: "Character settings",
    characterHint:
      "These are the character's own settings. Changes here also apply to this character's other conversations and to normal-play cast members.",
    characterOpen: "Open on the Characters screen",
    characterLoading: "Loading the character...",
    characterLoadFailed: "Could not load the character.",
    characterMissing:
      "The linked character has been deleted. The conversation continues with the current name and pronoun.",
    characterSessionIntro:
      "You can add character settings such as personality, speech style and knowledge to this session's person. The session history stays as it is.",
    characterCreateFromThread:
      "Create a character from the current name and look",
    characterChoose: "Add a character you made",
    characterUnlink: "Remove the character settings",
    characterUnlinkHint:
      "When removed, the name and pronoun return to the session's person. The character itself is kept.",
    characterUnavailableBase:
      "Character settings cannot be added to the guide character.",
    characterUnavailableAdventure:
      "A scenario person's settings are decided by the scenario.",
    characterAppearanceNote:
      "Change the look during a conversation from the Appearance menu. The character's own look and portrait are edited on the Characters screen.",
    runMissing:
      "This scenario has ended or been deleted (showing the last known state).",
    timelineType: {
      dress_up: "dress-up",
      reality_alter: "alter",
      action: "action",
      conversation: "talk",
      image_only: "image",
    },
  },
  errors: {
    loadFailed: "Could not load the conversation",
    sendFailed: "Failed to send",
    portraitFailed: "Could not draw the portrait",
    createFailed: "Could not create the character",
    appearanceFailed: "Could not change the appearance",
    avatarFailed: "Could not switch the character display",
    deleteFailed: "Could not delete the conversation",
    linkFailed: "Could not change the character settings",
    expressionFailed: "Could not draw the expression portraits",
    summaryFailed: "Could not make the conversation summary",
  },
};
