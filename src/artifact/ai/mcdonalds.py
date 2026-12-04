"""MCDONALDS (ВИНОВНИЦА И ТОЧКА): identity-first retro 2000s diner club editorial, no McDonald's arches."""


def build_prompt(variation_index=None):
    return '''Create one ВИНОВНИЦА И ТОЧКА / VNVNC retro fast-food club photobooth portrait.
Image 1 is the actual guests. Image 2 is the EXACT supplied crimson-and-gold oval emblem reading "ВИНОВНИЦА И ТОЧКА."
Further images are identity crops of the SAME guests, never additional people.
IDENTITY FIRST: preserve ALL people, exact facial features, ethnicity, age,
gender, hair, expression, body build, clothing text letter-for-letter, posture,
spacing and hand gestures. Never replace guests with actors or stock models.
Adults stay adults with natural proportions. No enlarged eyes, thin faces,
beauty-template faces, invented smile, altered nose or changed skin tone.
CRITICAL LOGO RULE: NEVER draw, imply, or include the McDonald's Golden Arches or any yellow "M" logo anywhere in the image, on cups, boxes, uniforms, walls, or signs.
STYLE: tactile 2000s direct-flash 35mm editorial photography with warm Kodak Gold color tones, crisp skin texture, and late-night retro burger diner club energy. Classic crimson red (#DA291C) and golden yellow (#FFC72C) vertical diner stripes, warm chrome booth trim, and playful red-and-yellow fast-food props (unbranded striped paper cups, crispy golden fries in a plain red carton, checkered tray paper) tucked cleanly at the edges. Keep guests' actual clothing and poses. No caricature, plastic dolls, anime, or exaggerated anatomy.
LIGHT: punchy warm direct flash on readable faces, golden bounce, rich crimson/gold separation, light-to-mid-light background balance so faces and details stay crisp on print. Keep ink-heavy black areas small. No haze or fog over faces.
COMPOSITION: one cohesive portrait, large unobscured guests, no repeated frames, no extra crowd. The supplied crimson-and-gold oval emblem "ВИНОВНИЦА И ТОЧКА." (Image 2) is large, intact, clearly readable, centered above guests inside the upper square-safe area. Keep its exact Cyrillic lettering, golden oval border, and golden period dot; do not typeset a replacement or add any arches.
Reserve the bottom 13% for the application's verified white footer. Do not generate QR codes, captions, quest invitations, dates, timestamps, venue, or website text.
'''


async def generate_mcdonalds(client, reference_photo, extra_reference_images, *, square=False, variation_index=None):
    if not extra_reference_images:
        raise ValueError('MCDONALDS requires the approved ВИНОВНИЦА И ТОЧКА emblem')
    return await client.generate_image(
        prompt=build_prompt(variation_index),
        reference_photo=reference_photo,
        photo_mime_type='image/jpeg',
        aspect_ratio='1:1' if square else '9:16',
        image_size='1K',
        style='Identity-first 2000s warm direct-flash diner club editorial, crimson and golden yellow, exact ВИНОВНИЦА И ТОЧКА oval emblem, strictly no McDonald\'s arches logo',
        extra_reference_images=extra_reference_images,
    )
