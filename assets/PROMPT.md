# Prompt for the final pictures

One picture per animal, the whole figure in one image. `make generate ID=<animal>` sends this prompt
through OpenRouter, with `preview/template.png` as the layout picture and
`assets/style/reference.png` (the chosen lion, lion-3) as the style reference for every animal.

Image models do not follow pixel positions. So the prompt asks for a structure instead: a visible
neck, a plain hip band and legs below it. The import (`make import IMG=... ID=...`) finds the neck
and the hips in the picture, scales head, body and legs into their bands and bends the joins to the
exact seam width.

---

## Prompt (copy from here)

A cute, friendly cartoon **{ANIMAL}** standing upright on two legs like a person, seen straight from
the front, symmetrical, arms hanging relaxed at its sides. Full body, centred, nothing cut off.

**Canvas and background:** square 1024×1024 image. Perfectly flat, solid cyan background
(#00FFFF) everywhere, no gradient, no floor, no shadow, no vignette, no lines.

**Build (very important, the same for every animal):** the figure is stacked like a children's
"heads, bodies and legs" flip book, so that the head of one animal can be put on the body of
another. Three things must be clearly visible:

1. **A neck:** a short, plain, straight-sided neck between the bottom of the head (or mane, chin,
   beak, trunk) and the shoulders, about a third as wide as the head. Nothing hangs down beside or
   over it: no mane, ears, beard, collar or scarf.
2. **A hip band:** below the belly, a plain band of the body's colour, as wide as the hips, before
   the legs split apart, like the waistband of shorts. The arms, wings or flippers are short: the
   hands end at the waist, clearly above this band, with a gap between them and the body.
3. **Legs below it:** the legs start under the hip band and stand on an invisible line at the
   bottom. A tail starts low, from behind one leg below the hip band, and hangs down beside it.

**Hard rule: every body part stays in its own third.** The figure is cut horizontally at the neck
and at the hip band, and each third is swapped with another animal's. Anything that crosses a cut
is chopped off. So:

- **Head third** (top, down to the neck): ears, mane, hair, horns, beard, trunk, beak, long necks.
  None of it may reach down past the neck onto the shoulders or chest.
- **Body third** (neck to hip band): torso, arms, wings, flippers, hands, fingers, claws. The hands
  and fingertips end at the waist, clearly above the hip band; nothing reaches up past the neck or
  down past the hip band.
- **Legs third** (hip band to the feet): legs, feet, toes and the tail. The tail starts below the
  hip band and stays below it; nothing reaches up past the hip band.

At the neck and at the hip band only the neck or the hip band itself crosses the cut line: nothing
else touches those two lines, not even an outline, a tuft or a shadow.

Head, body and legs each take about a third of the figure's height. Keep everything inside a
circle that fills the square (the picture is shown on a round screen); the corners stay empty.

**Style:** exactly the style of the attached reference picture, if there is one. Otherwise: flat vector illustration for a children's game: clean shapes, flat fill colours with at
most one darker shade for simple details, a uniform dark brown outline (#2A1F1A) of 10 px around
the figure and 5 px inside it, big friendly eyes with a white highlight, no texture, no gradients, no
lighting effects, no drop shadow. Bright, saturated but not neon colours, readable on a small 360 px
screen: few, large details rather than many small ones.

**Do not include:** text, letters, logos, frames, ground, grass, props, clothes, accessories,
other animals, a second view, cropping of ears, feet or tail; no mane, hair, ears or beard over
the neck or shoulders; no hands, fingers or wing tips at or below the hip band; no tail at or above
the hip band.

**{ANIMAL} details:** {DETAILS}

---

## The ten ANIMAL blocks

| ANIMAL | DETAILS |
|---|---|
| lion | golden fur, a round fluffy darker-orange mane framing the face that ends at the chin and does not touch the shoulders, so the short neck below it shows; light muzzle with a small dark nose and a friendly smile; light belly; light paws; a thin tail with a dark tuft hanging beside one leg |
| elephant | grey, large pink-lined ears spread wide to the sides, ending above the shoulders and inside the circle, a short trunk curled up to one side, ending above the neck, one small tusk; thick pillar legs with pale toenails; small tail |
| penguin | black back and head, white face patches and white belly, small orange beak; short flippers at the sides of the body, ending above the hip band; short body continues into white lower belly and orange webbed feet |
| giraffe | yellow with brown patches, the long neck belongs to the head and ends in the short plain neck; small ossicones (horns) and ears; thin legs with dark hooves, thin tail with a tuft |
| frog | bright green, wide head with big bulging eyes on top, wide smile, pink cheeks; pale green belly; bent froggy legs with long webbed pale feet |
| owl | brown feathers, ear tufts, big round orange eyes in a pale face disc, small yellow beak; short wings folded at the sides, the tips ending above the hip band; feathered legs with yellow talons |
| crocodile | dark green, long snout pointing to the side with a row of white teeth, eyes on top; pale yellow ridged belly; short bent legs with white claws; long tail sweeping to one side starting below the hip band |
| flamingo | pink feathers; head: round head with big eyes and a curved black-tipped beak on a long S-curved neck that belongs to the head and ends in the short plain neck. Body: a plump pink body with a lighter belly, as wide as the other animals' bodies, ending in the plain hip band. ARMS: the two folded wings are its arms and must look exactly like the arms of the reference lion: each starts at the shoulder right below the neck, hangs straight down close to the side of the body, as long as the reference's arms, and ends with the wing tip pointing down beside the hip band, like a hand. The wings are not spread, not raised and do not stick out sideways or backwards. LEGS: two thin pink legs side by side under the hip band, both standing straight on the ground, knees not bent, with pink webbed feet like the reference's feet. No tail feathers below the hip band |
| bear | brown, round ears, light muzzle with a black nose, light belly; thick legs with light paw pads |
| octopus | purple; head: big round head with large friendly eyes and a few light spots, ending in the short plain neck. Body: a torso of the same shape and width as the other animals' bodies, with a lighter belly and the plain hip band. ARMS: exactly two tentacles are its arms and must look exactly like the arms of the reference lion: each starts at the shoulder right below the neck, hangs straight down close to the side of the body, as long as the reference's arms, and ends beside the hip band in a small curl turned inwards, like a hand. The arm tentacles do not curl upwards, do not spread out sideways and have no extra loops. LEGS: below the hip band, four tentacles in two pairs, each pair shaped like one leg of the reference, standing on the ground, with small curled tips as feet; light suckers only on their inner side. No other tentacles anywhere |

---

## Tips

- **One style:** `assets/style/reference.png` goes with every request (`make generate` does that).
- **Check before importing:** the three structure points decide whether a picture imports cleanly.
  A mane or ears hanging over the neck, hands reaching down to the hip band or a tail starting at
  the hips leave cut marks at the joins: regenerate those. `make import` says where it found the
  neck and the hips; `--neck Y` / `--hip Y` (in the picture's pixels) correct a wrong guess.
- **Import and look:** `make import IMG=... ID=lion` says what it moved, bent or cut off and checks
  the result; then `make preview` shows the new animal whole and mixed with the others.
- **Background artefacts:** some pictures come back with faint straight lines across the cyan.
  The prompt forbids them; pick another picture if they show up anyway.
- **Cyan background:** no animal here is cyan, so it can be removed cleanly. If a model refuses
  flat cyan, ask for a transparent PNG instead.
- **Higher resolution is fine** (2048×2048 etc.): only the proportions matter, the import scales.
