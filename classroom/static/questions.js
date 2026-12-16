// Each subject has 120 prompts. Rotate topics before revisiting one with a new task.
const nextQuestions = (() => {
  const topics = {
    primary: [
      ["rainbows", "shadows", "melting ice", "magnets", "floating objects", "echoes", "day and night", "friction", "the water cycle", "Moon phases", "static electricity", "evaporation", "reflections", "gravity", "vibrations", "air resistance", "clouds", "insulation", "dissolving sugar", "the seasons"],
      ["a lost key", "a talking fox", "a tiny astronaut", "a secret tunnel", "a sleeping giant", "a flying bicycle", "a runaway robot", "a lighthouse keeper", "an invisible dog", "a dragon at school", "a mysterious suitcase", "a midnight train", "a time traveller", "a floating castle", "a magic paintbrush", "a lonely ghost", "a missing crown", "a pirate chef", "an underwater city", "a surprise visitor"],
      ["a hedgehog", "an oak tree", "a honeybee", "a frog", "a robin", "a sunflower", "a fox", "a garden snail", "a penguin", "a butterfly", "a dolphin", "a bat", "a polar bear", "a cactus", "a squirrel", "a barn owl", "a rabbit", "a spider", "a bluebell", "an earthworm"]
    ],
    secondary: [
      ["energy transfer", "refraction", "electrical resistance", "acceleration", "sound waves", "thermal conduction", "pressure in liquids", "density", "magnetic fields", "the greenhouse effect", "diffusion", "evaporation", "air resistance", "electromagnets", "elasticity", "convection", "friction", "light reflection", "gravitational attraction", "heat radiation"],
      ["school uniforms", "later school starts", "free bus travel", "mobile phones in lessons", "school gardens", "AI in homework", "four-day school weeks", "plastic packaging", "public libraries", "competitive sport", "animal testing", "space exploration", "online privacy", "school trips", "cycling to school", "fast fashion", "compulsory music lessons", "wind farms", "social media age limits", "exams"],
      ["photosynthesis", "aerobic respiration", "osmosis", "digestion", "natural selection", "pollination", "cell division", "transpiration", "blood circulation", "seed dispersal", "decomposition", "gas exchange", "protein synthesis", "temperature regulation", "fertilisation", "water uptake in roots", "inheritance", "vaccination", "muscle contraction", "the immune response"]
    ],
    sixth: [
      ["quantum tunnelling", "wave interference", "gravitational redshift", "capacitor discharge", "entropy", "electromagnetic induction", "the photoelectric effect", "orbital motion", "nuclear fusion in stars", "Brownian motion", "resonance", "time dilation", "thermal equilibrium", "ideal gas behaviour", "the Doppler effect", "electron diffraction", "polarisation", "chemical equilibrium", "simple harmonic motion", "radioactive decay"],
      ["universal basic income", "the ethics of AI", "restorative justice", "the causes of the Cold War", "media ownership", "electoral reform", "wealth inequality", "the impact of colonialism", "carbon taxation", "judicial independence", "freedom of expression", "urban regeneration", "the reliability of memory", "political satire", "central bank independence", "the role of the narrator", "cultural identity", "globalisation", "historical bias", "intergenerational fairness"],
      ["genetic drift", "gene expression", "synaptic transmission", "oxidative phosphorylation", "enzyme inhibition", "speciation", "genetic linkage", "negative feedback in homeostasis", "DNA replication", "natural selection", "active transport", "protein folding", "epigenetic regulation", "the Calvin cycle", "ecological succession", "meiosis", "cell signalling", "immunological memory", "competitive exclusion", "stabilising selection"]
    ]
  };

  // Use a different context and skill on consecutive maths cards.
  const maths = {
    primary: [
      n => `What is a quarter of ${4*n} apples?`,
      n => `How do I share ${3*n} stickers equally among 3 friends?`,
      n => `I spend ${5*n}p from £1. How much is left?`,
      n => `How many legs do ${n} spiders have altogether?`,
      n => `What is the perimeter of a ${n} cm by 4 cm card?`,
      n => `What time is it ${5*n} minutes after 09:45?`,
      n => `How do I round ${10*n + (n%9) + 1} to the nearest ten?`,
      n => `How many centimetres are in ${n} metres?`,
      n => `How many seats are in ${n} rows of 6?`,
      n => `What comes next in ${n}, ${2*n}, ${3*n} if I keep adding ${n}?`
    ],
    secondary: [
      n => `How do I solve 3x + 7 = ${3*n+7}?`,
      n => `A £${20*n} bike is reduced by 15%. What is the sale price?`,
      n => `How do I factorise x² + ${n+2}x + ${2*n}?`,
      n => `How do I split £${5*n} in the ratio 2 to 3?`,
      n => `What is the gradient from (1, 2) to (4, ${3*n+2})?`,
      n => `How do I find the area of a circle of radius ${n} cm?`,
      n => `What is the mean of 5, 9, ${n} and ${n+2}?`,
      n => `How do I write ${n*10000} in standard form?`,
      n => `A bag has ${n} red and 5 blue balls. What is the probability of picking red at random?`,
      n => `How long is the hypotenuse if the shorter sides are ${3*n} and ${4*n} cm?`
    ],
    sixth: [
      n => `How do I differentiate x² sin(${n}x)?`,
      n => `How do I integrate x exp(${n}x) by parts?`,
      n => `Where are the stationary points of x³ − ${3*n}x?`,
      n => `How do I solve ln(x + ${n}) = 2?`,
      n => `How do I expand (1 + ${n}x)⁵ up to x²?`,
      n => `What is the sum to infinity of ${n} + ${n}/3 + ${n}/9 + …?`,
      n => `How do I solve dy/dx = ${n}y with y(0) = 1?`,
      n => `What is the modulus of ${n} + 4i?`,
      n => `How do I find the tangent to y = x³ at x = ${n}?`,
      n => `How do I find P(X = 2) for X ~ Bin(${n}, 0.3)?`
    ]
  };

  const tasks = {
    primary: [
      ["How would you explain # to a friend?", "What everyday example could help me understand #?", "How could I draw a picture to explain #?", "What is surprising about #?", "Can you explain # with a simple story?", "Can you give me a quiz about #?"],
      ["How could I start a story about #?", "Can you help me write a riddle about #?", "How could I describe # using a simile?", "What might go wrong in a story about #?", "How could I write a funny poem about #?", "How can I end a story about # with a twist?"],
      ["Where does # live and why?", "What does # need to survive?", "How does # grow and change?", "What might harm # in the wild?", "How does # fit into a food chain?", "How is # suited to its home?"]
    ],
    secondary: [
      ["How can I explain # in simple terms?", "What is an everyday example of #?", "How can I use a diagram to explain #?", "What do people often get wrong about #?", "How could I model # in class?", "Can you set me a GCSE question on #?"],
      ["How can I open a debate on #?", "What are two opposing views on #?", "How could I use a rhetorical question in a speech on #?", "What evidence would help an argument about #?", "How can I spot bias in an article about #?", "How can I end a balanced essay on #?"],
      ["What are the key ideas behind #?", "Why is # important in biology?", "How could I draw a diagram of #?", "What factors affect #?", "What common mistake should I avoid when explaining #?", "Can you quiz me on # one step at a time?"]
    ],
    sixth: [
      ["What evidence supports our understanding of #?", "How can I model # mathematically?", "What assumptions simplify a model of #?", "How should I interpret a graph showing #?", "How could I explain # from first principles?", "Can you set an A-level problem on #?"],
      ["How can I frame a thesis on #?", "How could I evaluate sources on #?", "What competing interpretations of # could I compare?", "How can I challenge a claim about #?", "What case study could anchor an essay on #?", "How could I narrow a research question on #?"],
      ["What mechanisms explain #?", "How might I interpret data on #?", "What evidence could test a hypothesis about #?", "What are the limits of a simple model of #?", "How would I distinguish cause and effect in a study of #?", "Can you set a six-mark question on #?"]
    ]
  };

  function shuffled(size) {
    const values = Array.from({length:size}, (_, i) => i);
    for (let i = size - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [values[i], values[j]] = [values[j], values[i]];
    }
    return values;
  }

  // Independently shuffle the tasks for each topic, then interleave topics.
  function deck(count, variants) {
    const order = shuffled(count);
    const choices = order.map(() => shuffled(variants));
    return Array.from({length:count * variants}, (_, i) => {
      const slot = i % count;
      return [order[slot], choices[slot].pop()];
    });
  }

  const memory = {};
  return level => {
    const key = "bett.questions.v1." + level;
    let decks = memory[level];
    try { decks = JSON.parse(localStorage.getItem(key)) || decks; } catch {}
    if (!decks?.[0]?.length) {
      decks = [deck(maths[level].length, 12),
        ...topics[level].map((list, i) => deck(list.length, tasks[level][i].length))];
    }
    const cards = decks.map((pile, i) => {
      const [topic, variant] = pile.pop();
      if (!i) return maths[level][topic](variant + 3);
      return tasks[level][i-1][variant].replace("#", topics[level][i-1][topic]);
    });
    memory[level] = decks;
    try { localStorage.setItem(key, JSON.stringify(decks)); } catch {}
    return cards;
  };
})();
