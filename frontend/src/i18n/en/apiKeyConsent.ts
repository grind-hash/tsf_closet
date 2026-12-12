export const apiKeyConsent = {
  title: "About API Key Usage",
  intro:
    "This app uses the NovelAI API key configured in config.env for the following purposes. Do you agree?",
  usagePlanTitle: "Plan & Balance Retrieval",
  usagePlanDesc:
    "Used to determine your Opus plan status and display the current Anlas balance",
  usageImageTitle: "Image Generation",
  usageImageDesc: "Generates transformation images of your character",
  // 文章を NanoGPT で生成し、NovelAI では絵だけを描く構成
  usageImageOnlyDesc:
    "Generates transformation images of your character. Text is generated with NanoGPT, so the key is not used for NovelAI text generation",
  usageTextTitle: "Text Generation",
  usageTextDesc:
    "Generates mood text, dialogue, self-mode character personality text, and image prompts",
  safety:
    "This app is open-source and designed to run on your local machine (localhost). Your API key is never stored in the browser or sent to any external server.",
  notice: "As a general security measure, we recommend ",
  noticeStrong: "resetting your API key periodically",
  noticeEnd: ".",
  decline: "Cancel",
  consent: "Agree & Continue",
  // NovelAI と NanoGPT の同意をまとめて取るダイアログ
  combined: {
    intro:
      "This app uses the NovelAI and NanoGPT API keys configured in config.env for the following purposes. Do you agree? Select a heading to see the details for each key.",
    novelaiTitle: "What the NovelAI API key is used for",
    nanogptTitle: "What the NanoGPT API key is used for",
    summarySeparator: ", ",
    safety:
      "This app is open-source and designed to run on your local machine (localhost). Your API keys are never stored in the browser or sent anywhere other than their own services (NovelAI and NanoGPT).",
  },
  // 前に同意した範囲より広く使う構成に変わったとき
  reconfirm:
    "The current setup uses this API key for more than you agreed to before, so please confirm again.",
  nanogpt: {
    intro:
      "This app uses the NanoGPT API key configured in config.env for the following purposes. Do you agree?",
    usagePlanTitle: "Usage Retrieval",
    usagePlanDesc:
      "Used to display what is left on your subscription (input tokens this week, images today) and the type of your key",
    usageImageDesc:
      "Generates transformation images and portraits of your characters. When an image is redrawn from the current one, that image is sent to NanoGPT",
    usageTextDesc:
      "Generates mood text, dialogue, story text and image prompts. To write an image prompt, the current image may be sent to NanoGPT to be read",
    usageTextOnlyDesc:
      "Generates mood text, dialogue, story text and image prompts. Pictures are generated with NovelAI",
    usageAuxOnlyDesc:
      "Used for auxiliary text generation other than the main text (planning, judging, converting to image tags, summaries and so on). The main text (story, feelings, replies) and pictures are generated with NovelAI, but earlier conversation and feelings text may be sent to NanoGPT for summaries and judgments (pictures are not sent)",
    declineAux: "Switch back to NovelAI",
    declineAuxNote:
      'Choosing "Switch back to NovelAI" sets the provider in the "Auxiliary text generation" setting back to "Keep NovelAI" and continues.',
    safety:
      "This app is open-source and designed to run on your local machine (localhost). Your API key is never stored in the browser or sent anywhere other than NanoGPT.",
    subscriptionOnly:
      "We recommend a “Subscription only” API key. Nothing is paid from your balance even after the allowance runs out.",
  },
};
