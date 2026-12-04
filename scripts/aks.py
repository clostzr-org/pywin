from dataclasses import dataclass
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request

_AUTO_INSTALL_ENV = os.environ.get("AUTO_INSTALL_DEPS", "1").strip().lower() not in {
    "0",
    "false",
    "no",
    "off",
}
_AUTO_INSTALL_ENABLED = _AUTO_INSTALL_ENV and "--no-auto-install" not in sys.argv[1:]


def _is_termux() -> bool:
    prefix = os.environ.get("PREFIX", "")
    return bool(os.environ.get("TERMUX_VERSION")) or ("com.termux" in prefix)


def _install_package(package: str) -> bool:
    """Install a Python package via pip, handling Termux / PEP 668 / user-site cases."""
    base_cmd = [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", package]
    attempts: list[list[str]] = [base_cmd]

    if _is_termux():
        attempts = [
            base_cmd + ["--break-system-packages"],
            base_cmd,
            base_cmd + ["--user"],
        ]
    else:
        attempts = [
            base_cmd,
            base_cmd + ["--break-system-packages"],
            base_cmd + ["--user"],
        ]

    for cmd in attempts:
        try:
            proc = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=180,
                check=False,
            )
            if proc.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            continue
    return False


def _ensure_openai_client(auto_install: bool | None = None):
    """Ensure the `openai` package is available and return the `OpenAI` client class."""
    should_install = _AUTO_INSTALL_ENABLED if auto_install is None else auto_install
    try:
        mod = importlib.import_module("openai")
        return getattr(mod, "OpenAI", None)
    except ImportError:
        if not should_install:
            return None
        print("[deps] Installing 'openai' package...", flush=True)
        if _install_package("openai"):
            try:
                mod = importlib.import_module("openai")
                client_cls = getattr(mod, "OpenAI", None)
                if client_cls is not None:
                    print("[deps] Installed 'openai' successfully.", flush=True)
                    return client_cls
            except ImportError:
                pass
        print("[deps] Could not auto-install 'openai'; falling back to urllib.", file=sys.stderr)
        return None


_OpenAIClient = _ensure_openai_client()


class OpenRouterCreditError(RuntimeError):
    """Raised when OpenRouter rejects a request due to insufficient credits or max_tokens."""

    def __init__(
        self,
        message: str,
        affordable_tokens: int | None = None,
        remedy_hint: str | None = None,
        raw_error: dict | None = None,
    ) -> None:
        self.affordable_tokens = affordable_tokens
        self.remedy_hint = remedy_hint
        self.raw_error = raw_error
        super().__init__(message)


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    chat_url: str
    default_model: str
    model_choices: tuple[str, ...]
    supports_key_usage_endpoint: bool
    models_url: str | None = None
    api_host: str | None = None
    dashscope_base_url: str | None = None
    workspace_name: str | None = None
    workspace_id: str | None = None
    key_description: str | None = None


_HUGGINGFACE_CONFIG = ProviderConfig(
    provider="huggingface",
    chat_url="https://router.huggingface.co/v1/chat/completions",
    models_url="https://router.huggingface.co/v1/models",
    default_model="Qwen/Qwen2.5-72B-Instruct",
    model_choices=(
        "Qwen/Qwen2.5-72B-Instruct",
        "meta-llama/Llama-3.3-70B-Instruct",
        "deepseek-ai/DeepSeek-R1",
        "mistralai/Mistral-7B-Instruct-v0.3",
    ),
    supports_key_usage_endpoint=False,
    api_host="router.huggingface.co",
)

_GROQ_CONFIG = ProviderConfig(
    provider="groq",
    chat_url="https://api.groq.com/openai/v1/chat/completions",
    models_url="https://api.groq.com/openai/v1/models",
    default_model="llama-3.3-70b-versatile",
    model_choices=(
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "openai/gpt-oss-20b",
        "qwen/qwen3-32b",
    ),
    supports_key_usage_endpoint=False,
    api_host="api.groq.com",
)

_AIMLAPI_CONFIG = ProviderConfig(
    provider="aimlapi",
    chat_url="https://api.aimlapi.com/v1/chat/completions",
    models_url="https://api.aimlapi.com/v1/models",
    default_model="alibaba/qwen3.7-max",
    model_choices=(
        "alibaba/qwen3.7-max",
        "openai/gpt-4o",
        "anthropic/claude-sonnet-4",
        "deepseek/deepseek-chat",
        "google/gemini-2.5-flash",
    ),
    supports_key_usage_endpoint=False,
    api_host="api.aimlapi.com",
)

_ALIBABA_WS_CONFIG = ProviderConfig(
    provider="aliyun_maas",
    chat_url="https://ws-ty5lknpudaxzn0c1.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1/chat/completions",
    default_model="qwen-plus",
    model_choices=("qwen-plus", "qwen-max", "qwen-turbo", "qwen-long"),
    supports_key_usage_endpoint=False,
    api_host="ws-ty5lknpudaxzn0c1.ap-southeast-1.maas.aliyuncs.com",
    dashscope_base_url="https://ws-ty5lknpudaxzn0c1.ap-southeast-1.maas.aliyuncs.com/api/v1",
    workspace_name="Default Workspace",
    workspace_id="ws-ty5lknpudaxzn0c1",
    key_description="default-workspace-api-key",
)

_GEMINI_CONFIG = ProviderConfig(
    provider="gemini",
    chat_url="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    default_model="gemini-3.5-flash-lite",
    model_choices=(
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.1-pro-preview",
        "gemini-4-carbon",
    ),
    supports_key_usage_endpoint=False,
)

_OPENROUTER_CONFIG = ProviderConfig(
    provider="openrouter",
    chat_url="https://openrouter.ai/api/v1/chat/completions",
    default_model="openai/gpt-4o",
    model_choices=(
        "openai/gpt-4o",
        "openai/gpt-4o-mini",
        "anthropic/claude-sonnet-4",
        "deepseek/deepseek-chat",
        "google/gemini-2.5-flash",
    ),
    supports_key_usage_endpoint=True,
)

_OPENAI_CONFIG = ProviderConfig(
    provider="openai",
    chat_url="https://api.openai.com/v1/chat/completions",
    default_model="gpt-4o",
    model_choices=("gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "o3-mini"),
    supports_key_usage_endpoint=False,
)

_DEEPSEEK_CONFIG = ProviderConfig(
    provider="deepseek",
    chat_url="https://api.deepseek.com/chat/completions",
    default_model="deepseek-chat",
    model_choices=("deepseek-chat", "deepseek-reasoner"),
    supports_key_usage_endpoint=False,
)

_DISCOVERED_KEYS: dict[str, str] = {}
_ACTIVE_KEY_NAME: str | None = None
_SELECTED_MODELS_BY_KEY: dict[str, str] = {}
_DEBUG_STREAM = False

_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def _build_headers(api_key: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": _DEFAULT_USER_AGENT,
    }


def detect_provider(api_key: str, var_name: str = "") -> ProviderConfig:
    """Detect API provider from variable name and/or API key prefix."""
    key = api_key.strip()
    upper_var = var_name.upper()

    if key.startswith("hf_") or any(
        token in upper_var for token in ("HF_TOKEN", "HUGGINGFACE", "HUGGING_FACE", "HF_API")
    ):
        return _HUGGINGFACE_CONFIG

    if key.startswith("gsk_") or "GROQ" in upper_var:
        return _GROQ_CONFIG

    if any(token in upper_var for token in ("AIMLAPI", "AI_ML_API")):
        return _AIMLAPI_CONFIG

    if key.startswith("sk-ws-") or any(
        token in upper_var for token in ("ALIBABA", "ALIYUN", "DASHSCOPE", "MAAS", "WORKSPACE")
    ):
        return _ALIBABA_WS_CONFIG

    if key.startswith("AIza") or any(token in upper_var for token in ("GEMINI", "GOOGLE")):
        return _GEMINI_CONFIG

    if key.startswith("sk-or-") or "OPENROUTER" in upper_var:
        return _OPENROUTER_CONFIG

    if "DEEPSEEK" in upper_var:
        return _DEEPSEEK_CONFIG

    if key.startswith("sk-proj-") or key.startswith("sk-") or "OPENAI" in upper_var:
        return _OPENAI_CONFIG

    return _OPENROUTER_CONFIG


def _find_env_file() -> Path | None:
    """Find .env in the script's directory, parent directory, or Termux prefix."""
    script_dir = Path(__file__).resolve().parent
    candidate_paths = [
        script_dir / ".env",
        script_dir.parent / ".env",
    ]
    prefix = os.environ.get("PREFIX", "").strip()
    if prefix:
        candidate_paths.append(Path(prefix) / ".env")
        candidate_paths.append(Path(prefix) / "etc" / ".env")
    return next((path for path in candidate_paths if path.is_file()), None)


def _is_api_key_var(name: str) -> bool:
    upper = name.upper()
    return any(
        token in upper
        for token in (
            "HF_TOKEN",
            "HF_API_KEY",
            "HUGGINGFACE_API_KEY",
            "HUGGING_FACE_API_KEY",
            "GROQ_API_KEY",
            "AIMLAPI_API_KEY",
            "AI_ML_API_KEY",
            "OPENROUTER_API_KEY",
            "OPENAI_API_KEY",
            "DEEPSEEK_API_KEY",
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
            "ALIBABA_API_KEY",
            "ALIYUN_API_KEY",
            "DASHSCOPE_API_KEY",
            "MAAS_API_KEY",
        )
    )


def _load_parent_env() -> dict[str, str]:
    """Load .env variables into os.environ and return all discovered API keys."""
    env_path = _find_env_file()
    found_keys: dict[str, str] = {}

    if env_path is not None:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            if "=" not in line:
                continue

            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()

            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]

            if key and key not in os.environ:
                os.environ[key] = value

            if (
                key
                and (_is_api_key_var(key) or value.startswith(("hf_", "gsk_", "sk-ws-", "AIza")))
                and value
            ):
                found_keys[key] = value

    for env_key, env_val in os.environ.items():
        if (
            (_is_api_key_var(env_key) or env_val.startswith(("hf_", "gsk_", "sk-ws-", "AIza")))
            and env_val
            and env_key not in found_keys
        ):
            found_keys[env_key] = env_val

    return found_keys


def _mask_key(api_key: str) -> str:
    if len(api_key) <= 10:
        return "*" * len(api_key)
    return f"{api_key[:7]}...{api_key[-4:]}"


def list_groq_models(api_key: str | None = None, timeout: float = 30.0) -> list[str]:
    """Fetch available model IDs from GET https://api.groq.com/openai/v1/models."""
    key = (api_key or os.environ.get("GROQ_API_KEY", "")).strip()
    if not key:
        _, discovered_key, cfg = _get_active_credentials(prompt_user=False)
        if cfg.provider != "groq":
            raise RuntimeError("GROQ_API_KEY is not set and active provider is not groq.")
        key = discovered_key

    request = urllib.request.Request(
        "https://api.groq.com/openai/v1/models",
        headers=_build_headers(key),
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise _format_http_error(exc.code, error_body, provider="groq") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error listing Groq models: {exc.reason}") from exc

    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        return []

    model_ids: list[str] = []
    for item in data:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]:
            model_ids.append(item["id"])
    return model_ids


def list_aimlapi_models(api_key: str | None = None, timeout: float = 30.0) -> list[str]:
    """Fetch available model IDs from GET https://api.aimlapi.com/v1/models."""
    key = (api_key or os.environ.get("AIMLAPI_API_KEY", "")).strip()
    if not key:
        _, discovered_key, cfg = _get_active_credentials(prompt_user=False)
        if cfg.provider != "aimlapi":
            raise RuntimeError("AIMLAPI_API_KEY is not set and active provider is not aimlapi.")
        key = discovered_key

    request = urllib.request.Request(
        "https://api.aimlapi.com/v1/models",
        headers=_build_headers(key),
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise _format_http_error(exc.code, error_body, provider="aimlapi") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error listing AI/ML API models: {exc.reason}") from exc

    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        return []

    model_ids: list[str] = []
    for item in data:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]:
            model_ids.append(item["id"])
    return model_ids


def select_model(
    cfg: ProviderConfig,
    key_name: str | None = None,
    prompt_user: bool = True,
    force_prompt: bool = False,
) -> str:
    """Choose a model compatible with the active key's provider."""
    active_key = key_name or _ACTIVE_KEY_NAME or "default"
    env_model = os.environ.get("MODEL", "").strip()

    if not force_prompt and active_key in _SELECTED_MODELS_BY_KEY:
        return _SELECTED_MODELS_BY_KEY[active_key]

    default_candidate = _SELECTED_MODELS_BY_KEY.get(active_key) or env_model or cfg.default_model
    choices = list(cfg.model_choices)
    if default_candidate not in choices:
        choices.insert(0, default_candidate)

    if not prompt_user:
        _SELECTED_MODELS_BY_KEY[active_key] = default_candidate
        return default_candidate

    default_idx = choices.index(default_candidate) + 1
    print(f"\nAvailable models for [{cfg.provider}] ({active_key}):")
    for idx, model_name in enumerate(choices, start=1):
        marker = " (default)" if idx == default_idx else ""
        print(f"  {idx}. {model_name}{marker}")
    print("  c. Custom model name")

    while True:
        choice = input(
            f"Choose model [1-{len(choices)}/c] (default {default_idx}): "
        ).strip()
        if not choice:
            chosen_model = default_candidate
            break
        if choice.lower() == "c":
            custom_model = input("Enter custom model name: ").strip()
            if custom_model:
                chosen_model = custom_model
                break
            print("Model name cannot be empty.")
            continue
        if choice.isdigit():
            pos = int(choice)
            if 1 <= pos <= len(choices):
                chosen_model = choices[pos - 1]
                break
        elif choice in choices:
            chosen_model = choice
            break
        print(
            f"Invalid selection '{choice}'. Enter 1-{len(choices)}, 'c' for custom, or a model name."
        )

    _SELECTED_MODELS_BY_KEY[active_key] = chosen_model
    print(f"Using model: {chosen_model}")
    return chosen_model


def select_api_key(
    prompt_user: bool = True,
    choose_model: bool = False,
) -> tuple[str, str, ProviderConfig]:
    """Select an available API key and return (var_name, api_key, provider_config)."""
    global _DISCOVERED_KEYS, _ACTIVE_KEY_NAME

    keys = _load_parent_env()
    _DISCOVERED_KEYS = keys

    if not keys:
        raise RuntimeError(
            "No supported API key found in environment or .env (script dir, parent dir, or $PREFIX)"
        )

    if _ACTIVE_KEY_NAME in keys:
        chosen = _ACTIVE_KEY_NAME
        cfg = detect_provider(keys[chosen], chosen)
        if choose_model and prompt_user:
            select_model(cfg, key_name=chosen, prompt_user=True, force_prompt=True)
        else:
            select_model(cfg, key_name=chosen, prompt_user=False, force_prompt=False)
        return chosen, keys[chosen], cfg

    names = list(keys.keys())
    if len(names) == 1 or not prompt_user:
        chosen = names[0]
        _ACTIVE_KEY_NAME = chosen
        cfg = detect_provider(keys[chosen], chosen)
        select_model(cfg, key_name=chosen, prompt_user=choose_model and prompt_user, force_prompt=False)
        return chosen, keys[chosen], cfg

    print("\nAvailable API keys:")
    for idx, name in enumerate(names, start=1):
        cfg = detect_provider(keys[name], name)
        extra = f" | {cfg.workspace_name}" if cfg.workspace_name else ""
        print(f"  {idx}. {name} [{cfg.provider}{extra}] ({_mask_key(keys[name])})")

    while True:
        choice = input(f"Choose API key [1-{len(names)}] (default 1): ").strip()
        if not choice:
            chosen = names[0]
            break
        if choice.isdigit():
            pos = int(choice)
            if 1 <= pos <= len(names):
                chosen = names[pos - 1]
                break
        elif choice in keys:
            chosen = choice
            break
        print(f"Invalid selection '{choice}'. Enter a number from 1 to {len(names)} or a key name.")

    _ACTIVE_KEY_NAME = chosen
    cfg = detect_provider(keys[chosen], chosen)
    print(f"Using API key: {chosen} [{cfg.provider}] ({_mask_key(keys[chosen])})")
    if cfg.workspace_name and cfg.workspace_id:
        print(f"Workspace: {cfg.workspace_name} ({cfg.workspace_id})")
    if choose_model and prompt_user:
        select_model(cfg, key_name=chosen, prompt_user=True, force_prompt=False)
    else:
        select_model(cfg, key_name=chosen, prompt_user=False, force_prompt=False)
    return chosen, keys[chosen], cfg


def _get_active_credentials(prompt_user: bool = False) -> tuple[str, str, ProviderConfig]:
    return select_api_key(prompt_user=prompt_user, choose_model=False)


def _provider_label(provider: str) -> str:
    labels = {
        "huggingface": "Hugging Face",
        "groq": "Groq",
        "aimlapi": "AI/ML API",
        "openrouter": "OpenRouter",
        "openai": "OpenAI",
        "deepseek": "DeepSeek",
        "gemini": "Gemini",
        "aliyun_maas": "Alibaba Cloud MaaS",
    }
    return labels.get(provider, provider.capitalize())


def _format_http_error(status_code: int, error_body: str, provider: str = "openrouter") -> Exception:
    prefix = _provider_label(provider)
    try:
        parsed = json.loads(error_body)
    except json.JSONDecodeError:
        return RuntimeError(f"{prefix} HTTP {status_code}: {error_body}")

    err_obj = parsed.get("error") if isinstance(parsed, dict) else None
    if not isinstance(err_obj, dict):
        return RuntimeError(f"{prefix} HTTP {status_code}: {error_body}")

    message = str(err_obj.get("message") or f"HTTP {status_code} error")
    metadata = err_obj.get("metadata") if isinstance(err_obj.get("metadata"), dict) else {}
    remedy_hint = metadata.get("remedy_hint")

    affordable_tokens: int | None = None
    marker = "can only afford "
    lower_msg = message.lower()
    idx = lower_msg.find(marker)
    if idx != -1:
        after = message[idx + len(marker) :].split()[0].rstrip(".,")
        if after.isdigit():
            affordable_tokens = int(after)

    if provider == "openrouter" and status_code == 402:
        parts = [f"OpenRouter 402 Credit/Token Limit: {message}"]
        if affordable_tokens is not None:
            parts.append(
                f"Tip: Retry with max_tokens={affordable_tokens} (or lower) for this request."
            )
        if isinstance(remedy_hint, str) and remedy_hint:
            parts.append(f"Remedy: {remedy_hint}")
        return OpenRouterCreditError(
            "\n".join(parts),
            affordable_tokens=affordable_tokens,
            remedy_hint=remedy_hint if isinstance(remedy_hint, str) else None,
            raw_error=err_obj,
        )

    return RuntimeError(f"{prefix} HTTP {status_code}: {message}")


def get_key_usage() -> dict[str, object]:
    """Fetch metadata and usage stats for the active OpenRouter API key."""
    _, api_key, cfg = _get_active_credentials(prompt_user=False)
    if not cfg.supports_key_usage_endpoint:
        raise RuntimeError(
            f"Key usage endpoint (/api/v1/key) is not supported for {cfg.provider} keys."
        )

    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/key",
        headers=_build_headers(api_key),
        method="GET",
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise _format_http_error(exc.code, error_body, provider=cfg.provider) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error checking key usage: {exc.reason}") from exc

    if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        return payload["data"]
    if isinstance(payload, dict):
        return payload
    raise RuntimeError("Unexpected response format from /api/v1/key")


def _fmt_usd(value: object) -> str:
    if isinstance(value, (int, float)):
        return f"${value:.6f}".rstrip("0").rstrip(".") if value != 0 else "$0"
    return "unlimited/none" if value is None else str(value)


def print_key_usage(compact: bool = False) -> None:
    """Print formatted current API key usage and limits when supported."""
    key_name, _, cfg = _get_active_credentials(prompt_user=False)
    active_model = _SELECTED_MODELS_BY_KEY.get(key_name, cfg.default_model)
    if not cfg.supports_key_usage_endpoint:
        if not compact:
            print(f"\nKey info [{key_name}]: provider={cfg.provider} | model={active_model}")
            if cfg.workspace_name:
                print(f"  Workspace:     {cfg.workspace_name} ({cfg.workspace_id})")
            if cfg.key_description:
                print(f"  Description:   {cfg.key_description}")
            if cfg.api_host:
                print(f"  API Host:      {cfg.api_host}")
            print("  Usage stats:   not exposed by /api/v1/key for this provider")
        return

    data = get_key_usage()
    label = data.get("label") or data.get("name") or key_name
    usage = data.get("usage")
    usage_daily = data.get("usage_daily")
    usage_weekly = data.get("usage_weekly")
    usage_monthly = data.get("usage_monthly")
    limit = data.get("limit")
    limit_remaining = data.get("limit_remaining")
    limit_reset = data.get("limit_reset")

    if compact:
        print(
            f"[Usage ({key_name} / {label}, model={active_model}): total={_fmt_usd(usage)}, "
            f"today={_fmt_usd(usage_daily)}, "
            f"remaining={_fmt_usd(limit_remaining)}]"
        )
        return

    print(f"\nAPI Key Usage [{key_name}] ({label}) [model={active_model}]:")
    print(f"  Total usage:   {_fmt_usd(usage)}")
    print(f"  Daily usage:   {_fmt_usd(usage_daily)}")
    print(f"  Weekly usage:  {_fmt_usd(usage_weekly)}")
    print(f"  Monthly usage: {_fmt_usd(usage_monthly)}")
    print(f"  Key limit:     {_fmt_usd(limit)}")
    print(f"  Remaining:     {_fmt_usd(limit_remaining)}")
    if limit_reset:
        print(f"  Limit reset:   {limit_reset}")

    free_daily = data.get("free_model_daily_requests")
    if isinstance(free_daily, dict):
        print(
            f"  Free daily reqs: {free_daily.get('used', 0)} used / "
            f"{free_daily.get('remaining', '?')} remaining "
            f"(limit: {free_daily.get('limit', '?')})"
        )


def _resolve_model_for_provider(
    model: str | None,
    cfg: ProviderConfig,
    key_name: str | None = None,
) -> str:
    active_key = key_name or _ACTIVE_KEY_NAME or "default"
    chosen_model = (
        model
        or _SELECTED_MODELS_BY_KEY.get(active_key)
        or os.environ.get("MODEL", "").strip()
        or cfg.default_model
    )
    if cfg.provider in {"huggingface", "groq", "aimlapi"}:
        return chosen_model
    if cfg.provider == "openai" and chosen_model.startswith("openai/"):
        return chosen_model.removeprefix("openai/")
    if cfg.provider == "deepseek" and chosen_model.startswith("deepseek/"):
        return chosen_model.removeprefix("deepseek/")
    if cfg.provider == "gemini" and chosen_model.startswith("models/"):
        return chosen_model.removeprefix("models/")
    if cfg.provider == "gemini" and chosen_model.startswith("google/"):
        return chosen_model.removeprefix("google/")
    if cfg.provider == "aliyun_maas" and chosen_model.startswith("dashscope/"):
        return chosen_model.removeprefix("dashscope/")
    if cfg.provider in {"deepseek", "aliyun_maas", "gemini"} and chosen_model == "openai/gpt-4o":
        return cfg.default_model
    return chosen_model


def _clear_status_line() -> None:
    print("\r\033[K", end="", flush=True)


def _stream_groq_via_openai_sdk(
    api_key: str,
    resolved_model: str,
    messages: list[dict[str, str]],
    max_tokens: int | None,
    timeout: float,
) -> str:
    """Stream Groq completions using the official OpenAI SDK pointed at Groq's base URL."""
    global _OpenAIClient
    if _OpenAIClient is None:
        _OpenAIClient = _ensure_openai_client()
    if _OpenAIClient is None:
        raise RuntimeError("OpenAI SDK unavailable for Groq streaming.")

    client = _OpenAIClient(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
        timeout=timeout,
    )

    kwargs: dict[str, object] = {
        "model": resolved_model,
        "messages": messages,
        "stream": True,
    }
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens

    full_reply: list[str] = []
    saw_first_token = False

    try:
        stream = client.chat.completions.create(**kwargs)
        for chunk in stream:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            token = getattr(delta, "content", None) if delta is not None else None
            if isinstance(token, str) and token:
                if not saw_first_token:
                    _clear_status_line()
                    saw_first_token = True
                print(token, end="", flush=True)
                full_reply.append(token)
            elif _DEBUG_STREAM and delta is not None:
                _clear_status_line()
                print(f"[delta: {delta}]")
    except Exception as exc:
        _clear_status_line()
        status_code = getattr(exc, "status_code", None)
        body = getattr(exc, "body", None)
        if isinstance(status_code, int) and body is not None:
            raw_body = body if isinstance(body, str) else json.dumps(body)
            raise _format_http_error(status_code, raw_body, provider="groq") from exc
        raise RuntimeError(f"Groq request failed: {exc}") from exc

    if not saw_first_token:
        _clear_status_line()
        print(f"(No text content returned by groq model '{resolved_model}')")
        return ""

    print()
    return "".join(full_reply)


def stream_openrouter(
    prompt: str,
    model: str | None = None,
    system_prompt: str | None = None,
    max_tokens: int | None = 1000,
    timeout: float = 60.0,
) -> str:
    key_name, api_key, cfg = _get_active_credentials(prompt_user=False)
    resolved_model = _resolve_model_for_provider(model, cfg, key_name=key_name)

    if max_tokens is not None and max_tokens <= 0:
        raise ValueError("max_tokens must be a positive integer or None")

    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    print(f"[{cfg.provider}:{resolved_model}] waiting for response...", end="", flush=True)

    if cfg.provider == "groq" and _OpenAIClient is not None:
        return _stream_groq_via_openai_sdk(
            api_key=api_key,
            resolved_model=resolved_model,
            messages=messages,
            max_tokens=max_tokens,
            timeout=timeout,
        )

    body: dict[str, object] = {
        "model": resolved_model,
        "stream": True,
        "messages": messages,
    }
    if max_tokens is not None:
        body["max_tokens"] = max_tokens

    payload = json.dumps(body).encode("utf-8")

    request = urllib.request.Request(
        cfg.chat_url,
        data=payload,
        headers=_build_headers(api_key),
        method="POST",
    )

    full_reply: list[str] = []
    started = time.monotonic()
    saw_first_token = False

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            while True:
                if time.monotonic() - started > timeout:
                    _clear_status_line()
                    raise RuntimeError(
                        f"Timed out after {timeout:.0f}s waiting for {cfg.provider} ({resolved_model})"
                    )

                raw_line = response.readline()
                if not raw_line:
                    break

                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                if not line.startswith("data:"):
                    if _DEBUG_STREAM:
                        _clear_status_line()
                        print(f"[raw: {line}]")
                    continue

                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    break

                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    if _DEBUG_STREAM:
                        _clear_status_line()
                        print(f"[non-json chunk: {data_str[:120]}]")
                    continue

                if _DEBUG_STREAM and not saw_first_token:
                    _clear_status_line()
                    print(f"[first chunk keys: {list(chunk.keys())}]")

                choices = chunk.get("choices") or []
                if not choices:
                    continue

                choice0 = choices[0] if isinstance(choices[0], dict) else {}
                delta = choice0.get("delta") if isinstance(choice0.get("delta"), dict) else {}
                token = delta.get("content")
                if isinstance(token, str) and token:
                    if not saw_first_token:
                        _clear_status_line()
                        saw_first_token = True
                    print(token, end="", flush=True)
                    full_reply.append(token)
                elif _DEBUG_STREAM and delta:
                    _clear_status_line()
                    print(f"[delta: {delta}]")
    except urllib.error.HTTPError as exc:
        _clear_status_line()
        error_body = exc.read().decode("utf-8", errors="replace")
        raise _format_http_error(exc.code, error_body, provider=cfg.provider) from exc
    except urllib.error.URLError as exc:
        _clear_status_line()
        raise RuntimeError(f"Network error calling {cfg.provider}: {exc.reason}") from exc
    except TimeoutError as exc:
        _clear_status_line()
        raise RuntimeError(f"Socket timed out calling {cfg.provider} ({resolved_model})") from exc
    except Exception:
        _clear_status_line()
        raise

    if not saw_first_token:
        _clear_status_line()
        print(f"(No text content returned by {cfg.provider} model '{resolved_model}')")
        return ""

    print()
    return "".join(full_reply)


if __name__ == "__main__":
    cli_args = [arg for arg in sys.argv[1:] if arg != "--no-auto-install"]
    try:
        select_api_key(prompt_user=True, choose_model=True)
        print_key_usage(compact=False)
    except RuntimeError as exc:
        print(f"Warning: {exc}", file=sys.stderr)

    initial_prompt = " ".join(cli_args).strip()
    if initial_prompt:
        try:
            stream_openrouter(initial_prompt, max_tokens=1000)
            print_key_usage(compact=True)
        except OpenRouterCreditError as exc:
            print(f"\n{exc}", file=sys.stderr)
        except RuntimeError as exc:
            print(f"\nError: {exc}", file=sys.stderr)

    print(
        "\nInteractive mode started. Commands: '/key' to switch key, "
        "'/model' to switch model, '/usage' for usage, '/debug' toggle stream debug, "
        "or 'exit' / 'quit' (Ctrl+C) to stop."
    )
    while True:
        try:
            user_prompt = input("\n> ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

        if not user_prompt:
            continue
        if user_prompt.lower() in {"exit", "quit"}:
            print("Exiting.")
            break
        if user_prompt.lower() == "/key":
            _ACTIVE_KEY_NAME = None
            try:
                select_api_key(prompt_user=True, choose_model=True)
                print_key_usage(compact=False)
            except RuntimeError as exc:
                print(f"\nError: {exc}", file=sys.stderr)
            continue
        if user_prompt.lower() == "/model":
            try:
                key_name, _, cfg = _get_active_credentials(prompt_user=False)
                select_model(cfg, key_name=key_name, prompt_user=True, force_prompt=True)
            except RuntimeError as exc:
                print(f"\nError: {exc}", file=sys.stderr)
            continue
        if user_prompt.lower() == "/usage":
            try:
                print_key_usage(compact=False)
            except RuntimeError as exc:
                print(f"\nError: {exc}", file=sys.stderr)
            continue
        if user_prompt.lower() == "/debug":
            _DEBUG_STREAM = not _DEBUG_STREAM
            print(f"Stream debug {'enabled' if _DEBUG_STREAM else 'disabled'}.")
            continue

        try:
            stream_openrouter(user_prompt, max_tokens=1000)
            print_key_usage(compact=True)
        except OpenRouterCreditError as exc:
            print(f"\n{exc}", file=sys.stderr)
        except RuntimeError as exc:
            print(f"\nError: {exc}", file=sys.stderr)