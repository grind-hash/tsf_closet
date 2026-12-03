export const adventure = {
  title: "TSF Scenario",
  stepSource: "1. Starting Session",
  stepSourceHint: "Choose which character and state to start from",
  stepMission: "2. Mission",
  stepMissionHint:
    "Choose the type of objective, review the details, then start",
  newRun: "New Scenario",
  savedRuns: "Saved Scenarios",
  continueLast: "Resume your last scenario",
  sourceSession: "Starting Session",
  sourceState: "Starting State",
  currentState: "Current State",
  selectedSourceSummary: "Selected: {{name}} · {{state}}",
  unnamedCharacter: "Unnamed Character",
  sourcePicker: {
    change: "Change",
    select: "Select",
    selectCurrent: "Select current state",
    openHistory: "Pick a moment from {{name}}",
    close: "Close the picker",
    notSelected: "Not selected",
    tabPromptExpander: "Prompt Expander",
    promptExpanderOrigin: "Prompt Expander",
    tabCharacters: "Characters",
    characterOrigin: "Character",
    characterNoPortrait:
      "No portrait yet, so it can't be used. Add a portrait in Character Maker.",
    charactersEmpty: "No characters yet",
    charactersLoadFailed: "Couldn't load characters",
    characterCreateLink: "Create one in Character Maker",
    characterPersonaHint:
      "You play as this character. Their name, personality, speech, and background apply to the protagonist.",
    characterPartnerHint:
      "This character becomes the romance partner, with their own name, personality, and speech.",
    sessionMeta: "{{items}} images · started {{date}}",
    currentHeading: "Selected",
    openSelectedHistory: "View its moments",
  },
  startMode: "Start Mode",
  startModes: {
    generated: "Generated Mission",
    authored: "Choose Scenario",
  },
  startModeHints: {
    generated: "The AI will draft a setting, goal, and constraints",
    authored: "Pick from authored or previously played scenarios",
  },
  authoredScenarios: "Authored Scenarios",
  selectedScenario: "Selected Scenario",
  noScenarioSelected: "No scenario selected",
  selectScenario: "Choose Scenario",
  chooseScenarioAgain: "Choose Another Scenario",
  closeScenarioPicker: "Close scenario picker",
  scenarioTabs: {
    authored: "Authored Scenarios",
    played: "Played Scenarios",
  },
  noPlayedScenarios: "No played scenarios yet",
  noTemplates: "No scenarios available",
  playedScenarioMeta: "Played {{turns}} / {{maxTurns}} turns",
  templateMeta: "{{turns}} turns · {{preset}}",
  matureScenario: "Mature",
  preset: "Mission",
  presets: {
    infiltration: "Infiltration",
    escape: "Escape / Return",
    negotiation: "Negotiation",
    disguise: "Disguise / Wardrobe",
    romance: "Romance Simulation",
  },
  presetHints: {
    infiltration: "Slip into the destination without being noticed",
    escape: "Break free from where you are confined",
    negotiation: "Persuade someone into cooperating",
    disguise: "Pass as someone else without being exposed",
    romance: "Raise affection and start dating before the deadline",
  },
  presetExamples: {
    infiltration: "e.g. Sneak past the guards into the back room",
    escape: "e.g. Escape a locked room",
    negotiation: "e.g. Win someone's trust to get information",
    disguise: "e.g. Keep infiltrating while posing as someone else",
    romance: "e.g. Grow closer through talks and gifts, then confess",
  },
  romance: {
    days: "Days",
    daysUnit: "days",
    daysHint:
      "{{min}}-{{max}} days. Each day has two action slots (day and night). The character from the source material becomes the partner; you play as the character selected below.",
    player: "Your character",
    playerHint:
      "The character you play as in the romance simulation. The choice is remembered for next time.",
    playerLoading: "Loading...",
    playerFromSession: "Use a session state",
    playerFromCharacter: "Use a character you made",
    playerSession: "Session for your character",
    playerCharacter: "Character to play as",
    playerCharacterHint:
      "You play as this character. Their name, personality, speech, and background apply to the protagonist.",
    playerState: "Your appearance (point in time)",
    playerName: "Name",
    playerNameHint:
      "The name the partner uses for your character in dialogue. It is prefilled from the selected character; edit it if you like. Leave it blank to use the selected character's name.",
    playerNamePlaceholder: "e.g. Yuya",
    partnerPortraitAlt: "Partner portrait",
    partnerLabel: "Love interest",
    partnerSpeechStyle: "Partner's speech style",
    partnerSpeechStylePlaceholder:
      "e.g. casual gyaru speech with drawn-out endings, calls herself Atashi",
    partnerSpeechStyleHint:
      "Leave blank to derive it from the generated persona. It can be changed after the start.",
    partnerSpeechStyleCharacterHint:
      "Leave blank to use the character's speech style. It can be changed after the start.",
    partnerSpeechStyleAuto: "Automatic (from the persona)",
    previewTurn: "Day {{day}}/{{total}} {{slot}} (turn {{turn}}/{{max}})",
    day: "Day",
    dayCounter: "Day {{day}}/{{total}}",
    dayCounterHint:
      "The day and time slot of the scene on screen. Each day has two slots, and your next action falls on Day {{day}}/{{total}} {{slot}}.",
    dayOpen: "Day {{day}}",
    dayCounterEpilogueHint:
      "Epilogue. There is no deadline; the days continue freely.",
    previewTurnEpilogue: "Day {{day}} {{slot}} (turn {{turn}})",
    slot: {
      day: "Day",
      night: "Night",
    },
    affection: "Affection",
    stages: {
      stranger: "Acquaintance",
      friend: "Friend",
      aware: "Aware",
      mutual: "In love",
    },
    money: "Money",
    moneyUnit: "JPY",
    hints: "Hints",
    grantedAttributes: "Granted attributes",
    grantedAttributesHint:
      "Attributes you have written onto the partner or the world. Later turns treat them as established facts.",
    workButton: "Work part-time",
    workHint:
      "Work at {{job}} and earn ¥{{wage}}. The partner sometimes shows up.",
    workAction: "Go to the part-time job at {{job}}",
    giftButton: "Give a gift",
    giftHint: "Buy a gift at the shop and give it right away",
    giftAction: "Buy and give {{name}}",
    confessButton: "Confess",
    confessHint: "Your feelings have grown close enough to confess now",
    confessAction: "Confess to {{name}}",
    attributeButton: "Grant attribute",
    attributeHint:
      "Rewrite the partner's appearance, personality, circumstances, or feelings (reality alteration)",
    giftShop: {
      title: "Gift Shop",
      hint: "A purchased gift is given immediately (consumes one action). Guess the partner's tastes from conversation hints.",
      price: "¥{{price}}",
      tiers: {
        budget: "Budget",
        standard: "Standard",
        luxury: "Luxury",
      },
      give: "Give",
      givenBefore: "Already given",
      insufficientFunds: "Not enough money",
      close: "Close",
    },
    attribute: {
      title: "Manage attributes",
      hint: "Rewrite the partner's appearance, personality, circumstances, or feelings. What you write becomes an established fact of this world (e.g. She has cat ears / She ends every sentence with 'nya' / She is infatuated with me).",
      label: "Attribute to grant",
      placeholder: "e.g. She has cat ears",
      manage: "Manage attributes",
    },
  },
  presetFromScenario: "Mission for this scenario",
  missionFlow: {
    step1: "Choose a mission",
    step2: "Generate a setting, goal, and constraints",
    step3: "Review, edit, and start",
  },
  detailsToggle: "Enter the setting, goal, and constraints manually",
  detailsDraftHint:
    "Filled-in setting, goal, and constraints are used as the basis for auto-generation. Their meaning is kept; wording may be polished and blanks filled in.",
  maxTurns: "Turns",
  maxTurnsUnit: "turns",
  maxTurnsHint:
    "{{min}}-{{max}} turns. More turns leave room to search for clues and scout the surroundings, at the cost of more scene image generations and a longer playthrough. The generated goal is scaled to this budget.",
  generateSetup: "Generate Mission Setup",
  generatingSetup: "Generating mission setup...",
  scenarioDeadline: "{{days}} days",
  setting: "Setting",
  settingPlaceholder: "Generate or enter a setting",
  goal: "Goal",
  goalPlaceholder: "Generate or enter a goal with a clear completion condition",
  constraints: "Constraints",
  constraintsPlaceholder: "Enter one constraint per line (up to {{max}})",
  constraintsCount: "Constraints {{count}}/{{max}}",
  disabledReason: {
    noSession: "Select a starting session",
    noObjective: "Enter a goal, or generate one automatically",
    tooManyConstraints:
      "Up to {{max}} constraints are allowed (currently {{count}})",
    noScenario: "Select a scenario",
    noPlayerCharacter: "Select a character to play as",
    samePartnerAndPlayer:
      "The partner and the protagonist can't be the same character",
  },
  start: "Start Scenario",
  storyOptions: "Story Presentation",
  narrationVoice: "Narration Voice",
  narrationVoiceHint:
    "Chooses how the narration refers to the player character. It cannot be changed after the scenario starts.",
  narrationVoices: {
    second_person: "Second person",
    third_person: "Third person",
    first_person: "First person",
  },
  narrationVoiceExamples: {
    second_person: "e.g. You called out to the two of them",
    third_person: "e.g. The black-haired girl called out to the two of them",
    first_person: "e.g. I called out to the two of them",
  },
  narrationPronoun: "Pronoun",
  speechStyle: "Player's Speech Style",
  speechStyleChip: "Speech",
  speechStyleHint:
    "Chooses how the player character speaks in dialogue. It can be changed after the scenario starts and applies from the next turn.",
  speechStylePersonaHint:
    "When you play as a character and leave this at Polite, the character's own speech style is used.",
  speechStyles: {
    polite: "Polite",
    casual: "Casual",
    formal: "Formal honorific",
    custom: "Write your own",
  },
  speechStyleExamples: {
    polite: 'e.g. "Thank you for waiting."',
    casual: 'e.g. "Sorry to keep you waiting!"',
    formal: 'e.g. "I do apologise for the wait."',
    custom: "e.g. describe the register yourself",
  },
  speechStyleCustom: "Speech style",
  speechStyleCustomPlaceholder: "e.g. speaks in an archaic, samurai-like way",
  speechStyleManager: {
    title: "Change Speech Style",
    manage: "Change speech style",
    hint: "Changes how the player character and the romance partner speak. It costs no turn and applies from the next turn.",
    save: "Save",
    close: "Close",
  },
  imageGenOptions: "Generation Options",
  imageSettings: "Image Generation Settings",
  imageModel: "Image Model",
  imageModelDefault: "Follow global settings (default)",
  imageModelHint:
    "Choose a NovelAI model used only for this scenario. By default it follows the model from the settings screen (Full/Curated depending on the NSFW setting). Curated models are for non-NSFW content.",
  imageModelPlayHint:
    "Applies from the next image generation. Curated models are for non-NSFW content. Precise references are unavailable in V5 Full economy mode.",
  imageModelOtherProviderHint:
    "This option only applies to the NovelAI image provider. With your current provider (OpenRouter / self-hosted) it has no effect.",
  preciseReference: "Use precise character reference",
  preciseReferenceHint:
    "Off by default. When on, the starting image is used as a NovelAI character reference and costs 5 extra Anlas per reference, while face consistency improves.",
  preciseReferencePlayHint:
    "Applies from the next image generation. When on, each reference costs 5 extra Anlas.",
  preciseReferenceOtherProviderHint:
    "This option only applies to the NovelAI image provider. Your current provider (OpenRouter / self-hosted) always uses reference images at no extra cost, so toggling this has no effect and consumes no Anlas.",
  preciseReferenceEconomyHint:
    "Precise references are not available in V5 Full economy mode. Use a V4.5 model or a V5 model other than economy mode.",
  v5UsageExhaustedBody:
    "You have used up the NAI Diffusion V5 usage limit. Generating now will consume Anlas. Continue?",
  enableCompositeScene: "Draw background and character together",
  enableCompositeSceneHint:
    "Off by default. By default, the background is generated once at the start, and only the centered character sprite updates as you act. When on, the full composite scene (including background) is also regenerated in series after each sprite update, so each turn runs one more image generation and takes longer.",
  enableCompositeScenePlayHint:
    "Applies from the next turn. While on, every turn generates the composite scene in series after the character sprite, so turns take longer.",
  enableCompositeSceneCompanionHint:
    "Face-to-face mode never draws the composite scene, so this setting has no effect until the mode is turned off.",
  companionMode: "Face-to-face mode",
  companionModeHint:
    "Off by default. When on, the partner stands right in front of you and each turn is one exchange: your line gets the partner's reaction, their reply, and a follow-up from their side (a question or an action) in two to five sentences, staying short when a refusal or silence is the answer. There are no day/night slots; the scenario runs on a turn budget instead of days. Only the background (when the location changes) and the partner sprite are generated, and the reply can be read aloud as is. Self-hosted (ComfyUI) cannot generate backgrounds.",
  companionModePlayHint:
    "Applies from the next turn. While on, each turn is one exchange, only the partner sprite is drawn, and the background is redrawn only when the location changes (no day/night slots).",
  companionTurns: "Turns",
  companionTurnsUnit: "turns",
  companionTurnsHint:
    "In face-to-face mode one turn is one exchange. The scenario resolves when the turns run out. Use Talk for chat that does not spend a turn.",
  avatar: {
    selectLabel: "Partner's 3D model",
    none: "None (show the sprite)",
    setupHint:
      "In face-to-face mode, shows a registered 3D model (VRM) instead of the partner sprite. The mouth moves with the voice, and the expression and gesture change with every reply. While the 3D model is shown, the partner sprite is not redrawn each turn.",
    companionOffHint:
      "Used only while face-to-face mode is on (the sprite stays while it is off).",
    playHint:
      "Applies from the next turn. While the 3D model is shown, the partner sprite is not redrawn each turn.",
    noModelsHint: "No 3D models are registered yet.",
    registerLink: "Register one under “3D models” in Settings",
    loading: "Loading the 3D model…",
    loadFailedTitle: "Cannot show the 3D model",
    loadFailed:
      "The 3D model failed to load, so the sprite is shown instead. Re-register it in Settings or pick another model.",
    deletedModel: "(deleted model)",
    wardrobeHint:
      "“{{character}}” has {{total}} outfit variants. When the partner changes clothes in the story, the model switches to match (adjust the grouping under “3D models” in Settings).",
  },
  companion: {
    turnLabel: "Turn",
    turnCounterHint: "{{turn}} / {{max}} turns (one exchange per turn)",
    turnsLeft: "{{count}} left",
  },
  partnerPortrait: {
    note: "Partner sprite kept from the previous turn ({{reason}})",
    reason: {
      scene_unchanged: "the scene did not change",
      partner_absent: "the partner is not in this scene",
      not_requested: "sprite drawing was off for this turn",
      failed: "the sprite could not be generated",
      visual_failed: "the scene could not be analyzed",
      pending: "it has not been drawn yet",
      unknown: "no reason was recorded",
    },
  },
  drawOnClickNotice: {
    title: "Images are now drawn one at a time",
    reason:
      "NovelAI's API usage policy asks that each generation be started by a person. To follow it, turns and the opening no longer draw images by themselves while you use NovelAI.",
    howTo:
      "Press Draw at the top right of the message window to draw one image per press, in the order background, protagonist sprite, partner sprite, scene. You can also go on to the next turn without drawing.",
    textToo:
      "When NovelAI also writes all of the text, each turn now uses a single text generation. The first press of Draw reads the scene from the story and then draws one image. A dating sim starts when you press Start the story after the partner has been set up.",
    previous:
      '"Use the previous behavior with NovelAI" in the settings screen brings back the old behavior, but it includes generation that does not follow the policy, so your NovelAI account may be suspended or otherwise restricted.',
    confirm: "Got it",
  },
  drawPending: {
    button: "Draw: {{step}} ({{count}} left)",
    buttonUnread: "Read the scene and draw",
    hint: "With NovelAI, each press draws one image, following NovelAI's API usage policy. You can also go on to the next turn without drawing.",
    hintUnread:
      "The first press reads the scene from the story and then draws one image. The number of images is decided at that point, and each later press draws one more. You can also go on to the next turn without drawing.",
    nothingToDraw:
      "The scene was read. There was nothing to redraw for this scene.",
    steps: {
      background: "background",
      portrait: "protagonist sprite",
      partner: "partner sprite",
      composite: "scene",
    },
  },
  openingPending: {
    title: "The story is ready",
    lead: "Your story with {{name}} is ready. Press Start the story to write the first scene.",
    hint: "To follow NovelAI's API usage policy, the partner setup and the first scene are made one per action.",
    start: "Start the story",
    job: "Your part-time job",
    jobValue: "{{job}} ({{wage}} yen per shift)",
    period: "Length",
    periodValue: "{{days}} days",
  },
  regeneratePartnerPortrait: "Regenerate the partner sprite",
  drawPortraitEveryTurn: "Draw protagonist sprite every turn",
  drawPortraitEveryTurnHint:
    "On by default. When off, the protagonist sprite is not updated as you act; the story continues with the previous sprite. With the composite scene on, the previous sprite is reused as its character reference. This preference is saved per browser.",
  drawPortraitEveryTurnCompanionHint:
    "Face-to-face mode never draws the protagonist sprite, so this setting has no effect until the mode is turned off.",
  drawPartnerEveryTurn: "Draw partner sprite every turn",
  drawPartnerEveryTurnHint:
    "On by default. When off, the partner sprite is not updated; play continues with the previous sprite. With the composite scene on, this sprite is also used as a reference for the composite. This preference is saved per browser.",
  turnTimeEstimate: "Estimated time per turn: about {{seconds}}s",
  turnImagesDisabledNotice:
    "Note: with the current settings, only text is generated — background and character images stay unchanged.",
  turnImagesDisabledNoticeRomance:
    "Note: with the current settings, only text is generated — background and character images stay unchanged (except when the background updates on a location or time-of-day change).",
  portraitAlt: "Protagonist portrait",
  portraitFailed: "Character sprite generation failed",
  portraitRetry: "Regenerate sprite",
  preparing: "Preparing scenario...",
  preparingTitle: "Preparing the scenario",
  preparingDetail: "Generating the opening story and scene image.",
  preparingDetailDrawLater:
    "Generating the opening story. Once it starts, use Draw to make the images one at a time.",
  preparingDetailPartnerOnly:
    "Setting up the partner. The story begins when you press Start the story on the next screen.",
  preparingNote:
    "This can take more than 2 minutes. Please keep this screen open while it finishes.",
  noRuns: "No saved scenarios",
  noRunsForFilter: "No scenarios match this filter",
  savedRunsCount: "{{count}} saved",
  runFilterLabel: "Filter scenarios",
  runFilterAll: "All",
  resume: "Resume",
  delete: "Delete",
  deleteConfirm: "Delete this scenario?",
  copySetup: {
    button: "Copy settings to a new scenario",
    loading: "Loading…",
    copied:
      'Copied the settings of "{{title}}". You can still edit everything, including the setting, goal and constraints, before you start.',
    failed: "Could not load the scenario settings.",
    missingSource:
      "The starting session could not be found, so the current choice is kept. Please choose it again.",
    missingPlayer:
      "The protagonist could not be found, so the current choice is kept. Please choose again.",
    companionWasOn:
      "The original scenario used face-to-face mode ({{turns}} turns). Turn face-to-face mode on to play the same length.",
    companionWasOff:
      "The original scenario did not use face-to-face mode ({{days}} days). Turn face-to-face mode off to play it the same way.",
    close: "Close notice",
  },
  loading: "Loading scenario...",
  back: "Back to scenarios",
  remaining: "Turns Left",
  openingScene: "Opening Scene",
  /** Log-only compound label. Use turnNumber for a standalone turn label. */
  turn: "Turn {{number}} · Chosen action",
  turnNumber: "Turn {{number}}",
  clues: "Clues",
  realityRules: "Reality",
  realityRulesHint:
    "Declared world rules. They apply to every later judgement, and behaviour they cover alone never fails the mission.",
  /** HUD chip and popover title */
  realityCosts: "Reality costs",
  realityCost: {
    enable: "Enable reality costs",
    hint: "Off by default. When on, every reality alteration you establish brings one unforeseen consequence that follows from it (for example, becoming the owner of a mansion brings a property tax notice). A cost stays in the story until your own actions settle it, and another reality alteration cannot erase it. Reaching the goal while a cost is still unresolved counts only as a partial success. In the dating sim, costs arrive as bills that you settle by paying from your money.",
    playHint:
      "Applies from the next turn. While on, each reality alteration brings a cost, and a success with unresolved costs counts only as partial. Turning it off keeps the record, but no new costs appear and they no longer affect the ending.",
    panelHint:
      "Consequences of your reality alterations. Each stays in the story until your own actions settle it, and a reality alteration cannot erase it. Reaching the goal while one is unresolved counts only as a partial success.",
    panelHintRomance:
      "Bills caused by your reality alterations. Paying from your money settles them without using a turn. Starting to date while a bill is unpaid counts only as a partial success.",
    disabledNote:
      "Reality costs are off right now. No new costs appear and they do not affect the ending.",
    empty: "No costs yet",
    major: "Serious",
    origin: 'From the reality alteration on turn {{turn}}: "{{rule}}"',
    originNoRule: "From the reality alteration on turn {{turn}}",
    resolvedStory: "Settled (turn {{turn}})",
    resolvedPaid: "Paid ¥{{amount}}",
    pay: "Pay ¥{{amount}}",
    paying: "Paying…",
    cannotPayFunds: "You are ¥{{shortage}} short",
    cannotPayEnded: "You cannot pay in a finished scenario",
    cannotPayPast: "You cannot pay while viewing a past scene",
    cannotPayDisabled: "You cannot pay while reality costs are off",
    noteCreated: "Cost: {{text}}",
    noteCreatedBill: "Cost: {{text}} (bill ¥{{amount}})",
    noteResolved: "Cost settled: {{text}}",
  },
  inventory: "Items",
  inventoryEnable: "Enable the inventory system",
  inventoryHint:
    "Note: this greatly changes how the scenario plays out. Off by default. When on, your possessions are tracked, and receiving, giving, using, wearing, and discarding items happen as outcomes of the story. What you say is a claim, not a fact: the other person's will and social norms decide what actually happens (a reality alteration can rewrite it directly). You start with nothing.",
  inventoryPlayHint:
    "Applies from the next turn. While on, an Items chip appears in the HUD and you can give, use, wear, or discard things gained through conversation and events. Saying you have something does not make it yours. Note: this greatly changes how the scenario plays out.",
  inventoryPanelHint:
    "Only things you actually obtained in the story are listed. Giving and using are resolved by the other person's will and the situation.",
  inventoryEmpty: "You have nothing yet",
  inventoryWorn: "Worn",
  inventoryQuantity: "×{{n}}",
  inventoryObtained: "{{from}} · turn {{turn}}",
  inventoryLog: "Recent exchanges",
  inventoryRecentChanges: "Changes this turn",
  inventoryChanges: "Inventory changes",
  boundaryChanges: "Characters you upset",
  inventoryGiveTarget: "Give to",
  inventoryNoTarget: "Nobody nearby to give it to",
  inventoryActor: {
    self: "you",
    world: "found",
    reality: "reality alteration",
  },
  inventoryCategory: {
    clothing: "Clothing",
    underwear: "Underwear",
    accessory: "Accessory",
    consumable: "Consumable",
    tool: "Tool",
    document: "Document",
    key: "Key",
    gift: "Gift",
    other: "Other",
  },
  inventoryAction: {
    give: "Give",
    use: "Use",
    wear: "Wear",
    unwear: "Take off",
    discard: "Discard",
  },
  /** Text sent as the item_action turn; the server judges from the structured item_action */
  inventoryActionText: {
    give: "Give {{name}} to {{target}}",
    giveNoTarget: "Give {{name}}",
    use: "Use {{name}}",
    wear: "Put on {{name}}",
    unwear: "Take off {{name}}",
    discard: "Discard {{name}}",
  },
  inventoryLogEntry: {
    item_transfer_in: "Received {{item}} from {{from}}",
    item_transfer_found: "Obtained {{item}}",
    item_transfer_out: "Gave {{item}} to {{to}}",
    item_use: "Used {{item}}",
    item_discard: "Let go of {{item}}",
    item_wear: "Put on {{item}}",
    item_unwear: "Took off {{item}}",
    item_update: "{{item}} was rewritten",
    boundary_violation: "Upset {{npc}}",
    reality: "Reality alteration: {{text}}",
    more: "and {{count}} more",
  },
  promptPreview: {
    open: "Inspect prompts",
    title: "Prompts that will be sent",
    hint: "Each turn makes three LLM calls: narrative, resolution, and visual. Granted attributes and state appear in each call's user prompt. No LLM is called and no turn is used.",
    inputLabel: "Hypothetical action (previewed as if you sent this)",
    inputPlaceholder: "e.g. Talk to her",
    reload: "Rebuild with this input",
    loading: "Loading…",
    stages: "Calls",
    stage: {
      narrative: "Narrative",
      resolution: "Resolution",
      visual: "Visual",
      image: "Image",
    },
    systemPrompt: "System",
    userPrompt: "User (the exact string sent; JSON is pretty-printed here)",
    narrativePlaceholder:
      "The visual call's narrative field is filled by the narrative generation, so it cannot be known in advance. A placeholder is shown instead.",
    scenePrompt: "Scene (composite)",
    playerPrompt: "Player (character slot)",
    portraitPrompt: "Portrait",
    npcPrompts: "NPCs (character slots)",
    negativePrompt: "Negative",
    imageNote:
      "Final strings if generated from the current scene tags. NSFW={{nsfw}} / precise reference={{precise}}",
    close: "Close",
  },
  realityRuleManager: {
    title: "Manage reality rules",
    hint: "Add, edit, or remove declared rules. Every rule applies to all later judgements as an established fact of this world.",
    label: "Rule text",
    placeholder: "e.g. Nobody ever questions what I do",
    manage: "Manage rules",
    listLabel: "Granted ({{count}}/{{max}})",
    listEmpty: "Nothing granted yet",
    editAria: "Edit “{{text}}”",
    deleteAria: "Delete “{{text}}”",
    editLabel: "Edit text",
    saveEdit: "Save",
    cancelEdit: "Stop editing",
    grant: "Grant only",
    grantHint:
      "Grants without using a turn. It takes effect from the next turn.",
    grantAndAct: "Grant and act",
    grantAndActHint:
      "Uses one turn and has the story play out what you granted.",
    close: "Close",
    duplicate: "That has already been granted",
    limitReached: "You can grant up to {{max}}. Delete one first.",
    removeNote:
      "Deleting does not revert an appearance or situation that has already changed. It only stops applying to later judgements.",
  },
  milestones: "Milestones",
  milestoneDone: "Completed",
  protagonist: "Protagonist",
  protagonistToggleHint: "Show or hide the protagonist state panel",
  protagonistHide: "Close the protagonist panel",
  protagonistAppearance: "Appearance",
  protagonistClothing: "Clothing",
  protagonistUnknown: "Not available yet",
  partnerSection: "Romance partner",
  cast: "Characters",
  result: {
    turns: "Turns played",
    readLog: "Read the log",
    replay: "Play this scenario again",
    backToHub: "Back to scenarios",
    close: "Close the result",
    continueEpilogue: "Keep playing",
  },
  epilogueLabel: "Epilogue",
  epilogueTurns: "Turn {{turn}}",
  epilogueTurnsHint: "Free play after the ending. There is no turn limit.",
  currentLocation: "Location",
  yourAction: "Your action",
  log: {
    open: "Log",
    openHint: "Read the story so far (L)",
    title: "Story so far",
    close: "Close the log",
  },
  sound: {
    settings: "Sound settings",
  },
  voice: {
    title: "Voice playback",
    enable: "Read the partner's lines aloud",
    enableHint:
      "After each turn, the partner's lines are played with AivisSpeech (only Name「line」 lines are read). BGM is lowered while a voice plays.",
    disabledHint:
      "Enable speech synthesis and pick a speaker under Settings > Speech synthesis to use this.",
    volume: "Volume",
    speed: "Playback speed",
    stop: "Stop",
    replay: "Read the lines aloud",
    replayHint: "Read the partner's lines shown now (stops if playing)",
    status: {
      idle: "Idle",
      loading: "Synthesizing voice...",
      playing: "Playing",
      error: "Voice playback failed",
    },
  },
  bgm: {
    settings: "BGM settings",
    enable: "Play BGM",
    enableHint: "Play scene-matched music (M toggles mute)",
    volume: "Volume",
    autoplayBlockedHint:
      "The browser blocked autoplay. Click anywhere to start playback.",
    chipHint: "Show the current BGM and why it was chosen",
    panelTitle: "BGM",
    reasonLabel: "Selection reason",
    noReason: "No selection reason was recorded for this scene.",
  },
  actionPanel: {
    title: "Actions",
    openChat: "Talk",
    openChatHint:
      "Chat with {{name}} in Character Chat (turns, affection, money, and days do not change; what you talk about carries into the next scene)",
    openChatFailed: "Could not open Character Chat",
  },
  talk: {
    you: "You",
  },
  mic: {
    start: "Speak with the microphone",
    startHint:
      "Turns what you say into text in the input field using your browser's built-in speech recognition. The conversion is done by your browser vendor's speech service (Google for Chrome); this app never records or stores your voice.",
    listening: "Listening... press again to stop",
    autoSend: "Send right after recognition",
    autoSendHint:
      "Sends the recognized text as soon as you finish speaking. When off, you can review it before sending.",
    error: {
      "not-allowed":
        "Microphone access is not allowed. Please check your browser settings.",
      "no-speech": "Could not hear anything. Please try again.",
      network: "Could not reach the speech recognition service.",
      unknown: "Could not start speech recognition.",
    },
  },
  freeInput: "Enter an action or dialogue",
  freeInputHint:
    'Type any action or line of dialogue. Starting with "reality: " registers a world rule that applies to every later judgement. Press Enter to send, Shift+Enter for a new line.',
  send: "Send",
  regenerateImage: "Regenerate the current scene image",
  regenerateChoices: "Regenerate choices",
  regeneratingChoices: "Generating choices...",
  emptyChoices:
    "No choices available. Regenerate them, or type an action in the field below.",
  viewingPastControlsHint:
    "This is a past scene. Return to the latest scene to act.",
  viewFullScreen: "View the scene image in full screen",
  preview: {
    viewSwitch: "Switch the displayed image",
    viewScene: "Scene",
    viewBackground: "Background",
    viewPortrait: "Character",
    viewOverview: "Overview",
    sceneAlt: "Scene details",
    backgroundAlt: "Background image",
    turnLabel: "Turn",
    actionLabel: "Chosen action",
    narrativeLabel: "Story",
    inputKind: {
      choice: "Choice",
      free_text: "Free input",
      reality_alter: "Reality alteration",
      gift: "Gift",
      work: "Part-time job",
      confess: "Confession",
      item_action: "Item",
    },
  },
  imagePrompt: {
    title: "Edit the scene image prompt and regenerate",
    hint: "This is the prompt used for the latest generation. Remove unwanted wording and regenerate.",
    sceneTags: "Scene (background, composition, lighting)",
    playerTags: "Protagonist (appearance, clothing)",
    npcTags: "NPCs (one per line, up to 3)",
    npcHint: "e.g. security guard, middle-aged man, uniform",
    redrawFromReference: "Ignore the current image and redraw",
    redrawHint:
      "When off, the current scene image is used as a base so the composition is preserved.",
    submit: "Regenerate with these settings",
    cancel: "Cancel",
  },
  turnStrip: {
    opening: "Opening",
    backToLatest: "Back to latest scene",
    viewingPast: "Viewing a past scene",
    thumbAlt: "Scene of turn {{number}}",
    rewind: "Restart from here",
    rewindHint:
      "Keep everything up to this scene, delete every later turn, and resume",
    rewindConfirm:
      "This deletes {{count}} turn(s) from turn {{turn}} onward. Restart from this scene?",
  },
  phase: {
    narrative: "Writing the next scene...",
    clue_check: "Resolving the turn outcome...",
    judging: "Resolving the next scene...",
    image_generation: "Generating the scene image...",
    scene_read: "Reading the scene and drawing...",
  },
  phaseStep: {
    portrait: "Generating the character portrait...",
    partner: "Generating the love interest's portrait...",
    composite: "Compositing the scene...",
  },
  anlasDetail: "Fixed: {{fixed}} / Purchased: {{purchased}}",
  anlasBadge: "Precise ref.",
  anlasBadgeV5: "V5",
  anlasWarnBody:
    "Precise reference is enabled, so this turn's image generation will consume additional Anlas (estimated {{estimate}}; 5 Anlas per reference). Continue?",
  anlasWarnDrawBody:
    "Precise reference is enabled, so generating this image ({{step}}) will consume additional Anlas (estimated {{estimate}}; 5 Anlas per reference). Draw it?",
  anlasWarnDrawUnreadBody:
    "Precise reference is enabled, so the image drawn next may consume additional Anlas (estimated {{estimate}}; 5 Anlas per reference). Which image comes first is decided after the scene is read. Draw it?",
  anlasWarnStartBody:
    "Precise reference is enabled, so additional Anlas will be consumed starting with the opening image generation (estimated {{estimate}}; 5 Anlas per reference). Start the run?",
  anlasEstimateExact: "{{value}} Anlas",
  anlasEstimateRange: "{{min}}–{{max}} Anlas",
  status: {
    active: "Active",
    success: "Success",
    partial: "Partial Success",
    failure: "Failure",
  },
};
