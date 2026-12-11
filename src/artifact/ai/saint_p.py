"""SAINT P Never Sleeps: identity-first 2000s Russian R&B kitsch luxury editorial, exact iced-out emblem."""


def build_prompt(variation_index=None):
    return '''Create one SAINT P Never Sleeps / VNVNC 2000s Russian R&B luxury club photobooth portrait ("TOO GLAM TO GIVE A DAMN").
Image 1 is the actual guests. Image 2 is the EXACT supplied iced-out metallic emblem reading "SAINT P Never Sleeps" with diamond script and sparkles.
Further images are identity crops of the SAME guests, never additional people.
IDENTITY FIRST: preserve ALL people, exact facial features, ethnicity, age,
gender, hair, expression, body build, clothing text letter-for-letter, posture,
spacing and hand gestures. Never replace guests with actors or stock models.
Adults stay adults with natural proportions. No enlarged eyes, thin faces,
beauty-template faces, invented smile, altered nose or changed skin tone.
STYLE: tactile 2000s direct-flash 35mm luxury nightlife editorial photography in the spirit of 2000s Russian R&B / hip-hop kitsch glam. Full natural color with crisp skin texture, rich hot pink / berry-crimson (#FF1F8F, #D6125A), plush pink leopard and classic warm leopard fur accents, champagne rose-gold, liquid mirror chrome chains, and diamond rhinestone glints tucked cleanly at the edges. Keep guests' actual clothing and poses; do not force outfits or alter gender styling. No caricature, plastic dolls, anime, or exaggerated anatomy.
PALETTE RULE: Strictly NO bright yellow accent colors anywhere; keep accents strictly hot pink, berry-crimson, leopard, champagne rose-gold, mirror silver chrome, and clean champagne-ivory/black contrast.
LIGHT: punchy clean direct flash on readable faces, champagne-rose bounce, light-to-mid-light background balance so faces and details stay crisp both in color and on thermal label print. Keep ink-heavy black areas small. No haze or fog over faces.
COMPOSITION: one cohesive portrait, large unobscured guests, no repeated frames, no extra crowd. The supplied iced-out "SAINT P Never Sleeps" emblem (Image 2) is large, intact, clearly readable, centered above guests inside the upper square-safe area. Keep its exact lettering, diamond script, underline, and proportions; do not typeset a replacement.
Reserve the bottom 13% for the application's verified white footer. Do not generate QR codes, captions, quest invitations, dates, timestamps, venue, or website text.
'''


async def generate_saint_p(client, reference_photo, extra_reference_images, *, square=False, variation_index=None):
    if not extra_reference_images:
        raise ValueError('SAINT P requires the approved SAINT P Never Sleeps emblem')
    return await client.generate_image(
        prompt=build_prompt(variation_index),
        reference_photo=reference_photo,
        photo_mime_type='image/jpeg',
        aspect_ratio='1:1' if square else '9:16',
        image_size='1K',
        style='Identity-first 2000s Russian R&B kitsch luxury flash editorial, hot pink, leopard fur, champagne rose-gold and mirror chrome, exact SAINT P Never Sleeps emblem, no yellow accent',
        extra_reference_images=extra_reference_images,
    )
