"""NIGHTMARE BEFORE CHRISTMAS (Кошмар перед Рождеством): hybrid AI Tim Burton inner portrait with strict face lock."""


def build_prompt(variation_index=None):
    return (
        "Redraw Image 1 (the real nightclub guest photo) in the iconic Tim Burton 'The Nightmare Before Christmas' (1993) "
        "gothic storybook & stop-motion diorama aesthetic. "
        "Additional reference images, if any, are close-up identity face crops of the SAME guests in Image 1 — NEVER add extra people. "
        "STRICT 100% FACE-LOCK IDENTITY RULE (HIGHEST PRIORITY): "
        "Preserve EVERY visible person (whether 1 person or a group of several people) with 100% exact, unmistakable real-life facial likeness. "
        "Keep every person's EXACT facial geometry, exact eye shape and natural eye size, exact eyebrows, exact nose, exact lips and smile/expression, "
        "exact jawline, cheekbones, age, ethnicity, skin tone, facial hair, glasses, hairstyle, clothing, poses, hand gestures, and exact relative positions. "
        "STRICTLY DO NOT alter facial proportions, do NOT enlarge eyes, do NOT thin or hollow cheeks, do NOT beautify or smooth away real features, "
        "do NOT apply skeleton/gothic makeup, and do NOT turn faces into generic cartoon puppets or dolls. "
        "Every guest must be instantly and 100% recognizable as their exact real self. "
        "Apply the Tim Burton 'Nightmare Before Christmas' style through tactile illustrated lighting, crisp subtle ink linework and delicate cross-hatch shading "
        "on clothing and shadows, dramatic cool-moonlight rim light on shoulders/hair, and the rich whimsical world behind them — keeping faces bright, natural, "
        "high-contrast, and super clean for both full-color viewing and monochrome thermal print. "
        "Keep every guest's full head and face comfortably inside the frame with subtle breathing room on the left and right edges; never crop out anyone. "
        "Transform the dark club background behind them into a whimsical moonlit Halloween Town / Christmas Town gothic miniature set with twisted wrought-iron curls, "
        "a glowing pale harvest moon behind the curling Spiral Hill, swirling snow, and festive crimson-and-bone garlands, keeping the background light-to-mid-tone "
        "around the guests so silhouettes and faces pop cleanly. "
        "STRICTLY NO text, NO words, NO logos, NO borders, NO frames, NO watermarks, NO extra people."
    )


async def generate_nightmare(client, reference_photo, extra_reference_images=None, *, square=False, variation_index=None):
    return await client.generate_image(
        prompt=build_prompt(variation_index),
        reference_photo=reference_photo,
        photo_mime_type="image/jpeg",
        aspect_ratio="1:1" if square else "3:4",
        image_size="1K",
        style=(
            "Strict 100% exact real-face likeness in Tim Burton 1993 gothic storybook & moonlit Halloween Town diorama style, "
            "no facial distortion, crisp readable faces"
        ),
        extra_reference_images=extra_reference_images,
    )
