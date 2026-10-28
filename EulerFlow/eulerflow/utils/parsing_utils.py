# SPDX-FileCopyrightText: 2025 MiromindAI

# SPDX-License-Identifier: Apache-2.0

import json
import re

import json5

from eulerflow.logging.task_tracer import get_tracer

logger = get_tracer()

_MCP_LEAK_MARKERS = (
    "<use_mcp",
    "<server_name>",
    "</server_name>",
    "<tool_name>",
    "</tool_name>",
    "<arguments>",
    "</arguments>",
)

_INVOKE_LEAK_PATTERN = re.compile(r"<\s*/?\s*invoke(?=\s|/?>|$)", re.IGNORECASE)
_UNSUPPORTED_INVOKE_OPEN_PATTERN = re.compile(
    r"<\s*invoke(?=\s|/?>|$)(?:[^>]*>|$)", re.IGNORECASE
)
_MCP_TOOL_CALL_PATTERN = re.compile(
    r"<use_mcp_\w*[^>]*?>\s*<server_name[^>]*?>(.*?)</server_name>"
    r"\s*<tool_name[^>]*?>(.*?)</tool_name>\s*<arguments[^>]*?>"
    r"\s*([\s\S]*?)\s*</arguments>\s*</use_mcp_\w*>",
    re.DOTALL | re.IGNORECASE,
)


def looks_like_mcp_tool_call(text: str) -> bool:
    """True if text contains any fragment of the MCP-XML tool-call protocol.

    Deliberately broader than the well-formed parser below: it also catches
    wrapper-tag typos like ``<use_mcp_spreadsheet>`` that
    ``parse_llm_response_for_tool_calls``'s strict regex would miss if only
    checking for the literal ``<use_mcp_tool>`` tag. Used to reject text that
    is supposed to be plain prose (e.g. a forced summary) but is actually a
    disguised or malformed tool-call attempt.
    """
    if not text:
        return False
    lowered = text.lower()
    return any(marker in lowered for marker in _MCP_LEAK_MARKERS) or bool(
        _INVOKE_LEAK_PATTERN.search(text)
    )


def _smart_json_truncate(json_str):
    """
    Intelligently truncate a JSON string at the end of the first complete structure, removing any possible extra characters.
    Supports top-level structures starting with { or [; does not count braces inside strings.
    """
    if not json_str:
        return json_str

    start = 0
    while start < len(json_str) and json_str[start].isspace():
        start += 1
    if start >= len(json_str):
        return json_str

    first_char = json_str[start]
    if first_char not in ("{", "["):
        return json_str

    open_char = "{" if first_char == "{" else "["
    close_char = "}" if first_char == "{" else "]"

    depth = 0
    in_string = False
    escape_next = False

    for i in range(start, len(json_str)):
        ch = json_str[i]
        if escape_next:
            escape_next = False
            continue
        if ch == "\\":
            escape_next = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == open_char:
            depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:
                return json_str[: i + 1]

    return json_str


def _fix_unterminated_string_values(json_str):
    """
    General fix: minimally repair when some string values are missing a closing double quote.
    Only when a pattern like "key": "<value... is detected and there is no unescaped '"' until the end of input,
    add a '"' just before the top-level closing brace/bracket.
    Does not depend on specific key names, tries to be conservative to avoid incorrect changes.
    """
    try:
        pattern = re.compile(r'"(?:[^"\\]|\\.)*"\s*:\s*"', re.DOTALL)
        for m in pattern.finditer(json_str):
            value_start = m.end()

            i = value_start
            escaped = False
            closed = False
            while i < len(json_str):
                ch = json_str[i]
                if escaped:
                    escaped = False
                    i += 1
                    continue
                if ch == "\\":
                    escaped = True
                    i += 1
                    continue
                if ch == '"':
                    j = i + 1
                    while j < len(json_str) and json_str[j].isspace():
                        j += 1

                    if j >= len(json_str) or json_str[j] in (",", "}", "]"):
                        closed = True
                        break

                i += 1

            if not closed:
                end = len(json_str) - 1
                while end >= 0 and json_str[end].isspace():
                    end -= 1

                if end >= 0 and json_str[end] in ("}", "]"):
                    fixed = json_str[:end] + '"' + json_str[end:]

                    open_curly = close_curly = open_square = close_square = 0
                    in_str = False
                    esc = False
                    for ch in fixed:
                        if esc:
                            esc = False
                            continue
                        if ch == "\\":
                            esc = True
                            continue
                        if ch == '"':
                            in_str = not in_str
                            continue
                        if in_str:
                            continue
                        if ch == "{":
                            open_curly += 1
                        elif ch == "}":
                            close_curly += 1
                        elif ch == "[":
                            open_square += 1
                        elif ch == "]":
                            close_square += 1

                    if open_curly > close_curly:
                        fixed += "}" * (open_curly - close_curly)
                    if open_square > close_square:
                        fixed += "]" * (open_square - close_square)

                    return fixed
                else:
                    for k in range(len(json_str) - 1, value_start - 1, -1):
                        if json_str[k] not in (" ", "\t", "\n", "\r"):
                            return json_str[: k + 1] + '"}'
        return json_str
    except Exception:
        return json_str


def _fix_double_brace_wrap(json_str: str) -> str:
    """Fix Gemini's tendency to wrap JSON in {{ }} instead of { }."""
    stripped = json_str.strip()
    if stripped.startswith("{{") and stripped.endswith("}}"):
        return stripped.replace("{{", "{").replace("}}", "}")
    return json_str


def preprocess_json_string(json_str):
    """
    Preprocess JSON string to fix common issues before parsing.

    Applies universal fixes that help with LLM-generated JSON:
    1. Fix double-brace wrapping (Gemini template confusion: {{ }} → { })
    2. Fix unterminated string values (to make JSON structure complete)
    3. Smart truncation to remove extra content after valid JSON

    Args:
        json_str (str): The raw JSON string to preprocess

    Returns:
        str: The preprocessed JSON string
    """
    if not json_str or not isinstance(json_str, str):
        return json_str

    processed = _fix_double_brace_wrap(json_str)

    processed = _fix_unterminated_string_values(processed)

    processed = _smart_json_truncate(processed)

    return processed


def robust_json_loads(json_str, apply_preprocessing=True):
    """
    Robust JSON parsing function with optional preprocessing.

    First applies preprocessing to fix common LLM JSON issues, then tries
    standard json, fallback to json5 if that fails.
    Args:
        json_str (str): The JSON string to parse
        apply_preprocessing (bool): Whether to apply preprocessing fixes. Default True.
    Returns:
        dict: The parsed JSON object
    Raises:
        json.JSONDecodeError: If all parsing attempts fail
    """

    if apply_preprocessing:
        json_str = preprocess_json_string(json_str)

    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        logger.debug(f"Standard JSON parsing failed: {e}")

        if json5 is not None:
            try:
                return json5.loads(json_str)
            except Exception as e2:
                logger.debug(f"JSON5 parsing also failed: {e2}")

        raise e


def escape_string_content(content, key_name=None):
    """
    Smart escaping and fixing: different processing based on key type

    Escaping strategy:
    - Basic escaping: double quotes, newlines and other JSON-required escaping
    - Smart fixing: fix common syntax errors based on key type
      * code_block: null→None, true→True, false→False
      * command: True→true, False→false, None→""
      * others: None→null, True→true, False→false

    Args:
        content (str): The string content to escape
        key_name (str): The key name, used to determine fixing strategy

    Returns:
        str: The escaped and fixed string
    """

    result = []
    i = 0

    while i < len(content):
        char = content[i]

        if char == "\\" and i + 1 < len(content):
            result.append(char)
            result.append(content[i + 1])
            i += 2

        elif char == '"':
            result.append('\\"')
            i += 1

        elif char == "\n":
            result.append("\\n")
            i += 1

        elif char == "\r":
            result.append("\\r")
            i += 1

        else:
            result.append(char)
            i += 1

    content_escaped = "".join(result)

    if key_name == "code_block":
        content_escaped = fix_python_syntax(content_escaped)
    elif key_name == "command":
        content_escaped = fix_shell_syntax(content_escaped)
    else:
        content_escaped = fix_json_syntax(content_escaped)

    return content_escaped


def fix_python_syntax(content):
    """Fix common syntax errors in Python code"""
    import re

    content = re.sub(r"\bnull\b", "None", content)

    content = re.sub(r"\btrue\b", "True", content)

    content = re.sub(r"\bfalse\b", "False", content)

    content = re.sub(r'\bprint\s+"([^"]*)"', r'print("\1")', content)

    return content


def fix_shell_syntax(content):
    """Fix common syntax errors in Shell commands"""
    import re

    content = re.sub(r"\bTrue\b", "true", content)
    content = re.sub(r"\bFalse\b", "false", content)
    content = re.sub(r"\bNone\b", '""', content)

    return content


def fix_json_syntax(content):
    """Fix common errors in JSON strings"""
    import re

    content = re.sub(r"\bNone\b", "null", content)
    content = re.sub(r"\bTrue\b", "true", content)
    content = re.sub(r"\bFalse\b", "false", content)

    return content


def parse_escaped_json_string(raw_str):
    """
    Fix escape issues in JSON strings, supports smart syntax fixing

    Uses 5 progressive parsing strategies:
    1. Direct parsing - return directly if already valid JSON
    2. Line start pattern - use simple line start key pattern for parsing
    3. Negative lookbehind pattern - use complex negative lookbehind to exclude escaped keys
    4. Legacy method - use historically compatible simple string replacement
    5. Conservative fallback - most basic escape fixing

    Args:
        raw_str (str): JSON string that may contain escape issues

    Returns:
        str: Fixed valid JSON string

    Raises:
        json.JSONDecodeError: If all strategies fail to fix into valid JSON
    """
    raw_str = raw_str.strip()

    if _try_direct_parse(raw_str):
        return raw_str

    result = _try_line_start_pattern(raw_str)
    if result:
        return result

    result = _try_negative_lookbehind_pattern(raw_str)
    if result:
        return result

    result = _try_legacy_method(raw_str)
    if result:
        return result

    return _conservative_escape_fallback(raw_str)


def _try_direct_parse(raw_str):
    """Strategy 1: Try direct parsing, no fixing needed if successful"""
    try:
        robust_json_loads(raw_str)
        return True
    except json.JSONDecodeError:
        return False


def _try_line_start_pattern(raw_str):
    """Strategy 2: Use line start pattern for parsing"""
    return _try_parse_with_pattern(raw_str, r'^\s*"([\w\-_]+)"\s*:')


def _try_negative_lookbehind_pattern(raw_str):
    """Strategy 3: Use negative lookbehind pattern for parsing"""
    return _try_parse_with_pattern(raw_str, r'(?<!\\)"([\w\-_]+)"\s*:')


def _try_legacy_method(raw_str):
    """Strategy 4: Try legacy simple method"""
    try:
        corrected_json = _legacy_escape_method(raw_str)
        robust_json_loads(corrected_json)
        return corrected_json
    except (json.JSONDecodeError, Exception):
        return None


def _try_parse_with_pattern(raw_str, pattern):
    """General key pattern-based parsing method"""
    import re

    try:
        flags = re.MULTILINE if pattern.startswith(r"^\s*") else 0
        key_matches = list(re.finditer(pattern, raw_str, flags))
        if not key_matches:
            return None

        result = []
        last_end = 0

        for i, key_match in enumerate(key_matches):
            key_name = key_match.group(1)
            key_end = key_match.end()

            result.append(raw_str[last_end:key_end])

            value_start_pos = key_end
            while value_start_pos < len(raw_str) and raw_str[value_start_pos] in " \t":
                value_start_pos += 1

            if value_start_pos >= len(raw_str) or raw_str[value_start_pos] != '"':
                last_end = key_end
                continue

            value_content_start = value_start_pos + 1

            if i < len(key_matches) - 1:
                search_limit = key_matches[i + 1].start()
            else:
                search_limit = len(raw_str)

            value_end_pos = _find_value_end_position(
                raw_str, value_content_start, search_limit
            )
            if value_end_pos is None:
                last_end = key_end
                continue

            value_content = raw_str[value_content_start:value_end_pos]
            escaped_value = escape_string_content(value_content, key_name)

            result.append(' "')
            result.append(escaped_value)
            result.append('"')

            last_end = value_end_pos + 1

        result.append(raw_str[last_end:])
        corrected_json = "".join(result)

        robust_json_loads(corrected_json)
        return corrected_json

    except (json.JSONDecodeError, re.error, Exception):
        return None


def _find_value_end_position(raw_str, start_pos, search_limit):
    """Find the end position of value"""
    for pos in range(search_limit - 1, start_pos, -1):
        if raw_str[pos] == '"':
            after_quote = raw_str[pos + 1 : search_limit].strip()
            if (
                after_quote.startswith(",")
                or after_quote.startswith("}")
                or after_quote == ""
            ):
                return pos
    return None


def _legacy_escape_method(raw_str):
    """
    Legacy simple escape method: mainly handles special cases of code_block field
    """

    raw_str = raw_str.strip()

    if '"code_block": "' in raw_str:
        parts = raw_str.split('"code_block": "', 1)
        if len(parts) != 2:
            raise ValueError("Unable to correctly split code_block field")

        first_part = parts[0].replace("\\n", "\n")

        second_part = parts[1]

        if second_part.endswith("\n}"):
            code_content = second_part[:-2]
        elif second_part.endswith('"\\n}'):
            code_content = second_part[:-4]
        else:
            last_quote = second_part.rfind('"')
            if last_quote == -1:
                raise ValueError("Unable to find end position of code content")
            code_content = second_part[:last_quote]

        code_content_escaped = (
            code_content.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        )

        corrected_json = first_part + '"code_block": "' + code_content_escaped + '"\n}'

    else:
        corrected_json = raw_str.replace("\\n", "\n").replace("\\\\", "\\")

    return corrected_json


def _escape_for_json(value: str) -> str:
    fixed = re.sub(r'(?<!\\)\\(?!["]|u[0-9a-fA-F]{4})', r"\\\\", value)

    fixed = fixed.replace("\r\n", "\\r\\n").replace("\n", "\\n").replace("\r", "\\r")

    return fixed


def _conservative_escape_fallback(raw_str):
    """
    Conservative fallback strategy: only fix the most obvious issues
    """
    import re

    def fix_newlines(match):
        key = match.group(1)
        value = match.group(2)

        fixed_value = _escape_for_json(value)
        return f'"{key}": "{fixed_value}"'

    pattern = r'"([^"]+)":\s*"([^"]*)"'

    try:
        return re.sub(pattern, fix_newlines, raw_str)
    except re.error:
        return raw_str


def _redacted_bad_tool_call(
    error_code: str,
    server_name: str | None = None,
    tool_name: str | None = None,
    call_id=None,
) -> dict:
    """Return non-sensitive metadata for a rejected tool call."""
    return {
        "error_code": error_code,
        "server_name": server_name,
        "tool_name": tool_name,
        "id": call_id,
    }


def _repair_native_arguments(arguments_str: str) -> str:
    """Apply the legacy, conservative native-call JSON normalizations."""
    return (
        arguments_str.replace("'", '"')
        .replace("None", "null")
        .replace("True", "true")
        .replace("False", "false")
    )


def _parse_tool_arguments(arguments_value, repair) -> tuple[dict | None, str | None]:
    """Parse tool arguments twice and fail closed without retaining their value."""
    if isinstance(arguments_value, dict):
        return arguments_value, None
    if not isinstance(arguments_value, str):
        return None, "ARGUMENTS_JSON_INVALID"

    try:
        arguments = robust_json_loads(arguments_value)
    except (json.JSONDecodeError, TypeError, ValueError):
        try:
            arguments = robust_json_loads(repair(arguments_value))
        except (json.JSONDecodeError, TypeError, ValueError):
            return None, "ARGUMENTS_JSON_INVALID"

    if not isinstance(arguments, dict):
        return None, "ARGUMENTS_NOT_OBJECT"
    return arguments, None


def parse_llm_response_for_tool_calls(llm_response_content_text):
    """
    Parse tool_calls or <use_mcp_tool> tags from LLM response text.
    Returns a list containing tool call information.
    """

    if isinstance(llm_response_content_text, dict):
        tool_calls = []
        bad_tool_calls = []
        for item in llm_response_content_text.get("output", []):
            if item.get("type") == "function_call":
                server_name, tool_name = item.get("name").rsplit("-", maxsplit=1)
                arguments_str = item.get("arguments")
                arguments, error_code = _parse_tool_arguments(
                    arguments_str, _repair_native_arguments
                )
                if error_code:
                    bad_tool_calls.append(
                        _redacted_bad_tool_call(
                            error_code,
                            server_name,
                            tool_name,
                            item.get("call_id"),
                        )
                    )
                    continue
                tool_calls.append(
                    dict(
                        server_name=server_name,
                        tool_name=tool_name,
                        arguments=arguments,
                        id=item.get("call_id"),
                    )
                )
        return tool_calls, bad_tool_calls

    if isinstance(llm_response_content_text, list):
        tool_calls = []
        bad_tool_calls = []
        for tool_call in llm_response_content_text:
            server_name, tool_name = tool_call.function.name.rsplit("-", maxsplit=1)
            arguments_str = tool_call.function.arguments

            arguments, error_code = _parse_tool_arguments(
                arguments_str, _repair_native_arguments
            )
            if error_code:
                bad_tool_calls.append(
                    _redacted_bad_tool_call(
                        error_code,
                        server_name,
                        tool_name,
                        tool_call.id,
                    )
                )
                continue

            tool_calls.append(
                dict(
                    server_name=server_name,
                    tool_name=tool_name,
                    arguments=arguments,
                    id=tool_call.id,
                )
            )
        return tool_calls, bad_tool_calls

    tool_calls = []
    bad_tool_calls = []

    llm_response_content_text = re.sub(
        r"(<server_name[^>]*?>(?:(?!</server_name>|</tool_name>).)*?)</tool_name>(\s*<tool_name[^>]*?>)",
        r"\1</server_name>\2",
        llm_response_content_text,
        flags=re.DOTALL | re.IGNORECASE,
    )

    llm_response_content_text = re.sub(
        r"<tool_call>\s*(use_mcp_\w*)>",
        r"<\1>",
        llm_response_content_text,
        flags=re.IGNORECASE,
    )

    tool_call_patterns = _MCP_TOOL_CALL_PATTERN.findall(llm_response_content_text)

    non_mcp_text = _MCP_TOOL_CALL_PATTERN.sub("", llm_response_content_text)
    bad_tool_calls.extend(
        _redacted_bad_tool_call("UNSUPPORTED_TOOL_PROTOCOL")
        for _ in _UNSUPPORTED_INVOKE_OPEN_PATTERN.finditer(non_mcp_text)
    )

    incomplete_patterns = [
        r"<use_mcp_tool[^>]*?>(?:(?!</use_mcp_tool>).)*?(?:</use_mcp_tool>|$)",
        r"<server_name[^>]*?>(?:(?!</server_name>).)*?(?:</server_name>|$)",
        r"<tool_name[^>]*?>(?:(?!</tool_name>).)*?(?:</tool_name>|$)",
        r"<arguments[^>]*?>(?:(?!</arguments>).)*?(?:</arguments>|$)",
    ]

    for pattern in incomplete_patterns:
        matches = re.findall(
            pattern, llm_response_content_text, re.DOTALL | re.IGNORECASE
        )
        for match in matches:
            if pattern.endswith("</server_name>|$)") and not re.search(
                r"</server_name>\s*$", match, re.IGNORECASE
            ):
                bad_tool_calls.append(
                    _redacted_bad_tool_call("UNCLOSED_SERVER_NAME_TAG")
                )
            elif pattern.endswith("</tool_name>|$)") and not re.search(
                r"</tool_name>\s*$", match, re.IGNORECASE
            ):
                bad_tool_calls.append(_redacted_bad_tool_call("UNCLOSED_TOOL_NAME_TAG"))
            elif pattern.endswith("</arguments>|$)") and not re.search(
                r"</arguments>\s*$", match, re.IGNORECASE
            ):
                bad_tool_calls.append(_redacted_bad_tool_call("UNCLOSED_ARGUMENTS_TAG"))
            elif pattern.endswith("</use_mcp_tool>|$)") and not re.search(
                r"</use_mcp_tool>\s*$", match, re.IGNORECASE
            ):
                bad_tool_calls.append(
                    _redacted_bad_tool_call("UNCLOSED_USE_MCP_TOOL_TAG")
                )

    if bad_tool_calls:
        logger.debug(f"Warning: Found {len(bad_tool_calls)} invalid tool calls")
        for bad_call in bad_tool_calls:
            logger.debug(f"Invalid tool call: {bad_call['error_code']}")

    for match in tool_call_patterns:
        server_name = match[0].strip()
        tool_name = match[1].strip()
        arguments_str = match[2].strip()

        arguments, error_code = _parse_tool_arguments(
            arguments_str, parse_escaped_json_string
        )
        if error_code:
            bad_tool_calls.append(
                _redacted_bad_tool_call(error_code, server_name, tool_name, None)
            )
            continue

        tool_calls.append(
            {
                "server_name": server_name,
                "tool_name": tool_name,
                "arguments": arguments,
                "id": None,
            }
        )

    for item in bad_tool_calls:
        if item["error_code"] == "UNCLOSED_ARGUMENTS_TAG":
            content = llm_response_content_text
            if content.find("<arguments>") != -1 and content.find("</arguments>") == -1:
                args_start = content.find("<arguments>") + len("<arguments>")

                next_tag = content.find("</", args_start)
                if next_tag != -1:
                    fixed_content = (
                        content[:next_tag] + "</arguments>" + content[next_tag:]
                    )
                else:
                    fixed_content = content + "</arguments>"

                logger.info(
                    "Attempting to fix tool call with missing </arguments>, re-parsing..."
                )

                return parse_llm_response_for_tool_calls(fixed_content)

    return tool_calls, bad_tool_calls
