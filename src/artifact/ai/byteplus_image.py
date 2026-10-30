"""Bounded Seedream Flash image generation. No Gemini fallback or paid retries."""
import base64
import io
import logging
import os
import asyncio
from urllib.parse import urlsplit

import requests
from PIL import Image, ImageOps

logger=logging.getLogger(__name__)
MODEL='dola-seedream-5-0-flash-260915'
ENDPOINT='https://ark.ap-southeast.bytepluses.com/api/v3/images/generations'


async def generate_image(prompt, reference_photo=None, photo_mime_type='image/jpeg',
                         aspect_ratio='1:1', image_size='1K', style=None,
                         extra_reference_images=None):
    key=os.getenv('BYTEPLUS_MODELARK_API_KEY','').strip()
    if not key:
        logger.error('BytePlus image key missing; refusing alternate paid providers')
        return None
    refs=[]
    if reference_photo:
        refs.append((reference_photo,photo_mime_type))
    refs.extend(extra_reference_images or [])
    if len(refs)>10:
        logger.error('BytePlus image request exceeds ten references')
        return None
    sizes={'1:1':'1024x1024','9:16':'864x1536','16:9':'1536x864','3:4':'960x1280'}
    if aspect_ratio not in sizes:
        logger.error('Unsupported BytePlus image aspect ratio')
        return None
    payload={'model':MODEL,'prompt':prompt,'size':sizes[aspect_ratio],
             'output_format':'png','response_format':'url','watermark':False}
    if refs:
        payload['image']=[]
        for index,(raw,mime) in enumerate(refs):
            # Match the successful trials: bounded references avoid multi-MB PNG
            # uploads stalling the club uplink. No cropping or face alteration.
            with Image.open(io.BytesIO(raw)) as source:
                image=ImageOps.exif_transpose(source).convert('RGB')
                limit=1536 if index==0 else 1024
                image.thumbnail((limit,limit),Image.Resampling.LANCZOS)
                encoded=io.BytesIO();image.save(encoded,format='JPEG',quality=92)
            payload['image'].append('data:image/jpeg;base64,'+base64.b64encode(encoded.getvalue()).decode('ascii'))
    def fetch():
        with requests.Session() as session:
            session.trust_env = False
            # A generation is submitted once. A failed response may still be billable.
            response = session.post(ENDPOINT, headers={'Authorization':'Bearer '+key},
                                    json=payload, timeout=(10,75))
            if response.status_code != 200:
                logger.error('BytePlus image HTTP %s; no automatic retry/fallback',response.status_code)
                return None
            items=response.json().get('data',[])
            if len(items)!=1 or not isinstance(items[0].get('url'),str):
                logger.error('BytePlus did not return one image URL; no regeneration')
                return None
            url=items[0]['url']; parsed=urlsplit(url)
            if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
                logger.error('BytePlus returned an invalid image URL')
                return None
            for attempt in range(3):
                try:
                    # GET retries retrieve the same output; no new generation.
                    with session.get(url, timeout=(10,25), stream=True) as result:
                        result.raise_for_status()
                        parts=[]; length=0
                        for chunk in result.iter_content(65536):
                            length += len(chunk)
                            if length > 25*1024*1024:
                                raise ValueError('Generated image too large')
                            parts.append(chunk)
                        raw=b''.join(parts)
                    with Image.open(io.BytesIO(raw)) as image:
                        image.verify()
                    return raw
                except requests.RequestException as exc:
                    logger.warning('BytePlus image download failed (%s), attempt %s/3',type(exc).__name__,attempt+1)
                    if attempt == 2:
                        return None
                    import time
                    time.sleep(0.5 * (attempt + 1))
    try:
        return await asyncio.to_thread(fetch)
    except Exception as exc:
        # Do not log request bodies, image data, credentials or signed URLs.
        logger.error('BytePlus image failed (%s); no retry/fallback',type(exc).__name__)
        return None
