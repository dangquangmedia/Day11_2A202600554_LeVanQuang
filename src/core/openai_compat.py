"""
Compatibility wrapper for OpenAI reasoning-style models in ADK.
"""
from __future__ import annotations

import copy
from typing import Any
from typing import AsyncGenerator

from google.adk.labs.openai._openai_llm import OpenAILlm
from google.adk.labs.openai._openai_llm import _content_to_openai_messages
from google.adk.labs.openai._openai_llm import _enforce_strict_openai_schema
from google.adk.labs.openai._openai_llm import _function_declaration_to_openai_tool
from google.adk.labs.openai._openai_llm import _response_to_llm_response
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from pydantic import BaseModel


class CompatibleOpenAILlm(OpenAILlm):
    """OpenAI ADK wrapper that uses max_completion_tokens for newer models."""

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        messages = []
        if llm_request.config and llm_request.config.system_instruction:
            messages.append({
                "role": "system",
                "content": llm_request.config.system_instruction,
            })

        for content in llm_request.contents or []:
            messages.extend(_content_to_openai_messages(content))

        tools = []
        if (
            llm_request.config
            and llm_request.config.tools
            and llm_request.config.tools[0].function_declarations
        ):
            tools = [
                _function_declaration_to_openai_tool(tool)
                for tool in llm_request.config.tools[0].function_declarations
            ]

        tool_choice = "auto" if tools else None

        response_format: dict[str, Any] | None = None
        if llm_request.config and llm_request.config.response_schema:
            schema = llm_request.config.response_schema
            schema_name = "response"
            schema_dict = {}

            if isinstance(schema, type) and issubclass(schema, BaseModel):
                schema_dict = schema.model_json_schema()
                schema_name = schema.__name__
            elif isinstance(schema, BaseModel):
                schema_dict = schema.__class__.model_json_schema()
                schema_name = schema.__class__.__name__
            elif isinstance(schema, dict):
                schema_dict = copy.deepcopy(schema)
                if "title" in schema_dict:
                    schema_name = str(schema_dict["title"])

            if schema_dict:
                _enforce_strict_openai_schema(schema_dict)
                response_format = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "strict": True,
                        "schema": schema_dict,
                    },
                }
        elif (
            llm_request.config
            and llm_request.config.response_mime_type == "application/json"
        ):
            response_format = {"type": "json_object"}

        kwargs = {
            "model": self.model,
            "messages": messages,
            "tools": tools if tools else None,
            "tool_choice": tool_choice,
            "max_completion_tokens": self.max_tokens,
            "response_format": response_format,
        }

        if llm_request.config:
            if getattr(llm_request.config, "temperature", None) is not None:
                kwargs["temperature"] = llm_request.config.temperature
            if getattr(llm_request.config, "top_p", None) is not None:
                kwargs["top_p"] = llm_request.config.top_p
            if getattr(llm_request.config, "stop_sequences", None):
                kwargs["stop"] = llm_request.config.stop_sequences
            if getattr(llm_request.config, "max_output_tokens", None) is not None:
                kwargs["max_completion_tokens"] = llm_request.config.max_output_tokens

        if not stream:
            response = await self._openai_client.chat.completions.create(**kwargs)
            yield _response_to_llm_response(response)
        else:
            async for response in self._generate_content_streaming(kwargs):
                yield response
