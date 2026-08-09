"""
Wraps Groq for: natural chat, tool-calling (function calling), and vision.
Groq's API is OpenAI-compatible, so this reads like standard chat completion code.
"""
import json
from groq import Groq

import config

client = Groq(api_key=config.GROQ_API_KEY)


def chat_with_tools(messages: list, tools: list, tool_executor):
    """
    Runs a chat turn that may involve one or more tool calls.
    messages: list of {"role": ..., "content": ...} in OpenAI format
    tools: list of tool schemas (see bot/tools.py)
    tool_executor: function(name, args_dict) -> string result

    Returns the final assistant text reply.
    """
    response = client.chat.completions.create(
        model=config.CHAT_MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        temperature=0.4,
        max_tokens=800,
    )

    msg = response.choices[0].message

    # If the model wants to call tools, execute them and feed results back
    if msg.tool_calls:
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
        })

        for tool_call in msg.tool_calls:
            fn_name = tool_call.function.name
            try:
                fn_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                fn_args = {}

            result = tool_executor(fn_name, fn_args)

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": str(result),
            })

        # Second pass: let the model turn tool results into a natural reply
        follow_up = client.chat.completions.create(
            model=config.CHAT_MODEL,
            messages=messages,
            temperature=0.4,
            max_tokens=800,
        )
        return follow_up.choices[0].message.content

    return msg.content


def simple_chat(system_prompt: str, user_text: str) -> str:
    """Single-turn helper used for things like onboarding extraction or brief generation."""
    response = client.chat.completions.create(
        model=config.CHAT_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text},
        ],
        temperature=0.3,
        max_tokens=600,
    )
    return response.choices[0].message.content


def describe_image(image_url_or_b64: str, user_question: str) -> str:
    """Uses Groq's vision model to interpret an uploaded image (e.g. a chart screenshot)."""
    response = client.chat.completions.create(
        model=config.VISION_MODEL,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": user_question or "Describe what's relevant here for a finance professional."},
                {"type": "image_url", "image_url": {"url": image_url_or_b64}},
            ],
        }],
        temperature=0.3,
        max_tokens=600,
    )
    return response.choices[0].message.content
