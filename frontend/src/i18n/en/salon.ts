export const salon = {
  eyebrow: "SALON",
  title: "Salon Management",
  lead: "Make your customers' wishes come true with a change of look, and run the salon in seasons of 4 or 12 weeks. Every week the fixed costs (property tax, upkeep) exceed your day-job income, so your cash drops by {{net}}. Make it up with the sales from serving customers.",
  loading: "Loading…",
  open: {
    heading: "Open a new salon",
    nameLabel: "Salon name",
    namePlaceholder: "e.g. Le Rêve Secret",
    difficultyLabel: "Management difficulty",
    difficulty: {
      easy: "Easy",
      normal: "Normal",
      hard: "Hard",
    },
    difficultyDesc: {
      easy: "Opening funds {{cash}}. You never go bankrupt, even without serving anyone",
      normal:
        "Opening funds {{cash}}. Neglecting your customers leads to bankruptcy",
      hard: "Opening funds {{cash}}. A run of low-satisfaction visits leads to bankruptcy",
    },
    seasonLabel: "Season length",
    season: {
      short: "4 weeks · Quick",
      standard: "12 weeks · Full",
    },
    seasonDesc: {
      short:
        "Two customers from the first week, a dozen or so in the season. The opening funds are smaller to match the 4 weeks",
      standard:
        "One customer in the first week. Build up your reputation to welcome more customers",
    },
    sensitiveHint:
      "Customers arrive with adult wishes, and the reveal shows one picture of a brief dream where, in that look, the wish comes true. All characters are adults aged 18 or over. If a customer's profile or look suggests a child, the visit uses an all-ages request; if the styled look or wish does, no dream is shown. It starts as set in your most recent salon, and you can switch it in the owner's room after opening.",
    goal: "The season succeeds if your final cash is above the opening funds. As a guide, make every other customer's wish come true. A granted wish also brings a tip that grows with your reputation, and a regular's fee. After the settlement, you can go on to the next season.",
    submit: "Open the salon",
  },
  list: {
    heading: "Your salons",
    empty: "No salons yet",
    week: "Week {{week}} / {{total}}",
    season: "Season {{season}}",
    status: {
      active: "Open",
      completed: "Season closed",
      bankrupt: "Bankrupt",
    },
    cash: "Cash {{cash}}",
    open: "Open the owner's room",
    delete: "Delete",
    deleteTitle: "Delete this salon?",
    deleteBody:
      "Deletes all books, bookings, and reviews of “{{name}}”. The sessions you served stay in your history.",
    deleteConfirm: "Delete",
  },
  office: {
    back: "Back to salons",
    weekLabel: "Week",
    weekOf: "/ {{total}}",
    seasonOf: "Season {{season}} (weeks {{start}}–{{end}})",
    cash: "Cash",
    reputation: "Reputation",
    weeklyBalance: "Every week",
    weeklyBalanceValue: "Day job +{{salary}} / Fixed costs −{{fixed}}",
    sensitive: "Explicit treatments (adult)",
    sensitiveHint:
      "Customers arrive with adult wishes, and the reveal shows one picture of a brief dream where, in that look, the wish comes true. All characters are adults aged 18 or over. If a customer's profile or look suggests a child, the visit uses an all-ages request; if the styled look or wish does, no dream is shown. Takes effect from the next customer you serve.",
    sensitiveNsfwOff: "No effect while NSFW mode is off.",
    sensitiveOpenSettings: "Open settings",
    cutscene: "Opening and week-closing scenes",
    cutsceneHint:
      "When you open a salon and when you close a week, a scene shows the ledger and the doors opening. Click or press a key to go on one step at a time, or skip to the end.",
    cutsceneModes: {
      full: "Full",
      short: "Short",
      none: "Off",
    },
    bookings: "This week's bookings",
    bookingsHint:
      "Each 25 reputation adds one booking next week (up to 4). A granted wish brings a tip that grows with your reputation. Customers whose wish came true come back next week in the look you styled, and granting their wish again adds a regular's fee. Each visit allows 3 styling turns and 2 questions.",
    bookingsEmpty: "No bookings this week",
    visitFirst: "First visit",
    visitNumber: "Visit #{{count}}",
    previousReview: "Last review",
    visitStatus: {
      booked: "Booked",
      serving: "Serving",
      done: "Checked out",
      declined: "Declined",
    },
    serve: "Start serving",
    resume: "Return to serving",
    decline: "Decline the booking (reputation −3)",
    declineTitle: "Decline this booking?",
    declineBody:
      "Declines the booking from {{name}}. Reputation drops by {{penalty}}.",
    doneSummary:
      "Satisfaction {{satisfaction}}% · Paid {{payment}} · Reputation {{delta}}",
    fulfilled: "Wish granted",
    closeWeek: "Close the week and move on",
    closeWeekFinal: "Close the week and settle the season",
    closeWeekHint:
      "You receive {{salary}} from your day job and pay {{fixed}} in fixed costs",
    closeWeekServing:
      "{{name}}, whom you are serving, is sent home if not yet styled (reputation −{{penalty}}), or checked out at the current satisfaction",
    closeWeekTitle: "Close week {{week}}?",
    closeWeekPending:
      "{{count}} booking(s) have not been served. They count as declined and reputation drops by {{penalty}}.",
    closeWeekBody:
      "After closing, you can no longer serve this week's bookings.",
    closeWeekConfirm: "Close the week",
    ledgerExtraCost: "Extra turns {{amount}}",
    ledger: "Books",
    ledgerEmpty: "No week has been closed yet",
    ledgerColumns: {
      week: "Week",
      revenue: "Sales",
      balance: "Day job − Fixed",
      served: "Served / Declined",
      cashEnd: "Cash at close",
      reputation: "Reputation",
    },
    chartTitle: "Cash at the close of each week",
    chartStart: "Open",
    chartWeek: "W{{week}}",
    chartGoal:
      "The horizontal line marks the opening funds ({{cash}}). Closing the season above it is a success",
    chartGoalSeason:
      "The horizontal line marks the cash at the start of this season ({{cash}}). Closing the season above it is a success",
    chartDescription:
      "From opening funds of {{start}} to {{cash}} at the close of week {{week}}",
    reviews: "Reviews",
    reviewsEmpty: "No reviews yet",
    reviewMeta: "Week {{week}} · {{name}} · Satisfaction {{satisfaction}}%",
    viewRecord: "View styling record",
    returningLook: "Coming back in the look from the last visit",
    keptLook: "Back next week in this look",
    result: {
      success: "The season closed in the black",
      partial: "The season closed without bankruptcy",
      bankrupt: "The salon went bankrupt",
    },
    resultDetail:
      "Final cash {{cash}} (difference from the {{start}} at the start of the season: {{profit}})",
    resultSeason: "Season {{season}} settlement",
    nextSeason: "Keep the salon open for another season",
    nextSeasonHint:
      "Carries your cash and reputation over into season {{season}} of the same length ({{weeks}} weeks). The success line is the cash at the start of that season.",
    bankruptDetail: "The cash ran out at the close of the week ({{cash}})",
    achievements: "See achievements",
    newSalon: "Open a new salon",
  },
  cutscene: {
    label: "Closing the week",
    founded: "Founded",
    term: "Your {{weeks}}-week season begins",
    openingLedgerTitle: "Opening ledger",
    initialCash: "Opening funds",
    weeklySalary: "Day-job income each week",
    weeklyFixedCost: "Fixed costs each week",
    goal: "End week {{weeks}} with more cash than your opening funds to succeed",
    resultSeason: "Season {{season}} settlement",
    week: "Week {{week}}",
    closed: "Closed",
    opened: "Open",
    ledgerTitle: "Week {{week}} ledger",
    served: "Served {{served}} · Declined {{declined}}",
    revenue: "Sales",
    extraCost: "Extra styling",
    salary: "Day-job income",
    fixedCost: "Fixed costs",
    cashEnd: "Cash at week's end",
    reputation: "Reputation",
    regular: "{{name}} will come back in that look",
    achievement: "Achievement unlocked",
    bookings: "Bookings this week: {{count}}",
    bookingsNone: "No bookings this week",
    seized: "SEIZED",
    skip: "Skip",
    next: "Next",
    close: "Close",
    preferShort: "Shorter next time",
  },
  serving: {
    back: "Back to the owner's room",
    hudWeek: "Week {{week}} · {{salon}}",
    turns: "Styling",
    questions: "Questions",
    remaining: "{{remaining}} / {{limit}} left",
    acts: {
      counsel: "Counselling",
      styling: "Styling",
      reveal: "Reveal",
      checkout: "Checkout",
    },
    wish: "Wish",
    counselHint:
      "Behind the wish are tastes the customer has not put into words. Ask questions for clues before you start styling.",
    questionLabel: "Ask the customer",
    questionPlaceholder: "e.g. Do you have a favorite color?",
    ask: "Ask ({{count}} left)",
    asking: "The customer is thinking…",
    questionsUsed: "No questions left",
    chart: "Chart",
    chartHint:
      "The kinds of taste the customer has not put into words. Press one to write a question about it.",
    chartFocus: "On their mind",
    chartMet: "Granted",
    chartPending: "Not yet",
    chartAsked: "Asked",
    askAbout: "May I ask what you like about the {{category}}?",
    satisfactionMeter:
      "Satisfaction {{satisfaction}}% · {{threshold}}% grants the wish",
    satisfactionUp: "+{{delta}}",
    satisfactionDown: "−{{delta}}",
    satisfactionSame: "±0",
    satisfactionBefore: "Shown after styling",
    sendHome: "Send the customer home (reputation −{{penalty}})",
    sendHomeTitle: "Send the customer home?",
    sendHomeBody:
      "Sends {{name}} home before any styling. As with declining a booking, reputation drops by {{penalty}}.",
    startStyling: "Start styling",
    instructionLabel: "Styling instruction",
    instructionPlaceholder: "e.g. Change into a pale blue one-piece dress",
    style: "Style ({{count}} turn(s) left)",
    styleRange: "Style the selected area ({{count}} turn(s) left)",
    rangeSelect: "Select area",
    rangeChip: "Area: {{name}}",
    rangeHandDrawn: "hand-drawn",
    rangeClear: "Clear the area and style the whole look",
    rangeNovelaiOnly:
      "The area is only used when images are drawn with NovelAI. With the current settings, the whole image is redrawn.",
    styling: "Styling…",
    turnsUsed: "No styling turns left",
    toReveal: "Move on to the reveal",
    reaction: "How the customer looks",
    waiting: "The customer is waiting in front of the mirror",
    transparent: "Cutout",
    transparentHint:
      "Make the customer's image background transparent and place them in the salon",
    revealBefore: "On arrival",
    revealAfter: "After styling",
    experience: "A dream in this look",
    experienceBlocked:
      "The look or wish suggests a child, so the dream scene was not drawn.",
    experienceGenerating: "Drawing the dream where their wish comes true…",
    experienceFailed:
      "Could not draw the dream. Try again, or check out as is.",
    experienceRetry: "Draw the dream again",
    experienceReady:
      "You are using NovelAI, so the dream scene is drawn when you press Draw the dream. You can also check out without it.",
    experienceDraw: "Draw the dream",
    experienceAsk: "Hear about the dream",
    experienceAskHint:
      "The dream scene is drawn. Press Hear about the dream to write what happens in it. You can also check out without it.",
    experienceAsking: "Hearing about the dream…",
    sensitiveFallback:
      "An adult request could not be written for this customer, so this visit uses an all-ages request.",
    sensitiveFallbackMinor:
      "This customer's profile or look suggests a child, so this visit uses an all-ages request.",
    typing: "{{name}} is speaking",
    extraTurn: "Add a styling turn ({{price}})",
    extraTurnHint:
      "Pay from your cash for one more styling turn. Once per visit.",
    extraTurnNoCash: "Not enough cash for an extra styling turn",
    extraTurnBuying: "Preparing the extra turn…",
    extraTurnTitle: "Add a styling turn?",
    extraTurnBody:
      "Pay {{price}} from your cash for one more styling turn (cash {{cash}} → {{after}}). Once per visit.",
    extraTurnConfirm: "Pay and style",
    extraCost: "Extra turn",
    revealHint:
      "Show the result to the customer. Checking out decides the satisfaction and the payment.",
    checkout: "Check out",
    checkingOut: "The customer is writing a review…",
    satisfaction: "Satisfaction",
    payment: "Payment",
    reputation: "Reputation",
    fulfilled: "Wish granted",
    seal: "Granted",
    notFulfilled: "Just short of the wish",
    notFulfilledAfterExperience:
      "Just short of the wish, but the dream was better than they expected",
    experienceBonus: "Of which, the dream in this look",
    coursePerfect: "A perfect finish",
    tip: "Tip for your reputation",
    regularFee: "Regular's fee",
    returningLook:
      "Back in the look from the last visit. This time it is an additional request on top of it",
    keptLook: "They will stay in this look and come back next week wearing it",
    revertedLook: "They went home back in their original look",
    revertedAfterExperience:
      "They went home in their original look, still glowing from the dream",
    review: "Review",
    log: "Log",
    compare: "Compare",
    compareHint:
      "Compare each styled look with the one before it or with the look on arrival (after at least one styling turn, until the reveal)",
    logTitle: "Visit log",
    logEmpty: "Nothing recorded yet",
    logQuestion: "Question",
    logInstruction: "Styling",
    logExperience: "Dream",
    close: "Close",
    preparing: "Welcoming the customer…",
    requestWaiting:
      "The customer has arrived. Press Hear the request to ask for their wish today.",
    askRequest: "Hear the request",
    askingRequest: "Hearing the customer’s wish…",
    requestRetry: {
      same: "Press again to ask once more.",
      self: "Press again to ask once more with a different wish.",
      all_ages:
        "Press again to ask once more, this time as an all-ages request.",
    },
    unshown:
      "The styling is done. The customer has not looked in the mirror yet.",
    show: "Show the customer",
    showing: "The customer is looking in the mirror…",
    showHint:
      "Showing the look gives you the customer’s reaction and satisfaction. Until then, you cannot style again or move on to the reveal.",
    notFound: "This booking was not found",
    closed: "This visit is already over",
  },
  customerType: {
    genderLabel: "Customers",
    gender: { any: "Everyone", man: "Men", woman: "Women" },
    bodyLabel: "Body they wish for",
    body: { any: "Auto", female: "Female", male: "Male" },
    count: "Matching customers: {{count}}",
    countZero:
      "No customer matches, so no bookings will come in. Add characters on the Characters screen or choose another option.",
    bodyHint:
      "Set Customers to Men and Body they wish for to Female to get only men who want to become women. With Auto, it follows how each customer feels about TSF.",
    officeTiming:
      "The customer setting applies from next week's bookings, and the body from the next customer you serve. Regulars who kept their look ask for more in their current look.",
  },
  bgm: {
    settings: "Sound settings",
    enable: "Play BGM",
    enableHint:
      "Plays music that fits the serving and the owner's room. Set separately from the TSF scenario",
    volume: "Volume",
    bgmVolume: "BGM volume",
    seEnable: "Play sound effects",
    seEnableHint:
      "Plays sound effects at checkout and in the opening and week-closing scenes. Turning it on plays one so you can check the volume",
    seVolume: "Sound effect volume",
    autoplayBlocked:
      "The browser blocked autoplay. Click anywhere on the screen to start playback.",
  },
  generation: {
    settings: "Generation settings",
    sharedNote:
      "These are the same settings as the right panel in normal play. Changes here also apply to normal play, starting with the next styling.",
    otherProviderNote:
      "The image settings have no effect because the image provider is not NovelAI. The provider is set in the config file (config.env).",
    modelSfwInUse:
      'This customer is drawn as all-ages, so the "{{label}}" model is used.',
    modelNsfwInUse:
      'This customer is drawn with explicit treatments, so the "{{label}}" model is used.',
    textModelHint:
      "In the salon, it writes the feelings, answers to questions, reviews, and requests.",
  },
};
