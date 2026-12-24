"""Manual, optional AI copy pass. No Instagram access or queue writes."""
import json
from pathlib import Path
from studio import QUEUE, read_json
from reels import render

def rewrite(row, client):
    response = client.responses.create(
        model="gpt-4.1-mini", store=False,
        instructions=("Rewrite only the four supplied scene captions in conversational "
                      "Roman Hinglish. Preserve facts, order, meaning and diagram context. "
                      "No advice or new claims. Return ONLY a JSON array of 4 strings, "
                      "each at most 56 characters, ASCII only."),
        input=json.dumps(row["scenes"]))
    lines=json.loads(response.output_text)
    if not isinstance(lines,list) or len(lines)!=4 or not all(
        isinstance(s,str) and s.isascii() and s.isprintable() and 0<len(s.strip())<=56 and len(s)<=56 for s in lines):
        raise ValueError("Invalid draft format")
    return dict(row, scenes=[[a[0],s] for a,s in zip(row["scenes"],lines)],
                approved=False,licensed_media=False,video_url="")

if __name__=="__main__":
    from openai import OpenAI
    client=OpenAI(max_retries=0)
    out=Path("previews")
    out.mkdir(exist_ok=True)
    for row in [r for r in read_json(QUEUE) if not r["approved"] and r.get("scenes")][:2]:
        draft=rewrite(row,client)
        base=out/(row["id"]+"-draft")
        base.with_suffix(".json").write_text(json.dumps(draft,indent=2))
        render(draft,base.with_suffix(".mp4"))
