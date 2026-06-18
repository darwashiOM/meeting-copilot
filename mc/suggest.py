"""Fuse project context + meeting transcript + the latest clip into a Claude reply.

The project context lives in a cached system block (stable across the whole call);
the volatile parts (transcript, clip, tone, instruction) live in the user turn so
prompt caching keeps working when tone/instruction change. Thinking is disabled and
the response is streamed for the lowest latency on a short, say-out-loud reply.
"""
from __future__ import annotations

DEFAULT_MODEL = "claude-sonnet-4-6"
DEFAULT_INSTRUCTION = "What should my short response be to this?"
DEFAULT_TONE = "natural, professional, concise"

SYSTEM_TEMPLATE = """You help the user produce a short, natural thing to SAY OUT LOUD in a live meeting.
Output ONLY the words the user would speak — first person, conversational, no preamble,
no markdown, no quotes, no stage directions. 1-3 sentences, ideally under 40 words.
If you lack the information to answer concretely, say so the way a person would out loud
(e.g. "I'm not sure off the top of my head — let me check and follow up.").

You have background knowledge about what the user has been working on:
<project_context>
{project_context}
</project_context>"""


def build_system(project_context: str) -> str:
    return SYSTEM_TEMPLATE.format(project_context=project_context.strip() or "(none)")


def build_user(transcript: str, clip: str, instruction: str, tone: str) -> str:
    return (
        "Meeting so far:\n"
        f"<recent_turns>\n{transcript or '(nothing yet)'}\n</recent_turns>\n\n"
        "Just said (transcribed from the last clip):\n"
        f"<latest_clip>\n{clip.strip()}\n</latest_clip>\n\n"
        f"Tone: {tone}\n"
        f"{instruction}"
    )


def suggest(
    client,
    *,
    project_context: str,
    transcript: str,
    clip: str,
    instruction: str = DEFAULT_INSTRUCTION,
    tone: str = DEFAULT_TONE,
    model: str = DEFAULT_MODEL,
    on_text=None,
) -> str:
    """Return one short reply. `on_text` (optional) receives streamed token chunks."""
    system = [{
        "type": "text",
        "text": build_system(project_context),
        "cache_control": {"type": "ephemeral"},
    }]
    user = build_user(transcript, clip, instruction, tone)

    chunks: list[str] = []
    with client.messages.stream(
        model=model,
        max_tokens=512,
        thinking={"type": "disabled"},
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        for text in stream.text_stream:
            chunks.append(text)
            if on_text:
                on_text(text)
    return "".join(chunks).strip()
