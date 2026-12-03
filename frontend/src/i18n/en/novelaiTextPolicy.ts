export const novelaiTextPolicy = {
  modes: {
    game: "Normal play",
    adventure: "TSF Scenario",
    characterChat: "Character Chat",
    salon: "Salon Management",
    hakoniwa: "Dollhouse",
  },
  title: "{{mode}} is not available with the current settings",
  reason:
    "NovelAI's API usage policy asks that each generation be started by a person. {{mode}} runs NovelAI text generation several times behind a single action, so it is turned off with the current settings.",
  howToTitle: "To use it",
  howToAux:
    'Choose OpenRouter or your own server under "Auxiliary text generation" in the settings screen. Text generation other than the main text moves there, so only the main text goes to NovelAI, once per action (OPENROUTER_API_KEY or LITELLM_BASE_URL is required in the config file, config.env).',
  howToAuxNotEnough:
    '{{mode}} also writes the main text several times per action, so choosing a provider under "Auxiliary text generation" is not enough. It will be reworked to generate once per action.',
  howToPrevious:
    'Turn on "Use the previous behavior with NovelAI" in the settings screen. This brings back the behavior of earlier versions, but it includes generation that does not follow the policy, so your NovelAI account may be suspended or otherwise restricted.',
  openSettings: "Open settings",
  memoryBlocked:
    'Turned off with the current settings to follow NovelAI’s API usage policy (it generates text many times in a row). Choose OpenRouter or your own server under "Auxiliary text generation" in the settings screen, or turn on "Use the previous behavior with NovelAI", to use it.',
};
