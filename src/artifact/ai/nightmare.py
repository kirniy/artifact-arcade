"""NIGHTMARE BEFORE CHRISTMAS (Кошмар перед Рождеством): hybrid AI Tim Burton inner portrait."""


def build_prompt(variation_index=None):
    return (
        "Redraw this nightclub guest photo in the iconic Tim Burton 'The Nightmare Before Christmas' (1993) "
        "tactile stop-motion puppet & gothic storybook illustration style. "
        "CRITICAL IDENTITY RULE: preserve ALL visible people in the exact same positions, poses, hand gestures, "
        "clothing silhouettes, hairstyles, and unmistakable recognizable facial likenesses of each real guest. "
        "Keep their faces clearly recognizable as themselves — subtly stylized with expressive Burtonesque "
        "hand-sculpted stop-motion texture, dramatic moonlit rim-lighting, subtle gothic cheekbones and "
        "charcoal ink cross-hatch shading, NOT generic cartoon dolls or skeletons. "
        "Keep every guest's head and face completely inside the frame with comfortable headroom; never crop out people. "
        "Keep faces bright, well-lit, and high-contrast so they look crisp both in color and on monochrome thermal print. "
        "Transform the dark club background behind them into a whimsical moonlit Halloween Town / Christmas Town "
        "gothic miniature diorama with twisted wrought-iron curls, a glowing pale harvest moon behind a curling Spiral Hill, "
        "swirling snow, and festive crimson-and-bone garlands, keeping the background light-to-mid-tone around the guests "
        "so silhouettes and faces pop cleanly. "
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
            "Identity-first Tim Burton 1993 stop-motion miniature & gothic storybook portrait, "
            "moonlit Halloween Town and Spiral Hill diorama, crisp readable faces"
        ),
        extra_reference_images=extra_reference_images,
    )
