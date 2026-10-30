"""ZARYA: Slavic folk horror portraits for the photobooth."""

PROMPT = """Edit the real camera photograph in image 1 into a ZARYA Slavic folk-horror portrait. The guests' likeness is the absolute first priority: keep exactly the same posed foreground people, their number, arrangement, pose, gestures, expressions, face shape, eyes, nose, mouth, skin tone, hair, age and ethnicity. They must look immediately like the same real people in the input. Do not replace, beautify, de-age, swap faces, alter facial proportions, skin, eyes or teeth, or turn people into monsters. Preserve the exact original clothing, colors, patterns, accessories and readable text on clothes; do not add or replace their clothes. Ignore background bystanders; add no other people, creatures or faces. Make the supernatural atmosphere in the environment: nighttime taiga, snowy birch forest, tangled roots and dark folklore shapes, restrained blue-green light and wet black textures, with a few red accents. Keep the people visibly lit, detailed and large, with natural skin tones. Sophisticated unsettling adult Slavic folk horror, grounded photographic materials, no cartoons, no generic CGI. Keep faces and clothes unoccluded. Make the scene sufficiently light and legible for a monochrome thermal receipt. One vertical 9:16 portrait. Render the exact ZARYA emblem from image 2 once, large and centered at the top, preserving its lettering, proportions, silver ornament and moss. Keep it clear of the guests. Leave the bottom 13 percent blank and light for a printed footer. No other text, dates, frames, watermarks, or collage."""


async def generate_zarya(client, reference_photo, extra_reference_images, *, square=False):
    if not extra_reference_images:
        raise ValueError("ZARYA requires its original emblem")
    return await client.generate_image(prompt=PROMPT, reference_photo=reference_photo,
        photo_mime_type="image/jpeg", aspect_ratio="1:1" if square else "9:16",
        image_size="1K", extra_reference_images=extra_reference_images)
