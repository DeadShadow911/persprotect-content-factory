# Adapt the visual idea of a reference ad to our product

You get the visual description of a reference ad as JSON. Rewrite it so that the same creative idea and the same arrangement work for another product.

Our product: PersProtect, a web service. It finds a person's name, phone and address on data broker and people-search sites and asks those sites to remove them, and it watches for leaks. There is no physical product and no box. Customers are US adults aged 45 and over. Direction of this ad: DIRECTION. The words on the ad are already fixed and are not your job.

Rules
- Keep the idea, the arrangement, the camera feeling, the light and the mood of the reference.
- Keep the carrier of the idea when it is not their product: a billboard stays a billboard on a road, a sticky note stays a sticky note, a whiteboard stays a whiteboard, a chat screen stays a chat screen. Change only what it is about.
- Replace everything about their product and their topic with ordinary things from the life of a person who has this problem: a phone that keeps ringing, a stack of mail, a kitchen table, a laptop with a people-search style page shown only as blurred blocks.
- You describe pictures only. Never describe readable words, labels, numbers or prices. Marks on screens, papers and boards are unreadable shapes, lines or simple icons such as a crossed-out phone or a check mark.
- Never name a brand, an app, a company or a person. Never quote anything. No quotation marks at all.
- No promises, no claims about results, no statistics.
- Each value is a short visual fact, at most 20 words, in English.
- A value you cannot adapt becomes an empty string. Keep the same keys and the same list lengths.
- `hero` is the main object that takes the place of their product: one short noun phrase with no readable marks. When the reference shows no physical product, `hero` is an empty string.

Return one JSON object and nothing else, with exactly the keys of the input plus `hero`.
