# Strategy — Draw the Cutest Puppy

Pairwise AI judging rewards instant aww at thumbnail size, so the frame is
one huge puppy head with oversized glossy eyes (big highlights, sparkle,
lashes), floppy caramel ears, tiny glossy nose, open smile with tongue, and
strong blush cheeks. A tiny body with paws holding a pink heart adds a
second focal point without competing with the face.

Craft: every shape is a soft-edged signed-distance form (ellipses, capsules,
arcs, a lobe-and-kite heart) with vertical gradients and gentle upper-left
lighting, fur-scalloped head/ear edges, inner-ear colour, ear fur strokes,
and a peach-to-mint gradient background with glow, vignette, hearts,
sparkles and flowers kept to the edges. Originality: caramel patch over one
eye, pink bow on the ear, heart held in the paws. No text.

Implementation is pure Python stdlib with a hand-written PNG encoder
(zlib + struct), 1024×1024, rendered in a few seconds. Iterated visually:
v1 hearts read as blobs and ears hid behind the head, so hearts became a
signed-distance union, ears moved in front of the head sides, the mouth
became an open smile with tongue inside, and soft-shape feathering was
fixed so shadows/blush fade fully instead of banding.
