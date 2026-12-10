"""Free neural voice for explainer videos: Microsoft Edge read-aloud voices through edge-tts, with word timings.

Run through uv so the factory itself stays stdlib-only (explainer.py does this; the script text goes to Microsoft's speech service):
  uv run --no-project --with edge-tts==7.3.1 python factory/explainer_tts.py <request.json> <out_dir>
request: {"voice": "en-US-AndrewNeural", "rate": "-6%", "lines": [{"i": 0, "text": "..."}]}
-> <out_dir>/<i:02d>.mp3 and <i:02d>.json ([{"t": start s, "d": duration s, "w": word}]); last stdout line is a JSON summary.
"""
import asyncio
import json
import sys
from pathlib import Path

import edge_tts


async def one(line, voice, rate, out):
    com = edge_tts.Communicate(line['text'], voice, rate=rate, boundary='WordBoundary')
    audio, words = bytearray(), []
    async for chunk in com.stream():
        if chunk['type'] == 'audio':
            audio.extend(chunk['data'])
        elif chunk['type'] == 'WordBoundary':
            words.append({'t': chunk['offset'] / 1e7, 'd': chunk['duration'] / 1e7, 'w': chunk['text']})
    (out / f"{line['i']:02d}.mp3").write_bytes(bytes(audio))
    (out / f"{line['i']:02d}.json").write_text(json.dumps(words, ensure_ascii=False), encoding='utf-8')
    return {'i': line['i'], 'bytes': len(audio), 'words': len(words)}


async def main(request, out):
    req = json.loads(Path(request).read_text(encoding='utf-8'))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    done = [await one(line, req['voice'], req['rate'], out) for line in req['lines']]
    print(json.dumps({'voice': req['voice'], 'rate': req['rate'], 'lines': done}))


if __name__ == '__main__':
    asyncio.run(main(sys.argv[1], sys.argv[2]))
