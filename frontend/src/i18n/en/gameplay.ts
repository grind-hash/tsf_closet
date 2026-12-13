export const gameplay = {
  apiCost: "API Cost",
  resetCost: "Reset cost",
  maskConfigured: "✓ Mask is configured",
  chatFetchFailed: "(Failed to fetch response)",
  chatNetworkError: "(A network error occurred)",
  textFilteredTitle: "The text stopped partway",
  textErrorTitle: "Could not generate the text",
  imageAlt: "Character image",
  anlasTitle: "Confirm additional Anlas usage",
  anlasCancel: "Cancel",
  anlasDoNotShowAgain: "Don't show again until browser closes",
  anlasPreciseReferenceBody:
    "Using precise reference images will consume an extra <strong>{{cost}} Anlas</strong>. Continue?",
  preciseRefDropTitle: "Drop to add as a precise reference image",
  preciseRefDropHint: "PNG / JPEG / WebP, up to 10MB, max 6 images",
  preciseRefDropResultTitle: "Precise reference images",
  anlasProceed: "Proceed",
  novelaiUsageLabel: "V5 limit",
  novelaiUsageExhausted: "Exhausted",
  novelaiUsageTooltip: "Remaining NAI Diffusion V5 quota: {{percent}}%",
  v5UsageExhaustedBody:
    "You have used up the NAI Diffusion V5 usage limit. Generating now will consume Anlas. Continue?",
  deleteMessageTitle: "Delete Message",
  deleteMessageConfirm: "Delete this message and its response?",
  deleteMessageResponsePreview: "Response to delete: {{preview}}",
  deleteMessageAction: "Delete",
  deleteMessageCancel: "Cancel",
  deleteMessageError: "Failed to delete message",
  editMessageTitle: "Edit & Regenerate",
  editMessageConfirm:
    "Undo the latest message and restore it to the input for editing? (Image and parameter changes will not be rolled back)",
  editMessageAction: "Undo & Edit",
  editMessageCancel: "Cancel",
  providerStatus: {
    label: "Current setup and usage",
    hint: "Which provider generates the text and the images is set in the config file (config.env).",
    roleSeparator: " & ",
    roles: {
      text: "Text",
      aux: "Auxiliary",
      image: "Images",
    },
    names: {
      novelai: "NovelAI",
      nanogpt: "NanoGPT",
      openrouter: "OpenRouter",
      selfhost: "Self-hosted",
      lmstudio: "LM Studio",
    },
  },
  nanogptUsageLabel: "NanoGPT usage",
  nanogptLoading: "Loading usage…",
  nanogptTokens: "Input {{used}} / {{limit}} (this week)",
  nanogptTokensTitle:
    "Input tokens used this week on your NanoGPT subscription. Resets at {{reset}}.",
  nanogptImages: "Images left: {{remaining}}",
  nanogptImagesTitle:
    "Images left today ({{limit}} per day). Resets at {{reset}}.",
  nanogptReference: "Pay-as-you-go: about {{amount}}",
  nanogptReferenceTitle:
    "A reference amount: the NanoGPT generation seen in this browser, converted at pay-as-you-go prices. Within the subscription allowance, it is not actually charged.",
  nanogptCharged: "Charged {{amount}}",
  nanogptChargedTitle:
    "The amount NanoGPT actually charged. It is $0 within the subscription allowance.",
  nanogptChargedPaygTitle:
    "The amount actually charged for the NanoGPT generation seen in this browser. With a pay-as-you-go key, text is paid from your NanoGPT balance on every generation.",
  nanogptResetCost: "Reset the cost display to 0",
  nanogptResetCostConfirmTitle: "Reset the cost display to 0?",
  nanogptResetCostConfirmBody:
    "This resets the pay-as-you-go reference amount ({{reference}}) and the charged amount ({{charged}}) to 0. The current numbers cannot be restored afterwards.",
  nanogptResetCostConfirmNote:
    "Your remaining NanoGPT allowance and what you are actually billed do not change.",
  nanogptResetCostConfirmProceed: "Reset to 0",
  nanogptResetCostConfirmCancel: "Cancel",
  nanogptNotConfigured:
    "NANOGPT_API_KEY is not set. Add it to the config file and restart.",
  nanogptUnauthorized:
    "NanoGPT did not accept the API key. Check NANOGPT_API_KEY in the config file.",
  nanogptInactive:
    "The NanoGPT subscription is not active. Check your subscription on NanoGPT.",
  nanogptUnavailable: "Could not read the NanoGPT usage.",
  nanogptStale: "Numbers as of {{time}} (could not reload).",
  nanogptImagesExhausted:
    "The daily image allowance is used up (resets at {{reset}}). Text generation still works.",
  nanogptImagesExhaustedOverflow:
    "The daily image allowance is used up (resets at {{reset}}). With this API key, further images are paid from your balance.",
  nanogptTokensExhausted:
    "The weekly input token allowance is used up (resets at {{reset}}).",
  nanogptTokensExhaustedOverflow:
    "The weekly input token allowance is used up (resets at {{reset}}). With this API key, further text is paid from your balance.",
  imageBatchTitle: "Generate several images",
  imageBatchBody: "This will generate {{count}} images. Continue?",
  imageBatchBodyUpTo: "This will generate up to {{count}} images. Continue?",
  imageBatchRemaining: "You have {{remaining}} left today.",
  imageBatchRemainingUnknown:
    "Could not read how many images you have left today.",
  imageBatchRemainingUnknownOverflow:
    "Could not read how many images you have left today. Images past the allowance are paid from your balance.",
  imageBatchExceeds:
    "This is more than you have left today, so generation will stop partway.",
  imageBatchExceedsOverflow:
    "This is more than you have left today, so the rest is paid from your balance.",
  imageBatchPaidFromBalance:
    "Pictures from the selected image model do not use today’s image allowance: each one is paid from your NanoGPT balance.",
  imageBatchProceed: "Generate",
  imageBatchCancel: "Cancel",
  imageBatchDoNotShowAgain: "Don’t show again until the browser closes",
};
