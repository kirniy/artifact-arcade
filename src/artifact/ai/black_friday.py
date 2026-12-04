"""Black Friday photobooth edit: source identity and venue stay recognizable."""


def build_prompt():
    return """Edit Image 1, the real guest photo, into a stylish BLACK FRIDAY VNVNC party portrait. Preserve the exact number and identities of all visible people, individual facial geometry, skin tone, hair, expressions, poses, hands, clothing and their relative positions. Keep faces large, unobstructed and recognizable. Preserve the real venue behind them: its layout, walls, furniture, lights and visible details. Never substitute a different nightclub, create extra people, or collage separate portraits.
Translate the source photo and scene to premium 2D screenprint illustration with clean expressive contours, flat color fills, restrained halftone texture and subtle lively graphic motion; never 3D, dolls or photoreal cutouts. Use sunshine yellow, warm white and black as the designed palette, with natural skin tones and restrained shadows. Keep faces and most of the background light enough for a monochrome thermal print; no solid black backdrop, muddy gray wash or heavy shadows. Keep the original scene readable.
Image 2 is the official BLACK FRIDAY striped wordmark from the actual venue video: reproduce its spelling, two-line geometry, heavy condensed typography and yellow stripes. Render it yourself as a large, striking integrated 2D sign above or behind the guests, prominent and readable, at least two thirds of the image width, with a clear dark outline. It must not cover faces or displace people. Later images, if any, are closeup identity references of the SAME guests, not additional people.
Add a few energetic flat 2D Black Friday motifs inspired by a club party: graphic yellow ribbons, a percent symbol, playful sale tags without numbers, and perhaps a stylized disco ball. Keep props at the edges, do not obscure people or important details and do not turn the place into a generic shopping mall. No generated dates, times, address, QR code, extra writing, gibberish, large blank bars, pasted overlay or border. One coherent image; extend the real venue as needed for portrait format without inventing body parts or changing the original group."""


async def generate_black_friday(client, reference_photo, extra_reference_images=None, *, square=False):
    if not extra_reference_images:
        raise ValueError("BLACK FRIDAY requires its official wordmark reference")
    return await client.generate_image(
        prompt=build_prompt(), reference_photo=reference_photo,
        photo_mime_type="image/jpeg", aspect_ratio="1:1" if square else "9:16",
        image_size="1K", style="High fidelity 2D yellow white black screenprint, original faces and venue, official BLACK FRIDAY sign",
        extra_reference_images=extra_reference_images,
    )
