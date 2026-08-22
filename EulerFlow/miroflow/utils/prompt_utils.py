from pathlib import Path

import yaml
from jinja2 import Environment, StrictUndefined


class PromptManager:
    def __init__(
        self, config_path: str = None, *, _seen_paths: set[Path] | None = None
    ):
        """
        Load YAML containing templates and components.

        Args:
            config_path: Path to the YAML config file. If None, creates an empty instance.
        """
        self.common_prompt_manager: PromptManager | None = None

        if config_path is not None:
            config_file = Path(config_path).resolve()
            seen_paths = set() if _seen_paths is None else set(_seen_paths)
            if config_file in seen_paths:
                chain = " -> ".join(str(path) for path in (*seen_paths, config_file))
                raise ValueError(f"Prompt composition cycle detected: {chain}")
            seen_paths.add(config_file)

            with config_file.open("r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}

            common_prompt = self.config.get("common_prompt")
            if common_prompt:
                common_path = Path(common_prompt)
                if not common_path.is_absolute() and not common_path.exists():
                    common_path = config_file.parent / common_path
                self.common_prompt_manager = PromptManager(
                    str(common_path), _seen_paths=seen_paths
                )
        else:
            self.config = {}

        # StrictUndefined raises error on missing parameters, use Undefined to tolerate missing
        self.env = Environment(undefined=StrictUndefined)

    @classmethod
    def from_config(cls, cfg, instance=None):
        """
        Create PromptManager from config object if prompt path exists.

        Args:
            cfg: Config object that may have a 'prompt' attribute
            instance: Optional instance to check if prompt_manager already exists

        Returns:
            PromptManager instance if config has prompt, None otherwise
        """
        if hasattr(cfg, "prompt") and (
            instance is None or not hasattr(instance, "prompt_manager")
        ):
            return cls(config_path=cfg.prompt)
        return None

    def _validate_required_context(
        self, section_cfg: dict, context: dict, section_name: str
    ):
        required = section_cfg.get("required_context", [])
        missing = [k for k in required if k not in context]

        if missing:
            raise ValueError(
                f"[PromptRenderer] Section '{section_name}' missing required context keys: {missing}"
            )

    def _render_components(
        self, section_cfg: dict, context: dict, section_name: str, component: str = None
    ) -> str:
        rendered_parts = []

        if component:
            components = [component]
        else:
            components = section_cfg["components"]

        for comp_name in components:
            if comp_name not in section_cfg:
                raise KeyError(
                    f"[PromptRenderer] Component '{comp_name}' not found under section '{section_name}'."
                )

            raw_template = section_cfg[comp_name]
            template = self.env.from_string(raw_template)
            rendered_text = template.render(**context).strip()

            if rendered_text:  # skip empty blocks
                rendered_parts.append(rendered_text)

        return "\n\n".join(rendered_parts)

    def render_prompt(self, prompt_name: str, context: dict) -> str:
        """
        Render a single prompt section (e.g., initial_user_text, system_prompt).
        """
        common_text = self.render_common_prompt(prompt_name, context)
        adapter_text = self.render_adapter_prompt(prompt_name, context)
        return "\n\n".join(text for text in (common_text, adapter_text) if text)

    def render_common_prompt(self, prompt_name: str, context: dict) -> str:
        """Render only the canonical common layer of a composed prompt."""
        if self.common_prompt_manager is None:
            return ""
        return self.common_prompt_manager.render_prompt(prompt_name, context)

    def render_adapter_prompt(self, prompt_name: str, context: dict) -> str:
        """Render only this file's local layer, excluding ``common_prompt``."""
        template = self.config.get("template", {})
        if prompt_name not in template:
            return ""
        section_cfg = template[prompt_name]

        self._validate_required_context(section_cfg, context, prompt_name)
        return self._render_components(section_cfg, context, prompt_name)

    def render_prompt_component(
        self, prompt_name: str, context: dict, component: str
    ) -> str:
        """
        Render a single component of a prompt section (e.g., basic_system_prompt).
        """
        template = self.config.get("template", {})
        if prompt_name in template and component in template[prompt_name]:
            section_cfg = template[prompt_name]
            return self._render_components(section_cfg, context, prompt_name, component)
        if self.common_prompt_manager is not None:
            return self.common_prompt_manager.render_prompt_component(
                prompt_name, context, component
            )
        raise KeyError(
            f"[PromptRenderer] Component '{component}' not found under section "
            f"'{prompt_name}'."
        )


# ============================================================
# Example Usage
# ============================================================
if __name__ == "__main__":
    renderer = PromptManager(
        "/home/muyan_zhong/dev/MiroFlow-baseline/config/agent_prompts/prompt_v0.yaml"
    )

    context = {
        "task_description": "Explain the concept of reinforcement learning.",
        "file_input": {
            "file_type": "pdf",
            "file_name": "notes.pdf",
            "absolute_file_path": "/workspace/notes.pdf",
        },
        "formatted_date": "2025-12-01",
        "mcp_server_definitions": "{...schema...}",
    }

    # Render specific section
    print(renderer.render_prompt("initial_user_text", context))

    # Or render all at once
    # all_outputs = renderer.render_all(context)
    # print(all_outputs["system_prompt"])
