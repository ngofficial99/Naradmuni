"""
Hierarchical Context Splitter

Splits service context into multiple files, each <= 250 lines:
- overview.md: High-level service description
- apis.md: API endpoints documentation
- models.md: Data models and schemas
- auth.md: Authentication and authorization
- dependencies.md: Service dependencies
- config.md: Configuration and environment variables
"""
from typing import Dict, List, Any
import json


MAX_LINES_PER_CONTEXT = 250


class ContextSplitter:
    """Splits analysis results into hierarchical contexts"""

    def __init__(self, max_lines: int = MAX_LINES_PER_CONTEXT):
        self.max_lines = max_lines

    def count_lines(self, text: str) -> int:
        """Count lines in text"""
        return len(text.strip().split('\n'))

    def split_contexts(self, analysis: Dict[str, Any], user_description: str = "") -> Dict[str, str]:
        """
        Split analysis into multiple context files.

        Returns dict with context_type as key and content as value.
        Each content is guaranteed to be <= max_lines.
        """
        contexts = {}

        # 1. Overview Context
        overview = self._create_overview(analysis, user_description)
        contexts["overview"] = self._ensure_max_lines(overview)

        # 2. APIs Context
        if analysis.get("api_endpoints"):
            apis = self._create_apis_context(analysis["api_endpoints"])
            contexts["apis"] = self._ensure_max_lines(apis)

        # 3. Models Context
        if analysis.get("data_models"):
            models = self._create_models_context(analysis["data_models"])
            contexts["models"] = self._ensure_max_lines(models)

        # 4. Authentication Context
        if analysis.get("authentication"):
            auth = self._create_auth_context(analysis["authentication"])
            contexts["auth"] = self._ensure_max_lines(auth)

        # 5. Dependencies Context
        if analysis.get("dependencies"):
            deps = self._create_dependencies_context(analysis["dependencies"])
            contexts["dependencies"] = self._ensure_max_lines(deps)

        # 6. Configuration Context
        if analysis.get("environment_variables") or analysis.get("config"):
            config = self._create_config_context(analysis)
            contexts["config"] = self._ensure_max_lines(config)

        return contexts

    def _create_overview(self, analysis: Dict[str, Any], user_description: str) -> str:
        """Create overview context"""
        content = [
            "# Service Overview",
            "",
            "## Description",
            analysis.get("overview", "No description available"),
            "",
        ]

        if user_description:
            content.extend([
                "## User-Provided Context",
                user_description,
                "",
            ])

        if analysis.get("key_features"):
            content.extend([
                "## Key Features",
                *[f"- {feature}" for feature in analysis["key_features"]],
                "",
            ])

        if analysis.get("tech_stack"):
            content.extend([
                "## Technology Stack",
                f"**Languages**: {', '.join(analysis['tech_stack'].get('languages', []))}",
                f"**Frameworks**: {', '.join(analysis['tech_stack'].get('frameworks', []))}",
                f"**Database**: {', '.join(analysis['tech_stack'].get('database', []))}",
                "",
            ])

        return "\n".join(content)

    def _create_apis_context(self, endpoints: List[Dict[str, Any]]) -> str:
        """Create APIs context"""
        content = [
            "# API Endpoints",
            "",
            f"Total Endpoints: {len(endpoints)}",
            "",
        ]

        for endpoint in endpoints:
            content.extend([
                f"## {endpoint['method']} {endpoint['path']}",
                "",
                f"**Description**: {endpoint.get('description', 'No description')}",
                "",
            ])

            if endpoint.get("auth_required"):
                content.append(f"**Authentication**: {endpoint.get('auth_type', 'Required')}")
                content.append("")

            if endpoint.get("request_schema"):
                content.extend([
                    "**Request Schema**:",
                    "```json",
                    json.dumps(endpoint["request_schema"], indent=2)[:500],  # Limit size
                    "```",
                    "",
                ])

            if endpoint.get("response_schema"):
                content.extend([
                    "**Response Schema**:",
                    "```json",
                    json.dumps(endpoint["response_schema"], indent=2)[:500],  # Limit size
                    "```",
                    "",
                ])

            if endpoint.get("example_request"):
                content.extend([
                    "**Example Request**:",
                    "```json",
                    json.dumps(endpoint["example_request"], indent=2)[:300],
                    "```",
                    "",
                ])

            content.append("---")
            content.append("")

        return "\n".join(content)

    def _create_models_context(self, models: List[Dict[str, Any]]) -> str:
        """Create models context"""
        content = [
            "# Data Models",
            "",
            f"Total Models: {len(models)}",
            "",
        ]

        for model in models:
            content.extend([
                f"## {model['name']}",
                "",
                f"**Description**: {model.get('description', 'No description')}",
                "",
            ])

            if model.get("fields"):
                content.append("**Fields**:")
                for field_name, field_info in model["fields"].items():
                    if isinstance(field_info, dict):
                        field_type = field_info.get("type", "unknown")
                        field_desc = field_info.get("description", "")
                        content.append(f"- `{field_name}` ({field_type}): {field_desc}")
                    else:
                        content.append(f"- `{field_name}`: {field_info}")
                content.append("")

            content.append("---")
            content.append("")

        return "\n".join(content)

    def _create_auth_context(self, auth: Dict[str, Any]) -> str:
        """Create authentication context"""
        content = [
            "# Authentication & Authorization",
            "",
            f"**Type**: {auth.get('type', 'Unknown')}",
            "",
            f"**Description**: {auth.get('description', 'No description')}",
            "",
        ]

        if auth.get("flows"):
            content.extend([
                "## Authentication Flows",
                *[f"- {flow}" for flow in auth["flows"]],
                "",
            ])

        if auth.get("endpoints"):
            content.extend([
                "## Auth Endpoints",
                *[f"- {endpoint}" for endpoint in auth["endpoints"]],
                "",
            ])

        return "\n".join(content)

    def _create_dependencies_context(self, dependencies: List[Dict[str, Any]]) -> str:
        """Create dependencies context"""
        content = [
            "# Service Dependencies",
            "",
            f"Total Dependencies: {len(dependencies)}",
            "",
        ]

        for dep in dependencies:
            content.extend([
                f"## {dep['service_name']}",
                "",
                f"**Type**: {dep.get('type', 'unknown')}",
                "",
            ])

            if dep.get("endpoints_used"):
                content.extend([
                    "**Endpoints Used**:",
                    *[f"- {endpoint}" for endpoint in dep["endpoints_used"]],
                    "",
                ])

            if dep.get("description"):
                content.extend([
                    f"**Description**: {dep['description']}",
                    "",
                ])

            content.append("---")
            content.append("")

        return "\n".join(content)

    def _create_config_context(self, analysis: Dict[str, Any]) -> str:
        """Create configuration context"""
        content = [
            "# Configuration",
            "",
        ]

        if analysis.get("environment_variables"):
            content.extend([
                "## Environment Variables",
                *[f"- `{var}`" for var in analysis["environment_variables"]],
                "",
            ])

        if analysis.get("config"):
            content.extend([
                "## Configuration Details",
                json.dumps(analysis["config"], indent=2),
                "",
            ])

        return "\n".join(content)

    def _ensure_max_lines(self, content: str) -> str:
        """
        Ensure content doesn't exceed max_lines.
        If it does, truncate intelligently.
        """
        lines = content.split('\n')

        if len(lines) <= self.max_lines:
            return content

        # Truncate but keep header and add warning
        kept_lines = lines[:self.max_lines - 3]
        kept_lines.extend([
            "",
            "---",
            f"⚠️ **Note**: Content truncated to {self.max_lines} lines. Full details available in database.",
        ])

        return "\n".join(kept_lines)


def split_service_context(
    analysis: Dict[str, Any],
    user_description: str = "",
    max_lines: int = MAX_LINES_PER_CONTEXT
) -> Dict[str, Dict[str, Any]]:
    """
    Split service context into multiple files.

    Returns:
        Dict with context_type as key and dict with 'content' and 'line_count' as value
    """
    splitter = ContextSplitter(max_lines=max_lines)
    contexts = splitter.split_contexts(analysis, user_description)

    result = {}
    for context_type, content in contexts.items():
        result[context_type] = {
            "content": content,
            "line_count": splitter.count_lines(content),
        }

    return result
