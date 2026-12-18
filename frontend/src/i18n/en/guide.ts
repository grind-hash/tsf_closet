export const guide = {
  title: "Play Style Guide",
  intro:
    "A list of play styles. Those that are off by default can be turned on here, which adds them to the main menu. You can change these settings anytime from the settings screen.",
  enable: "Enable",
  addedToMenu: "Added to the menu",
  detailsShow: "Show details",
  detailsHide: "Hide details",
  openSettings: "Open settings",
  sections: {
    basics: "Basic screens",
    features: "More ways to play",
  },
  newGame: {
    title: "Normal Play",
    desc: "Give the character dress-up, reality-alteration or action instructions, and an image and inner monologue are generated. The mental parameters (bloom / shame / adaptation) change as you play, with endings and achievements.",
    note: "Choose request mode on the new-play screen and the character asks you for the look they want. Fulfil the wish by dressing them up, and work out their hidden preferences from reactions and hints.",
    details: [
      {
        heading: "Precise reference",
        items: [
          'With NovelAI, add images under "Precise Reference Images" in the right panel to draw closer to that character or art style. Each reference costs 5 extra Anlas, and a confirmation appears before sending.',
          'Besides uploading, press "Choose from list" to pick from sessions, favorites, Prompt Expander entries or character portraits. The Prompt Expander tab appears when Prompt Expander is enabled.',
          "Available with V4.5 and V5 (Full and Curated). Not available in V5 Full economy mode.",
          'V5 adds an "Outfit" reference type, and Character & Style or Character references offer "Also reference outfit". It is OFF by default, so clothing follows your instructions. Strength goes up to 5.0 and fidelity is not used.',
          "With V5, precise references are not sent on turns that use inpainting (a mask).",
        ],
      },
      {
        heading: "When NovelAI makes every text",
        items: [
          'When both the image prompt and the feelings are written by NovelAI text generation ("Auxiliary text generation" is "Keep NovelAI"), each action runs text generation only once, to follow NovelAI’s API usage policy.',
          'Sending an instruction makes the image prompt and draws the image, then an "Ask how they feel" button appears in the chat. Pressing it writes the feelings once. Bloom, shame and adaptation, achievements and endings are decided when the image is drawn.',
          'You can move on to the next instruction without pressing "Ask how they feel". Only the latest turn can wait: once you send the next instruction, the feelings for the earlier turn can no longer be written. The button stays after reloading the page.',
          'In request mode the button reads "Show it and ask for a reaction", and pressing it returns the score and the reaction in one text generation. If you move on without pressing it, that turn is not scored (it still uses a turn).',
          "The cross-dressing, gender change and reality alteration achievements, and the check on whether clothes match the gender, are decided by fixed rules without text generation. Depending on the wording, an achievement may not be awarded.",
          "Action instructions go ahead without making a summary of the previous situation.",
          'The automatic memory of Play Memory is not updated after each turn. Pressing "Regenerate Automatic Memory" in the right panel takes in the first 30 interactions, and "Take in the rest" adds 30 more each time.',
          'Choosing a provider other than NovelAI under "Auxiliary text generation" brings back making the image and the feelings together from one instruction, and updating the automatic memory after each turn.',
        ],
      },
    ],
  },
  gallery: {
    title: "Gallery",
    desc: "Look back at past sessions and generated images. Images you like can be saved as favorites.",
  },
  characters: {
    title: "Characters",
    desc: "Create and manage characters. With a portrait (an uploaded image works too), you can start a play with that character. Set a name, personality, speech style, look and voice, and you can talk with them as that character in Character Chat.",
    note: 'To start from your own image, upload it as the portrait and press "Play as this character". "Or use your own image" on the new-play screen was removed in v0.12.0 and moved here.',
    details: [
      {
        heading: "Characters made earlier",
        items: [
          'Characters made with "Use your own image" on the new-play screen in v0.11.0 or earlier are imported into this screen automatically at startup. Their name, pronoun, personality, gender, attitude toward TSF, description (as the memo) and appearance tags carry over.',
          "If such a customer was already booked in the salon, they visit as the imported character.",
          'A play with such a character that Serena recommended earlier in Character Chat cannot be started from the proposal card. Start it with "Play as this character" on the Characters screen.',
        ],
      },
      {
        heading: "Sort order",
        items: [
          'Use "Sort" at the top right of the list to order by creation date (newest or oldest first) or by name (A–Z or Z–A). The default is newest first, so a character you just made comes first.',
          "The chosen order is saved and also used on screens where you pick a character, such as precise reference and TSF Scenario.",
        ],
      },
    ],
  },
  records: {
    title: "Endings & Achievements",
    desc: "Look back at the endings you have reached and the achievements you have unlocked.",
  },
  settings: {
    title: "Settings",
    desc: "Change the difficulty, NSFW, language, read-aloud, the provider for auxiliary text generation and more. The bar at the top of every screen shows which providers generate the text and the images.",
    note: 'The "Preference Memory", which summarizes your tastes from past play, is also generated and edited in the settings screen.',
    details: [
      {
        heading: "Reading the settings screen",
        items: [
          "The settings screen opens as the “new settings screen” by default (since v0.13.0): a search box and categories on the left, the items of the chosen category on the right. Press “/” or Ctrl+K to jump to the search box.",
          "The classic settings screen (every item on one page) is deprecated and will be removed in v0.14.0. Please use the new settings screen instead; both screens have the same items.",
          "A browser that already used TSF Closet keeps its saved settings, so it still opens the classic screen, with a Deprecated mark on the title and a notice. To switch, press “Switch to the new settings screen” at the top of the page, or turn on “Use new settings screen” at the top right.",
          "The bar at the top of every screen shows which provider (NovelAI, NanoGPT and so on) generates the text and the images, like “Text NanoGPT” and “Images NovelAI”, one per role (“Text & Images NanoGPT” when one provider does both). When auxiliary text generation goes to another provider, “Auxiliary NanoGPT” is listed as well.",
          "The text and image providers are set in the config file (config.env) and cannot be changed on the screen. In normal play with NovelAI images, the same bar also shows the remaining Anlas.",
          "With NovelAI images and text not yet on NanoGPT, “Connection and usage” under “NanoGPT” in Settings shows the steps for the recommended setup where NanoGPT generates all text. With no API key set, it lists the config-file lines FEELING_PROVIDER=nanogpt and NANOGPT_API_KEY= together; with the key set, only FEELING_PROVIDER=nanogpt. After a restart, the bar at the top reads “Text NanoGPT”.",
          "On first launch, the app asks for consent to use the API keys it needs (NovelAI, NanoGPT). When a setup uses both, such as images with NovelAI and text with NanoGPT, one screen asks for both; select a heading to see each key's uses. Consent is remembered per browser with its scope (images only, text only and so on), and the app asks again if you edit the config file to use a key for more.",
          "When you choose NanoGPT as the provider under “Auxiliary text generation”, the app asks for consent to use the NanoGPT API key before saving (consent is remembered per browser). Cancelling leaves the provider unchanged. A browser without consent that opens the app with NanoGPT already chosen is asked too; choosing “Switch back to NovelAI” sets the provider back to “Keep NovelAI” and continues.",
          "“Auxiliary text generation” is a setting for the setup where NovelAI generates the text (FEELING_PROVIDER=novelai). When NanoGPT generates all text, auxiliary generation also runs on NanoGPT, so no providers are listed there (it reads “Not used in the current setup”).",
          "“History Lookback Count” in “Game Settings” (5-40, default 15) is how many of your recent instructions and messages go into prompts. The initial state and image quality improvements are not counted. In conversations, messages already in the conversation part are not repeated in the story part. When the history gets too long, the oldest entries are left out.",
        ],
      },
      {
        heading: "Drawing with NovelAI",
        items: [
          "With NovelAI, each press of Draw draws exactly one image, following NovelAI's API usage policy (Dollhouse, Character Chat, Salon Management and so on).",
        ],
      },
      {
        heading: "Generating text with NovelAI",
        items: [
          "To follow NovelAI’s API usage policy, NovelAI text generation runs only once per action. Normal play, Character Chat, TSF Scenario, Salon Management and Dollhouse work with NovelAI alone (see the entry of each mode for details).",
          'Only Preference Memory generation is turned off, because it generates text many times in a row. It becomes available when you choose a provider other than NovelAI under "Auxiliary text generation".',
          'The rest is written when you press a button: the feelings in normal play with "Ask how they feel", appearance tags for a change of clothes in Character Chat with "Draw new look", the conversation summary with "Remember the talk so far", and the image tags in TSF Scenario with "Read the scene and draw".',
          'In Salon Management, the request is written with "Hear the request", and the reaction and satisfaction for a styling turn with "Show the customer".',
          'In Dollhouse, "Advance the day" writes the events of the day in one generation, the reactions after a transformation are written with "Watch the reactions", and the call to the writer with "Watch the confrontation".',
          'Choosing a provider other than NovelAI (OpenRouter, LM Studio, NanoGPT or your own server) under "Auxiliary text generation" ("Using NovelAI" in Settings) sends the text generation other than the main text (planning, judging, converting to image tags, summaries, JSON repair and so on) there. The main text, such as the story, feelings and replies, stays on NovelAI.',
          'LM Studio is a free app that runs text generation models on your own PC. Under "Set up LM Studio" in the settings screen, choose where it runs (this PC or another PC on the LAN) and press "Set up": it starts the server, downloads and loads the model, then runs a test generation. For another PC, run the command shown on screen on that PC, then enter the URL and the API token.',
          "LM Studio has no API fees, but its speed depends on the PC. It cannot be used until setup is finished or while LM Studio is stopped (auxiliary generation then fails and is not sent to NovelAI instead). With NSFW mode on, its image-tag instructions (Normal play, Salon, chat outfit changes, TSF Scenario scenes, Dollhouse) also ask for adult content as written, not softened (never for minors).",
          'OpenRouter and your own server (LiteLLM) work after you add their settings to the config file (config.env) and restart TSF Closet. The lines to add are shown under "Set up OpenRouter" and "Set up your own server (LiteLLM)" in Settings. If chosen before that, auxiliary generation stays on NovelAI. OpenRouter charges API fees, shown in the cost display.',
          'Under "Auxiliary text generation" you choose the provider from a list (Keep NovelAI, OpenRouter, LM Studio, NanoGPT and your own server). The row of the chosen provider opens its setup section; the other rows are folded into one line with a status such as "Configured" or "Not configured". Pressing the status at the right end of a folded row opens its setup section without changing the provider.',
        ],
      },
      {
        heading: "Using NanoGPT",
        items: [
          "NanoGPT is a monthly subscription service for text and images. Using NanoGPT only (experimental), both text and images come from NanoGPT, with no once-per-action limit like NovelAI: each turn writes the text and draws the picture automatically. There is no separate edition: in config.env of the regular release, set IMAGE_PROVIDER, IMAGE_DESCRIPTION_PROVIDER and FEELING_PROVIDER to nanogpt.",
          "Create an API key on NanoGPT, put it in NANOGPT_API_KEY in the config file (config.env) and restart TSF Closet. If you make it a “Subscription only” key, nothing is paid from your balance even after the subscription allowance runs out. The NanoGPT subscription is meant for personal use. It does not suit sharing one API key among several people.",
          "Every screen shows NanoGPT usage in the bar at the top: input tokens this week, images left today, a pay-as-you-go reference amount and the amount actually charged. Within the allowance the charge is $0; the reference amount shows what it would cost on pay-as-you-go. The image model choices also show the pay-as-you-go price per image.",
          "Before an action that generates two or more images (batch portraits, rule or memo looks and looks changed by an event in Dollhouse, turns and the opening in TSF Scenario, batch expressions in Character Chat), a dialog shows the count and how many you have left today. You can choose “Don’t show again until the browser closes”, but it always appears when the count exceeds what is left.",
          "When the daily image allowance is used up, a Subscription only key can no longer generate images (text still works). The reset time is shown in the usage display. When text cannot be generated because of the allowance, the API key or congestion, the reason appears in a notification or an error on screen.",
          "Choose text and image models under “NanoGPT” in Settings or “NanoGPT Models” in the right panel of normal play (one setting, used from the next generation). Text: GLM 5.4 (counts input tokens ×2), GLM 5.3 (default), GLM 4.7, GLM 4.6, DeepSeek V4 Pro (also ×2), DeepSeek V4 Flash, MiMo V2.6 Pro and Gemma 4 31B. Adult content handling depends on the model; some tone it down or decline.",
          "A content filter on NanoGPT may stop a text partway (more likely in adult scenes; the same instruction can pass on another try). In normal play, the main text is cleared and rewritten once; if stopped again, what arrived stays and a notice appears. Text not streamed to the screen (tags, judgments, Dollhouse events) is retried up to twice. Other screens such as TSF Scenario show what arrived as is.",
          "Images: Chroma (default), Z-Image Turbo, Qwen Image and HiDream. Attaching a costume image works only with Qwen Image. Inpainting, precise reference, surroundings images and Prompt Expander are NovelAI-only and are not available with NanoGPT. Expression variants are drawn with Qwen Image whichever model you choose.",
          "Only Qwen Image can redraw from the current picture. The other models draw from the prompt each time, so in normal play an image-reading text model reads the current picture and writes the next prompt; faces and details may shift a little. Chroma drifts in style on bare tags, so its prompt is rewritten into an English description just before drawing (one more text generation per picture).",
          "NovelAI combines with NanoGPT in two ways. (1) Choose NanoGPT under “Auxiliary text generation”: text other than the main text runs on NanoGPT (main text and pictures stay on NovelAI). (2) Set FEELING_PROVIDER to nanogpt in the config file, add NANOGPT_API_KEY and restart: all text runs on NanoGPT and only pictures use NovelAI (one per click). Neither setup reads the current picture.",
        ],
      },
      {
        heading: "Finding other NanoGPT models",
        items: [
          "Besides the verified models (8 for text, 4 for images), you can pick other models NanoGPT offers. In Settings or the right panel, press “Find other models” below the text or image model select to open the list. Search by name or model ID, filter (all, verified, included in the subscription, selectable) and sort (by name or lowest price). Pressing a row switches to that model and closes the list.",
          "The list is read from NanoGPT and shows the name, the model ID and the pay-as-you-go price (per 1M input and output tokens for text, per image for images). Models and prices change on NanoGPT, so “Reload the list” reads them again (reading the list is free). Some models are expensive, so check the price before picking one.",
          "Models picked from the list stay under “Models you picked” in the select, newest first, up to 8 (the oldest drops out when you pick a 9th), so you can switch back from the select. Verified models are grouped separately. With a Subscription only key, models outside the subscription are marked “(not in the subscription)” and cannot be chosen; they stay listed for when you switch the key back.",
          "To remove a model you no longer use from the select, open “Tidy up the models you picked” below it and press the trash icon. Switch to another model before removing the selected one. You can pick a removed model again from “Find other models”.",
          "Models marked “unverified” have not been checked with TSF Closet. The output format may break, and adult content may be toned down or refused. An unverified text model never reads the current picture. An unverified image model always draws from the prompt: no redraw with the same seed, no redraw from the current picture, no rewrite into an English description. Picture sizes come from the list.",
          "Image models that set the size by tier (1K, 2K…) and aspect ratio, such as Nano Banana and GPT Image, can be picked too. They use the smallest tier and draw portrait at 2:3, landscape at 3:2 and square at 1:1. Model-specific settings such as quality are not sent, so the model defaults apply. For models billed by actual usage, the listed price is an estimate.",
          "A model that thinks before writing may use up the output limit on thinking alone and return no text. A notice or an on-screen error tells you when that happens; generate again or pick another model.",
          "Image models whose portrait, landscape and square sizes cannot be read, that only draw very large pictures (4K and up), that need an input picture (for redrawing or upscaling) or that return vector images appear in the list with the reason but cannot be picked. With a Subscription only API key, models outside the subscription cannot be picked either.",
          "With a pay-as-you-go key, text is paid from the NanoGPT balance on every generation, whichever model you use, and the weekly token allowance is not used. Images use the daily allowance if you have a subscription and the model is included; other models are paid per image. The top bar and Settings show the amount charged. The balance itself is not shown, so check it on the NanoGPT site.",
        ],
      },
      {
        heading: "LM Studio speed guide (reference values)",
        items: [
          'Rough times from sending an instruction in Normal play until the picture appears, with "Auxiliary text generation" set to LM Studio. They change with the PC, the model and the length of the instruction, so treat them only as a reference. They are also shown under "Speed guide (reference values)" in "Set up LM Studio" in the settings screen.',
          "CPU Intel Core i9-12900K, 128 GB of memory (plenty free), GPU RTX 3070, model google/gemma-4-e4b (the default): about 20 seconds.",
          "CPU Intel Core i9-12900K, 32 GB of memory, GPU RTX 3070, model google/gemma-4-e4b (the default): about 30 seconds.",
          "CPU Intel Core i9-12900K, 16 GB of memory, no GPU, model google/gemma-4-e4b (the default): about 1 minute.",
          "CPU AMD Ryzen 7 7840HS, 32 GB of memory, GPU AMD Radeon 780M (integrated), model google/gemma-4-e4b (the default): about 20 seconds.",
          "CPU Intel Core i3-5010U (2.10 GHz), 16 GB of memory, no GPU, model google/gemma-3-1b: about 30 seconds. It is a small model, so the result follows the instruction less closely.",
          'A model other than the default can be chosen under "Model to use" in "Set up LM Studio" once it has been downloaded in LM Studio.',
          "Downloading a model can take more than an hour, depending on the situation.",
        ],
      },
    ],
  },
  adventure: {
    title: "TSF Scenario",
    desc: "A standalone novel game that starts from a transformed state. Five mission types including a romance simulation, with reality alteration and automatic BGM selection.",
    note: 'Each turn runs text and image generation, so wait times are longer than in normal play. You can preview the BGM with "BGM Test" in the menu.',
    open: "Open TSF Scenario",
    details: [
      {
        heading: "Starting a scenario",
        items: [
          'Press "Copy settings to a new scenario" under "Saved Scenarios" to fill the setup screen with the starting session, mission, setting, goal, constraints, story options, protagonist, name and length (days or turns) of a scenario you played. You can edit everything before you start. For authored scenarios, use "Play this scenario again" instead.',
        ],
      },
      {
        heading: "Precise reference",
        items: [
          'With NovelAI, turn on "Use precise character reference" on the setup screen or in the image settings to keep the face consistent using the starting image and portraits. Each reference costs 5 extra Anlas. Available with V4.5 and V5 (except economy mode).',
          "With V5, turns where the outfit changes reference the face and hair without carrying over the old clothes, and turns where the outfit stays reference the clothes too.",
        ],
      },
      {
        heading: "Drawing images",
        items: [
          'With NovelAI, turns and the opening do not draw images by themselves. A button such as "Draw: background (3 left)" appears at the top right of the message window, and each press draws one image in the order background, protagonist sprite, partner sprite, scene (NovelAI requires a person to start each generation).',
          'You can go on to the next turn without drawing; the undrawn images are then replaced by those of the new turn. Only the images turned on with the "draw every turn" settings are queued. The precise reference Anlas confirmation appears when you press the draw button instead of when you send a turn.',
        ],
      },
      {
        heading: "When NovelAI makes every text",
        items: [
          'When NovelAI writes both the story and the auxiliary text ("Auxiliary text generation" set to "Keep NovelAI"), each action runs text generation only once, to follow NovelAI’s API usage policy. A turn writes the story and its outcome (choices, clues, affection and so on) together in one generation.',
          'Image tags are not made during the turn. Press "Read the scene and draw" at the top right of the message window to read the scene and draw one image with that press. The number of images is decided at that point, and each later press of Draw makes one more. If the scene has not changed, there may be nothing to draw.',
          'The story of turns you played without drawing is read together the next time you press "Read the scene and draw" (up to the last three turns).',
          'A dating sim starts in two steps. Starting from the setup screen makes the partner setup and shows an introduction on the play screen. Press "Start the story" to write the first scene.',
          "Regenerating choices is tried only once. A turn whose outcome could not be read continues with the default choices (free input still works).",
          "Even when images are not drawn by NovelAI, this setup draws them one per press of Draw, because making the image tags uses NovelAI text generation.",
        ],
      },
    ],
  },
  talk: {
    title: "Talk & Face-to-Face Mode",
    desc: "During the romance simulation, you can converse one exchange at a time in face-to-face mode. Free chat that does not spend a turn (Talk) opens Character Chat from the action panel, and what you talk about carries into the next scene.",
    note: "Face-to-face mode is turned on in the romance simulation's start screen and image settings; Talk needs Character Chat enabled.",
    open: "Open Character Chat",
    enableParent: "Enable Character Chat first",
  },
  inventory: {
    title: "Inventory System",
    desc: "In the TSF Scenario, things you obtain through conversation and events are tracked as items you can give, use, wear, or discard. Saying you have something does not make it yours; the other person's will and social norms decide the outcome, and a reality alteration can rewrite it directly.",
    note: 'Turn it on with "Enable the inventory system" on the scenario start screen or in the image settings. It greatly changes how the scenario plays out.',
    open: "Open TSF Scenario",
    enableParent: "Enable TSF Scenario first",
  },
  vrm: {
    title: "3D Model (VRM)",
    desc: "Shows a 3D model instead of the partner's portrait in face-to-face mode. The mouth moves with the voice, and the expression and gesture change with every reply.",
    note: 'Register VRM (0.x / 1.0) model files under "3D Model (VRM)" in the settings screen.',
  },
  promptExpander: {
    title: "Prompt Expander",
    desc: "Builds image-generation prompts from natural sentences and generates and saves images independently of the game. Manga (panel) mode is also supported.",
    note: "NovelAI provider only.",
    open: "Open Prompt Expander",
    details: [
      {
        heading: "Precise reference",
        items: [
          'Add up to 6 reference images under "Precise reference", separate from the i2i source, to keep faces or clothes consistent. The type and strength are set per image. Each reference costs 5 extra Anlas. Available with V4.5 and V5 (except economy mode).',
          'V5 offers the "Outfit" reference type and "Also reference outfit", with strength up to 5.0. With V5 it cannot be combined with inpainting.',
          "Give a character reference a name and appearance tags to make it part of the cast. When converting with character prompts on, it is matched to a character prompt by name, and missing traits such as hair color are filled in from the appearance tags. Storyboard drafts use the names as speakers.",
          "In manga, character prompts keep only looks and clothes, while actions and lines go in the panel description, naming each character by looks such as hair color. Restore also brings back precise references (except uploads) with their names.",
          "Only V5 can keep several referenced characters apart (V4.5 blends them into one person). With two or more, a strength around 0.5 is recommended. Characters with similar hair colors blend easily.",
          "References apply to the whole page, so in a manga even panels before a transformation lean toward the referenced look. A panel showing everyone may leave one character out.",
        ],
      },
      {
        heading: "Choosing images",
        items: [
          'For the i2i source, the inpaint source and precise reference images, press "Choose from list" to pick from Prompt Expander entries, sessions, favorites or character portraits. A character portrait is used as an uploaded image for the i2i source, and as a character with its name and appearance tags for precise references.',
        ],
      },
      {
        heading: "Creating the prompt",
        items: [
          'The prompt section switches between "Create with the LLM" and "Write directly". Writing directly shows only the prompt field and hides the instruction and storyboard fields (what you wrote in them is kept). Either way, generation sends the prompt field.',
          'With "Create with the LLM", press "Convert to prompt" on the instruction field and the result goes into the prompt field. The instruction is not changed, so you can edit it and create the prompt again. "Undo" below the prompt field brings back the previous prompt.',
          'In comic mode, "Draft a storyboard from the synopsis" on the synopsis field puts a suggestion into the storyboard field. Edit the storyboard, then press "Convert to prompt" on the storyboard field. To skip the storyboard, press "Convert without storyboard" on the synopsis field. "Restore to fields" puts the synopsis, storyboard and prompt back into their own fields.',
          'For the next page of a comic, first pick earlier pages with "Add to story so far" on history cards (up to 5 pages). The storyboard draft and prompt creation then continue the story, carrying over outfits, looks and the location from the last page. Picked pages are listed in story order above the synopsis field and are kept with the session draft.',
          "If you edit the instruction or storyboard after creating the prompt, a button to create it again from the current text appears below the prompt field. If you generate as it is, the history keeps the text the prompt was made from.",
        ],
      },
      {
        heading: "Handy controls",
        items: [
          "In the instruction or storyboard field, Ctrl+Enter (⌘+Enter on Mac) runs the next step (drafting a storyboard from a comic synopsis, otherwise converting to a prompt), and Ctrl+Shift+Enter generates.",
          "Click a chip in the generate bar at the bottom (model, comic, precise reference and so on) to open that setting's section and jump to it. Anlas and the V5 limit are always shown in this bar.",
          'When generation finishes, the generate bar shows "Show result" (or "Show details" on failure) to jump to the new image or the error. If "Restore to fields" replaced what you were writing, use "Undo" below the prompt field.',
          "What you are writing in the fields (instruction, storyboard and prompt), including edits on the negative conversion card, is kept per session, so it comes back when you switch sessions or reload the page (closing the tab clears it). If you switch sessions while a conversion or storyboard draft is running, the result goes to the session you asked from.",
        ],
      },
      {
        heading: "Using entries elsewhere",
        items: [
          'Press "Make a character" on an entry to create a character with that image as the portrait and open the Characters screen. The appearance tags come from the prompt of the entry.',
        ],
      },
    ],
  },
  characterChat: {
    title: "Character Chat",
    desc: "Talk one-on-one with a character outside the TSF scenario. The guide character Serena remembers your tastes and past play and looks things up when you ask about recent sessions, tendencies or what changed in recent app updates. You can also bring back a character from a past session with the feelings they had at that point, choose the appearance from past images, and ask for a change of clothes to redraw the portrait.",
    note: 'Each reply first decides what to look up, so replies take a little longer than a plain chat. Asking for a change of clothes also runs image generation. Optionally, turning on "Let Serena check the weather" and "Let Serena search the web" in the settings screen lets her look up the weather and recent topics on the web (requires server-side setup).',
    open: "Open Character Chat",
    details: [
      {
        heading: "Portrait",
        items: [
          'Asking for a change of clothes changes the portrait. With NovelAI it is not drawn automatically: a "Draw new look" button appears under the portrait and draws one image when pressed (NovelAI\'s policy requires a human action for every generation).',
          'Even with "Generate a portrait" on, NovelAI does not draw automatically when you open the room or choose a different look; press "Draw new look" to draw it.',
          "With NovelAI, expression variants are drawn one expression at a time.",
        ],
      },
      {
        heading: "When NovelAI makes every text",
        items: [
          'When auxiliary text generation also goes to NovelAI ("Auxiliary text generation" is "Keep NovelAI"), each message runs text generation only once, for the reply, to follow NovelAI’s API usage policy.',
          "What to look up is chosen by fixed rules from the words of your message (recent play, tendencies, tastes, app updates, the weather and so on). Looking into one particular session in detail and web search are not done.",
          'When you ask for a change of clothes, "Draw new look" appears under the portrait after the reply. Pressing it makes appearance tags from your request and draws one image (one text generation and one image). Until then the request stays under "Outfit request" in the right panel.',
          'The conversation summary is not made automatically. When messages pile up, "Remember the talk so far" appears above the input box, and pressing it makes the summary once.',
          '"Ask for a recommended play" makes the reply and the suggestion in one text generation. If the suggestion cannot be read, only the reply is shown.',
          'Choosing a provider other than NovelAI under "Auxiliary text generation" brings back the lookup decision, web search and automatic summaries.',
        ],
      },
    ],
  },
  salon: {
    title: "Salon Management",
    desc: "Run a salon, making your customers' wishes come true with a change of look. Choose a season of 4 weeks (quick) or 12 weeks (full), and after each settlement you can carry your cash and reputation into the next season. Serving works like request mode: ask counselling questions to draw out clues to tastes the customer keeps unsaid, then finish the look in 3 styling turns. The satisfaction at checkout decides sales and reputation, and higher reputation brings more bookings and bigger tips when you grant a wish.",
    note: "The difficulty and season length you choose when opening set the opening funds. Each styling turn generates an image, and the questions and reviews use text generation.",
    details: [
      {
        heading: "Running the salon",
        items: [
          "Cover the weekly fixed costs with your sales and end the season with more cash than you started it with.",
          "Customer type, on the opening screen and in the owner’s office, picks the customers (everyone, men or women) and the body they wish for (auto, female or male). Men wishing for a female body brings only men who want to become women. The customer setting applies from next week’s bookings and the body from the next customer you serve.",
          "Opening a salon and closing a week play a short scene; choose Full, Short or Off in the owner’s office.",
        ],
      },
      {
        heading: "Serving",
        items: [
          "The top of the serving screen shows the satisfaction, with the change since the last styling turn and the line that grants the wish.",
          "The message window shows a chart of the kinds of taste the customer keeps unsaid (✓ when granted, ◆ for the one on their mind). In counselling, press a kind on the chart to write a question about it.",
          "A perfect finish (satisfaction 100) doubles the course price, and granting the wish of a regular who came back in your look adds a regular’s fee.",
          "You can send home a customer you have not styled yet (reputation −3). You can close the week while serving; a styled customer is checked out at the current satisfaction.",
          "In adult styling, all characters are adults aged 18 or over. If a customer's profile or arrival look suggests a child, the visit uses an all-ages request; if the styled look or wish does, the reveal shows no dream.",
          'With NovelAI, the dream scene at the reveal is not drawn automatically; it is drawn when you press "Draw the dream" (you can also check out without it).',
        ],
      },
      {
        heading: "Styling tools",
        items: [
          "The ⚙ on the serving screen changes the direct prompt, negative prompt, i2i strength, and the image and text models (shared with the right panel in normal play).",
          '"Select area" next to the styling instruction lets you paint or pick a mask for the part to restyle (NovelAI only; the area is kept while you serve that customer).',
          'While styling, "Compare" at the top right of the message window shows the look side by side with the previous one or the look on arrival.',
        ],
      },
      {
        heading: "When NovelAI writes the text",
        items: [
          "When the customer’s words (the request, answers, reactions and reviews) are written by NovelAI, each action runs NovelAI text generation only once, to follow NovelAI’s API usage policy.",
          'Opening the serving screen does not write the request. Press "Hear the request" to ask for the customer’s wish once. If it fails, press again to ask once more (an adult styling request changes its content when asked again, and ends up as an all-ages request). You can send the customer home before hearing the request.',
          'When images are also drawn with NovelAI and "Auxiliary text generation" is "Keep NovelAI", a styling turn takes two actions: "Style" draws the image, and "Show the customer" gives the reaction and satisfaction. Until you show the look, you cannot style again or move on to the reveal. The button stays after reloading the page.',
          "If you close the week with a styling turn that was not shown, that turn is not scored and the customer is checked out at the current satisfaction.",
          'The dream scene at the reveal is drawn with "Draw the dream". When "Auxiliary text generation" is "Keep NovelAI", the text of the dream is separate from the image and is written when you press "Hear about the dream" (you can also check out without it).',
          "Answers to questions and the review at checkout are one text generation per action, as before.",
        ],
      },
    ],
    open: "Open Salon Management",
  },
  hakoniwa: {
    title: "Dollhouse",
    desc: 'Watch over the residents of Stardust House, a small boarding house, at your own pace. There is no goal or set objective. Time only moves when you press "Advance the day": three events happen that day and pile up in the chronicle. Whenever you like, step in freely: transform, rewrite or fuse the residents, rewrite the world’s common sense with rules and the world memo, or order scenes.',
    note: "Events, words and chats use text generation; transformations, looks and scene pictures use image generation (choose the image model per world on the Settings tab).",
    details: [
      {
        heading: "A day in the dollhouse",
        items: [
          'Press "Advance the day" and three events happen: the residents gather in the room and talk in speech bubbles (click or Enter for next, Esc to skip).',
          'Events are kept in the chronicle, and moods and relationships change little by little. After playback, a "Day N recap" shows the highlight, what changed most, and a hint of tomorrow.',
          '"Tomorrow’s intervention" next to "Advance the day" lets you pick one push for the next day, such as a gentle nudge or stronger rewrites. The choices change with the situation, and the result appears in the recap.',
          "Multi-day stories (swapped days, a new look, the distance between two residents, investigating the world) arise and reach their climax on their third event.",
        ],
      },
      {
        heading: "Creating a world",
        items: [
          "Besides the 5 residents of Stardust House, you can bring in characters you made on the Characters screen (those with a portrait) or residents you write yourself.",
          "For NovelAI portraits with transparent backgrounds, we recommend NAI Diffusion V5 (Curated in all-ages mode, Full in NSFW mode). Select it in your world’s Settings tab. Generation counts toward your V5 usage limit.",
          'Open "Advanced settings" on the creation screen to use random residents and an experiment theme. "Random residents" puts together residents with different names, personalities and looks (regenerate any one with "Regenerate"; uses text generation).',
          'With "Also generate portraits and dress looks after creating" (on by default), random residents get their portrait and dress look one resident at a time during the opening (two images each). If it is off, "Generate looks for residents without a portrait" on the Residents tab draws them later. With NovelAI, press Draw once per image after the opening.',
          "Pick an experiment theme (keep the swap going, a week of the dress rule, grow the strangeness to a confrontation, transformation experiment, free experiment, or write your own) and its progress appears in the recap. A theme you write also gently shapes events and conversations.",
          '"You and the residents" (also on the Settings tab): with Familiar face (default) they know you, and a look you give them in chat raises their feelings toward you if they wanted it, or lowers them if not. With Unseen presence you are a mysterious voice and an invisible hand; as world strangeness grows they look for you, and after the confrontation it works like Familiar face.',
          'Right after you create a world, an opening introduces its residents and "You and the residents" (click to advance; Skip or Esc closes it). Your first world also gets an explanation of rules, getting involved and how a day goes. Replay it with "Replay the opening" on the Settings tab.',
          "Under Dollhouse on the Settings screen, set the defaults for new worlds (web search, your name, You and the residents, world strangeness, portraits for random residents) and whether the opening plays and includes how to play (first world only, every time, never).",
          "Whatever you write in the world memo on the Settings tab becomes this world’s common sense (what everyone believes has always been true) and applies right away to every generation, ahead of the rules. If it changes how residents look, it is judged per original sex (female, male), and saving it draws a memo look for each resident who changes, one at a time (the same memo is not rechecked).",
          "If the memo look is judged wrong, “Set the look by hand” lets you fix the look tags and body sex for each original sex (a sex with empty tags and the body set to “Keep” does not change). “Redecide from the memo” has the LLM judge again.",
        ],
      },
      {
        heading: "Places and furniture",
        items: [
          "Stardust House has a living room, a garden, a study, a kitchen and a dressing room; switch the place you watch with the chips above the room. Residents move to where their events happen and wander between places as days pass.",
          "On the Furniture tab, place up to four pieces in each place (each piece is one of a kind, and placed furniture may appear in events when it fits).",
          "Spots 1 and 4 are closer to you on the left and right. Spots 2 and 3 are farther back, where you can see tall furniture behind passing residents.",
        ],
      },
      {
        heading: "Talking with residents",
        items: [
          'Click a resident in the room, or press "Hear a word" on the Residents tab, to hear a word that fits their mood.',
          '"Chat" lets you type messages and talk for as long as you like. What you say raises or lowers how the resident feels about you, shown under their name on the Residents tab. Asking "Put on ..." or "Change back" transforms them or undoes it on the spot.',
          'Turn on "Use web search" in the world settings (you agree to the terms when turning it on; the default for new worlds is set under Dollhouse on the Settings screen). With a Tavily API key, chat searches when current information is needed, and about one daily event uses topics the residents care about. Each search uses 1 Tavily credit.',
          'Dialogue is AI-generated, may contain errors or bias, and does not represent the app or its author. Open "Referenced information" to check sources. Conversations continue even if search is unavailable.',
          'When you pick a resident on the Residents tab, the tabs under their name switch between "Transform / Event / Rewrite / Fuse", "Profile" (personality, relationships and memories) and "Looks & edit".',
          "Press a portrait to enlarge it and touch the head, chest or below the waist. The reaction depends on how they feel about you: a resident who likes you welcomes it, one who dislikes you pushes you away (the mood shifts a little and nothing goes into the chronicle).",
          'Residents remember transformations, swaps and events that moved a relationship a lot ("Remembers" under "Profile"), and may bring them up later.',
          'When editing a resident, choose how they call the other residents (given name, family name, with or without an honorific); event and chat lines use it. Random residents get a style that fits their personality, and much older housemates get an honorific. "Relationships" under "Profile" shows what each resident calls the others.',
          'Enter a name under "Your name" on the Settings tab and, once the residents know you (Familiar face, or Unseen presence after the confrontation), they call you by it in one-liners, chat, touch and events. If it is left empty, they speak to you as "you", without a name or a title.',
        ],
      },
      {
        heading: "Rules",
        items: [
          "Up to 3 rules (Ladylike Speech, The Swapped Morning, Rule of Dresses, Romance Ban, Confession Week, and rules you write) can be active at once, and they affect every event from the next day on. Switching a rule makes the residents nearby react briefly (not kept in the chronicle).",
          "A rule you write rewrites the world’s common sense: residents accept it as how things have always been and live by it without complaining, with only a faint sense that something is off (use a transformation when you want surprised or embarrassed reactions).",
          'Built-in rules have combos (such as swap and dresses): with both active, the Rules tab shows "In effect" and events reflect it.',
          'The look of your own rule is set by its look tags (a rule with no tags and no body sex change does not change looks). "Generate looks" on the Rules tab generates a rule look for every resident, one at a time (the progress shows how many are done). When two or more look rules overlap (the Rule of Dresses counts too), you can also generate a combined look.',
          'Choosing "Make female" or "Make male" under "Body sex" on your own rule turns the body of every resident into that sex in the rule look, and events are written with the new body (writing the sex in the look description does not change it). A rule can also change only the body sex, with no look tags. After changing it, generate the looks again.',
        ],
      },
      {
        heading: "Transformations and looks",
        items: [
          '"Transform on the spot" under "Transform / Event" generates a new look (nearby residents’ reactions are added to the chronicle).',
          "Looks are shown in the order transformation or rewritten look → combined look → rule look (the rule turned on last) → memo look → dress → usual, and events and scene pictures use the same look.",
          'Between rules and transformations, whichever came later is on top. A rule turned on after a transformation (combined look, rule look or dress) is layered on it, built from the transformed look (body and hair stay, clothes follow the rule): use "Layer the rule\'s look" on the resident or "Generate looks" on the Rules tab. Turning the rule off shows the transformation again.',
          "A transformation belongs to the body: transforming a swapped resident changes the body they are in now, and when the swap ends the transformed body goes back to its owner.",
          "The resident and the others get used to a transformation or swap day by day (bewildered → trial and error → getting used to it → accepted). After changing back, a remnant lingers for a few days.",
          'Images of residents (usual and dress looks) and your own rules use the tags in the form as they are. "Make tags from the description" fills the field with tags made from the description (saved only when you save). You can edit the tags by hand (up to 2000 characters); changing the description does not change them. A resident needs usual look tags. To redraw, generate the look again after saving.',
          "With NAI Diffusion V5, looks are generated with a transparent background; with other settings (V4.5 or other providers) they are generated on white and made transparent when shown. With providers other than NovelAI (such as OpenRouter), the current look is attached so the same character is redrawn in the same art style.",
          'Rule looks, the combined look and the memo look can be redrawn for chosen residents only with "Choose residents to redraw" (handy when just one portrait came out unlike a portrait, so you need not redraw everyone).',
          "While an event, a transformation, looks or a scene picture is being generated, the bar at the top shows the progress (visible whichever tab is open). With setups that charge API fees, such as OpenRouter, the top bar also shows the running cost.",
          'With NovelAI, one action draws one image (NovelAI\'s policy requires a human action for every generation). Batch generation, saving the world memo, "Change portraits too" on an event and asking for a transformation in chat do not draw right away: the "Draw one at a time" dialog opens and draws one resident each time you press Draw. You can also close it without drawing.',
        ],
      },
      {
        heading: "Ordering events",
        items: [
          'Switch the toggle under "Transform / Event" to "Event" to generate one scene that follows your order with the residents in their current looks, without changing them, and read it as a scene (uses text generation).',
          'Choose who takes part: only them, chosen residents (up to 2) or roommates. It stays in the chronicle as an "Ordered event" and affects mood, relationships, memories and world strangeness.',
          "Besides Auto, the place can be the bathroom, bedroom, kitchen, shopping street, cafe, park, beach or hotel, which becomes the background of the scene and of the scene picture (daily events also happen there when they fit).",
          "No romantic or sexual scene is written between two residents who both have male bodies right now.",
          'Turn on "Change portraits too" to also generate a portrait, one resident at a time, for everyone whose look changed in the event (swapped clothes, a new outfit and so on); the scene opens once everything is ready (uses image generation). The new looks are treated like transformations: they stay in the history and can be undone with "Change back". Nothing is generated when no look changes.',
          'The instruction boxes for Transform, Event, Rewrite and Fuse, "Continue scene" in a scene, the chat box and the look tag boxes for residents and rules have an "Insert a favorite prompt" button, which inserts a saved prompt at the cursor.',
        ],
      },
      {
        heading: "Scenes and scene pictures",
        items: [
          '"Read as a scene" in the chronicle lets you read an event one beat at a time with a background and portraits. The background is the event’s place from the start, and becomes the scene picture once you draw one. "Log" at the top right of the message window lets you reread what you have already read (for a continued scene, it goes back through the earlier scenes).',
          '"Continue scene" lets you order how any of today’s events continues, with the same residents in the same place (your order can move them). It stays in the chronicle as an "Ordered continuation", and world strangeness rises only a little. Turn on "Also draw the scene picture" to have the next scene open with its own picture (on by default when the current scene has one).',
          '"Draw this scene" generates one picture of the event’s residents in their current looks. Events with contact or closeness are marked "Worth a picture".',
          "The outfit changes to fit the scene only in the picture (nude or a towel in the bathroom, a swimsuit at the beach and so on; nude only with NSFW mode on). The residents’ looks and portraits stay the same.",
          "In sexual scenes with NSFW mode on, the picture shows the act you ordered. Unless the scene says they undress, they keep their clothes on.",
          "If you advanced by mistake, use “Back” at the bottom or the ← key to go back one beat. Beats you have read stay in the log.",
        ],
      },
      {
        heading: "Rewriting and fusing residents",
        items: [
          'Switch the toggle on the Residents tab to "Rewrite" to rewrite the world’s common sense about that resident (for example, "has been working as a maid for years"). Unlike a transformation, the resident and everyone else take it as always having been true, and a moment of the new everyday life goes into the chronicle (uses text generation).',
          'With "Change the look too" on, one look that fits the rewrite is generated (when off, no image is made and it applies right away). Each resident can have up to 5 rewrites; remove one with × in the list, which also undoes the look it gave.',
          "A rewrite also rewrites the world, so world strangeness builds up.",
          'Switch the toggle on the Residents tab to "Fuse", choose up to 2 other residents and press "Fuse": they melt into a single resident (uses text and image generation; one portrait is generated). An instruction, if written, is blended into the look and personality. The fused resident speaks as one person with the knowledge and habits of every original, and nearby reactions go into the chronicle.',
          'Turn on "Set the shares" to decide how much of each resident goes into the blend (equal when off). The shares are a guide, so the look and personality may not follow the numbers exactly. The name comes from the resident with the largest share (on a tie, the resident you had selected) and can be changed later in the resident editor.',
          'What goes into a fusion is each resident as they are at that moment: a transformed resident blends in with the transformed look, a resident in a rule look or dress with that look, and rewrites (for example, "has been working as a maid for years") blend into the job and life story. When a fused resident is fused again, its current look, personality and life story blend in as one person.',
          'Residents are kept as they were when they fused, and "Split back into the originals" brings them back (conversations and affinity from the fused time are not kept). After fusing a fused resident again, choose "Undo the last fusion" or "Split everyone back into the originals". Every original is kept and counts toward the 10-resident limit. A resident in a swap can be neither fused nor split back.',
          'If the world memo says residents are fused (for example, "Kaoru Kujo and Aoi Takase have fused into one person"), it is read on save and a "Fuse" button appears under the memo for each group; nothing fuses until you press it. A memo fusion is treated as having always been true: no reaction scene, no world strangeness. Removing the text does not undo it; split them back from the fused resident.',
        ],
      },
      {
        heading: "Affinity, records and invitations",
        items: [
          "Write a “Gender term” (for example Otokonoko) when editing a resident to use it on screen and in how talks and events refer to them. The body drawn in pictures keeps the gender you chose (female or male).",
          "Open “Affinity” (“Affinity and intimacy record” in NSFW mode) when editing a resident to change their affinity toward you and between residents. A value between residents is set on both sides.",
          "In NSFW mode, how many times each pair had a sex scene in events is counted as the “Intimacy record” and shown under Profile. You can also change the counts when editing, and they are reflected in talks and events. Events from before this feature are not counted.",
          "When you chat with a resident whose affinity toward you is “Close” (30 or more), they may add a date invitation to their reply (and an intimate one in NSFW mode; once a day per resident; in a world where you are unseen, only after the confrontation).",
          "Pick “Accept as a woman” or “Accept as a man” on the invitation card to choose your gender for that scene; a scene of the two of you is written and opened as a scene (uses text generation). Invitations from residents with a male body can only be accepted as a woman.",
          "Accepting a date raises affinity a little, and accepting an intimate invitation adds one to the intimacy record. “Not this time” declines it. You cannot order a continuation of an accepted invitation scene.",
          "Remarks and touch reactions are kept in the conversation history, so the resident remembers them in later chats (marked “Remark” or “Touch” in the log).",
        ],
      },
      {
        heading: "World strangeness, records and BGM",
        items: [
          'In worlds that use "world strangeness" (on by default, also on the Settings tab), rule switches and transformations make residents notice the rewrites (stillness → stirring → probing); at 80 they call out to the writer once (Unseen presence worlds only, which also get investigations). A transformation in chat adds only a little once they know you. The top bar shows the stage and value.',
          "What you observe in the dollhouse (days, events, rules, transformations, dresses, swaps, strangeness and more, 17 records) is counted across all worlds and recorded under Dollhouse on the Achievements screen.",
          "Use ♪ in the top bar or in the scene’s message window to turn the BGM on or off and change the volume (separate from the TSF scenario and salon settings; off at first).",
          "The garden’s own track plays normally; while an event is shown, the track chosen to fit the scene when the event was made plays instead (a story’s climax or the confrontation with the writer tends to get a special track).",
        ],
      },
      {
        heading: "Generating text with NovelAI only",
        items: [
          'When both the events and the auxiliary text generation run on NovelAI ("Auxiliary text generation" left on NovelAI), text generation runs only once per action, following NovelAI’s API usage policy.',
          '"Advance the day" writes the three events of the day in one text generation. An event that could not be read becomes a short stock event, and nothing is rewritten. On days that bring in news, the search words are picked from a fixed list of topics.',
          "Chat writes the reply together with the judgement of affinity, invitations and transformation requests in one generation. If the judgement cannot be read, only the reply is used and affinity does not move. Chat does not search the web.",
          'A transformation, and a rewrite that also changes the look, take two actions. The first draws the new look; pressing "Watch the reactions" under the stage (under the reply inside a chat) writes the reactions of the people around once. You can go on without pressing it, but it is gone once the day advances. A rewrite that does not change the look finishes in one action.',
          'When world strangeness reaches 80, the event where the residents call out to the writer does not happen inside that action. "The residents are starting to notice that something is off about their world" appears under the stage, and pressing "Watch the confrontation" makes it happen. You can also advance the day without pressing it.',
          'An ordered event and its continuation are written once. The "Change portraits too" and "Also draw the scene picture" switches are not carried out in the same action even when they are on: open the scene of the event, then press "Change portraits too" or "Draw this scene" at the top right of the message window.',
          'Saving the world memo does not judge right away whether it changes how residents look. Press "Check whether it changes looks" under the memo to judge it. A random resident whose look tags could not be made gets the default tags for their gender (you can fix them by editing the resident).',
          "Even when images are not drawn with NovelAI, pictures are drawn one at a time with Draw in this setup (making the image tags is a NovelAI text generation).",
          'If you choose a provider other than NovelAI under "Auxiliary text generation", the reactions to a transformation, the judgements in chat, web search and portrait changes run in one action as before. The text of events stays on NovelAI, so writing the day in one generation and "Watch the confrontation" stay the same.',
          'A fusion also takes two actions. The first writes the fused resident once and draws the portrait; pressing "Watch the reactions" writes the reactions once. A fusion in the world memo is not read when you save: press "Read the fusion from the memo" under the memo to read it.',
        ],
      },
    ],
    open: "Open Dollhouse",
  },
  voice: {
    title: "Line Read-Aloud (Speech Synthesis)",
    desc: "Reads character lines aloud. Available in normal-play chat and in the TSF Scenario's face-to-face mode.",
    note: 'Requires the AivisSpeech engine. Set it up under "Speech Synthesis (AivisSpeech)" in the settings screen.',
  },
  playMemory: {
    title: "Play Memory",
    desc: "Automatically summarizes the course of each play and feeds it into later generation. Settings you want to keep can be written as a user memo.",
    note: 'When enabled, an auto memo is generated per response, so completion may take longer. When NovelAI makes every text, it is not updated after each turn; press "Regenerate Automatic Memory" and "Take in the rest" to take in 30 interactions at a time.',
    enabledHint:
      'A "Play Memory" panel appears on the right side of normal play',
  },
};
