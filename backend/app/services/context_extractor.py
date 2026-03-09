"""
Context Extraction Engine

This module analyzes codebases to extract:
- API endpoints and routes
- Data models and schemas
- Dependencies between services
- Authentication mechanisms
- Configuration and environment variables
- Database structure (tables, evolutions, join keys)

Uses a hybrid approach:
1. Detect framework (Play, Spring, FastAPI, Express, Django, K8s Operator, etc.)
2. Framework-aware file discovery with priority scoring
3. Deep analysis with Claude using framework-specific prompts
4. Split into 6 context types via context_splitter
"""
import os
import json
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path
import git
from anthropic import Anthropic

from app.core.config import settings
from app.db.base import AsyncSessionLocal
from app.db.models import Service, ServiceContext, APIEndpoint, ServiceDependency
from app.services.context_splitter import split_service_context
from sqlalchemy import select, delete
from uuid import UUID


# ---------------------------------------------------------------------------
# Framework detection profiles
# ---------------------------------------------------------------------------

FRAMEWORK_PROFILES = {
    "play": {
        "label": "Play Framework (Java/Scala)",
        "indicators": [
            ("conf/routes", "file"),
            ("build.sbt", "file"),
            ("app/controllers", "dir"),
        ],
        "priority_patterns": [
            "conf/routes",
            "conf/application.conf",
            "conf/evolutions/**/*.sql",
            "app/controllers/**/*.java",
            "app/controllers/**/*.scala",
            "app/models/**/*.java",
            "app/models/**/*.scala",
            "app/services/**/*.java",
            "app/services/**/*.scala",
            "app/views/**/*.scala.html",
        ],
        "supporting_patterns": [
            "app/**/*.java",
            "app/**/*.scala",
            "conf/**",
            "project/**",
        ],
        "code_extensions": {".java", ".scala", ".conf", ".sql", ".sbt"},
    },
    "spring": {
        "label": "Spring Boot (Java/Kotlin)",
        "indicators": [
            ("pom.xml", "file_contains", "spring-boot"),
            ("build.gradle", "file_contains", "spring-boot"),
            ("src/main/java", "dir"),
        ],
        "priority_patterns": [
            "src/main/**/*Controller*.java",
            "src/main/**/*Controller*.kt",
            "src/main/**/*Service*.java",
            "src/main/**/*Service*.kt",
            "src/main/**/*Repository*.java",
            "src/main/**/*Repository*.kt",
            "src/main/**/*Entity*.java",
            "src/main/**/*Entity*.kt",
            "src/main/**/*Model*.java",
            "src/main/**/*Model*.kt",
            "src/main/**/application.properties",
            "src/main/**/application.yml",
            "src/main/**/application.yaml",
            "src/main/resources/db/migration/**",
            "src/main/resources/schema.sql",
        ],
        "supporting_patterns": [
            "src/main/**/*.java",
            "src/main/**/*.kt",
            "pom.xml",
            "build.gradle",
        ],
        "code_extensions": {".java", ".kt", ".properties", ".yml", ".yaml", ".sql", ".xml"},
    },
    "fastapi": {
        "label": "FastAPI (Python)",
        "indicators": [
            ("requirements.txt", "file_contains", "fastapi"),
            ("pyproject.toml", "file_contains", "fastapi"),
            ("Pipfile", "file_contains", "fastapi"),
        ],
        "priority_patterns": [
            "**/*router*.py",
            "**/*route*.py",
            "**/main.py",
            "**/app.py",
            "**/*model*.py",
            "**/*schema*.py",
            "**/*endpoint*.py",
            "alembic/versions/*.py",
            "alembic/env.py",
        ],
        "supporting_patterns": [
            "**/*service*.py",
            "**/*middleware*.py",
            "**/*auth*.py",
            "**/*config*.py",
            "**/*dep*.py",
            "**/*.py",
        ],
        "code_extensions": {".py", ".sql", ".ini", ".cfg"},
    },
    "django": {
        "label": "Django (Python)",
        "indicators": [
            ("manage.py", "file"),
            ("urls.py", "file"),
            ("settings.py", "file"),
        ],
        "priority_patterns": [
            "**/urls.py",
            "**/views.py",
            "**/models.py",
            "**/serializers.py",
            "**/admin.py",
            "**/settings.py",
            "**/migrations/*.py",
        ],
        "supporting_patterns": [
            "**/forms.py",
            "**/middleware.py",
            "**/signals.py",
            "**/*.py",
        ],
        "code_extensions": {".py", ".sql"},
    },
    "express": {
        "label": "Express.js (Node.js)",
        "indicators": [
            ("package.json", "file_contains", "express"),
        ],
        "priority_patterns": [
            "**/*route*.js",
            "**/*route*.ts",
            "**/*controller*.js",
            "**/*controller*.ts",
            "**/*model*.js",
            "**/*model*.ts",
            "**/app.js",
            "**/app.ts",
            "**/server.js",
            "**/server.ts",
            "**/index.js",
            "**/index.ts",
            "prisma/schema.prisma",
            "**/*migration*.js",
            "**/*migration*.ts",
        ],
        "supporting_patterns": [
            "**/*service*.js",
            "**/*service*.ts",
            "**/*middleware*.js",
            "**/*middleware*.ts",
            "**/*auth*.js",
            "**/*auth*.ts",
            "**/*.js",
            "**/*.ts",
        ],
        "code_extensions": {".js", ".ts", ".prisma", ".sql"},
    },
    "k8s_operator": {
        "label": "Kubernetes Operator (Go)",
        "indicators": [
            ("PROJECT", "file_contains", "kubebuilder"),
            ("controllers", "dir"),
            ("api", "dir"),
        ],
        "priority_patterns": [
            "api/**/types.go",
            "api/**/*_types.go",
            "controllers/**/*_controller.go",
            "internal/controller/**/*_controller.go",
            "config/crd/bases/**",
            "config/rbac/**",
            "PROJECT",
            "main.go",
        ],
        "supporting_patterns": [
            "internal/**/*.go",
            "pkg/**/*.go",
            "**/*.go",
        ],
        "code_extensions": {".go", ".yaml", ".yml"},
    },
}

GENERIC_PROFILE = {
    "label": "Generic",
    "priority_patterns": [
        "**/*route*",
        "**/*controller*",
        "**/*handler*",
        "**/*model*",
        "**/*schema*",
        "**/*migration*",
        "**/*evolution*",
        "**/main.*",
        "**/app.*",
        "**/server.*",
        "**/index.*",
    ],
    "supporting_patterns": [
        "**/*service*",
        "**/*middleware*",
        "**/*auth*",
        "**/*config*",
    ],
    "code_extensions": {
        ".py", ".js", ".ts", ".java", ".scala", ".go", ".rb",
        ".kt", ".rs", ".sql", ".prisma", ".conf", ".properties",
        ".yml", ".yaml",
    },
}


# ---------------------------------------------------------------------------
# Skip lists
# ---------------------------------------------------------------------------

SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", "dist", "build", ".next",
    "venv", "env", ".venv", "coverage", ".idea", ".vscode", "target",
    ".gradle", ".mvn", "vendor", ".tox", ".mypy_cache", ".pytest_cache",
    "bin", "obj",
}


class ContextExtractor:
    """Main context extraction engine"""

    def __init__(
        self,
        repo_url: str,
        cache_dir: Optional[str] = None,
        github_token: Optional[str] = None,
        anthropic_api_key: Optional[str] = None,
        is_first_sync: bool = True,
    ):
        self.repo_url = repo_url
        self.cache_dir = cache_dir or settings.REPO_CACHE_DIR
        self.repo_path = None  # type: Optional[Path]
        self.github_token = github_token or settings.GITHUB_TOKEN
        self.is_first_sync = is_first_sync
        self.anthropic_client = Anthropic(
            api_key=anthropic_api_key or settings.ANTHROPIC_API_KEY
        )

    # ------------------------------------------------------------------
    # Repository operations
    # ------------------------------------------------------------------

    async def clone_or_pull_repo(self) -> Path:
        """Clone repository or pull latest changes"""
        repo_name = self.repo_url.split("/")[-1].replace(".git", "")
        repo_path = Path(self.cache_dir) / repo_name

        # Prepare authenticated URL if token is available
        clone_url = self.repo_url
        if self.github_token and "github.com" in self.repo_url:
            if self.repo_url.startswith("https://github.com"):
                clone_url = self.repo_url.replace(
                    "https://github.com",
                    f"https://x-access-token:{self.github_token}@github.com"
                )

        if repo_path.exists():
            print(f"Pulling latest changes for {repo_name}")
            repo = git.Repo(repo_path)
            origin = repo.remotes.origin
            if self.github_token:
                origin.set_url(clone_url)
            origin.pull()
        else:
            print(f"Cloning repository {repo_name}")
            os.makedirs(self.cache_dir, exist_ok=True)
            repo = git.Repo.clone_from(clone_url, repo_path)

        self.repo_path = repo_path
        return repo_path

    def get_latest_commit_sha(self) -> str:
        """Get the latest commit SHA"""
        if not self.repo_path:
            raise ValueError("Repository not cloned yet")
        repo = git.Repo(self.repo_path)
        return repo.head.commit.hexsha

    # ------------------------------------------------------------------
    # Framework detection
    # ------------------------------------------------------------------

    def detect_framework(self) -> Dict[str, Any]:
        """
        Detect the application framework by checking indicator files/dirs.
        Returns: {"framework": "play", "label": "Play Framework (Java/Scala)", ...}
        """
        if not self.repo_path:
            raise ValueError("Repository not cloned yet")

        for fw_name, profile in FRAMEWORK_PROFILES.items():
            score = 0
            for indicator in profile["indicators"]:
                name = indicator[0]
                kind = indicator[1]

                if kind == "file":
                    if (self.repo_path / name).is_file():
                        score += 1
                elif kind == "dir":
                    if (self.repo_path / name).is_dir():
                        score += 1
                elif kind == "file_contains":
                    search_str = indicator[2]
                    target = self.repo_path / name
                    if target.is_file():
                        try:
                            text = target.read_text(encoding="utf-8", errors="ignore")
                            if search_str in text:
                                score += 1
                        except Exception:
                            pass

            # Require at least 2 indicators to match (or all if fewer than 2)
            threshold = min(2, len(profile["indicators"]))
            if score >= threshold:
                return {
                    "framework": fw_name,
                    "label": profile["label"],
                    "profile": profile,
                }

        return {
            "framework": "generic",
            "label": "Generic",
            "profile": GENERIC_PROFILE,
        }

    # ------------------------------------------------------------------
    # Tech stack detection (enhanced)
    # ------------------------------------------------------------------

    def detect_tech_stack(self) -> Dict[str, Any]:
        """Detect the technology stack from repository files"""
        if not self.repo_path:
            raise ValueError("Repository not cloned yet")

        tech_stack = {
            "languages": [],
            "frameworks": [],
            "database": [],
            "tools": [],
        }  # type: Dict[str, List[str]]

        files_to_check = {
            "package.json": {"language": "JavaScript/TypeScript", "framework": "Node.js"},
            "requirements.txt": {"language": "Python"},
            "Pipfile": {"language": "Python"},
            "pyproject.toml": {"language": "Python"},
            "Gemfile": {"language": "Ruby"},
            "pom.xml": {"language": "Java"},
            "build.gradle": {"language": "Java/Kotlin"},
            "go.mod": {"language": "Go"},
            "Cargo.toml": {"language": "Rust"},
            "build.sbt": {"language": "Scala/Java"},
        }

        for file_name, info in files_to_check.items():
            if (self.repo_path / file_name).exists():
                if "language" in info:
                    tech_stack["languages"].append(info["language"])
                if "framework" in info:
                    tech_stack["frameworks"].append(info["framework"])

        # Check package.json for JS frameworks
        package_json = self.repo_path / "package.json"
        if package_json.exists():
            try:
                with open(package_json) as f:
                    data = json.load(f)
                    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
                    for lib, fw in [
                        ("express", "Express.js"), ("fastify", "Fastify"),
                        ("next", "Next.js"), ("react", "React"),
                        ("vue", "Vue.js"), ("nestjs", "NestJS"),
                    ]:
                        if lib in deps:
                            tech_stack["frameworks"].append(fw)
            except Exception:
                pass

        # Check Python requirements for frameworks
        for req_file in ["requirements.txt", "Pipfile", "pyproject.toml"]:
            target = self.repo_path / req_file
            if target.is_file():
                try:
                    text = target.read_text(encoding="utf-8", errors="ignore").lower()
                    for lib, fw in [
                        ("fastapi", "FastAPI"), ("django", "Django"),
                        ("flask", "Flask"), ("starlette", "Starlette"),
                    ]:
                        if lib in text and fw not in tech_stack["frameworks"]:
                            tech_stack["frameworks"].append(fw)
                except Exception:
                    pass

        # Check build.sbt for Play framework
        build_sbt = self.repo_path / "build.sbt"
        if build_sbt.is_file():
            try:
                text = build_sbt.read_text(encoding="utf-8", errors="ignore")
                if "PlayScala" in text or "PlayJava" in text or "play" in text.lower():
                    tech_stack["frameworks"].append("Play Framework")
            except Exception:
                pass

        # Check for databases
        db_indicators = [
            ("prisma", "Prisma (PostgreSQL)"),
            ("alembic", "SQLAlchemy + Alembic"),
            ("conf/evolutions", "Play Evolutions (DB)"),
            ("src/main/resources/db/migration", "Flyway (DB)"),
        ]
        for path, label in db_indicators:
            if (self.repo_path / path).exists():
                tech_stack["database"].append(label)

        # Check for Docker / K8s
        if (self.repo_path / "Dockerfile").exists():
            tech_stack["tools"].append("Docker")
        if (self.repo_path / "kubernetes").exists() or (self.repo_path / "k8s").exists():
            tech_stack["tools"].append("Kubernetes")
        if (self.repo_path / "PROJECT").exists():
            tech_stack["tools"].append("Kubebuilder")

        return tech_stack

    # ------------------------------------------------------------------
    # Framework-aware file discovery
    # ------------------------------------------------------------------

    def get_important_files(
        self,
        framework_info: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Collect files in two tiers:
        1. Priority files — matched by framework-specific patterns (read in full on first sync)
        2. Supporting files — broader matches (limited on re-sync)

        Returns: (priority_files, supporting_files)
        """
        if not self.repo_path:
            return [], []

        profile = framework_info["profile"]
        max_size_kb = settings.MAX_FILE_SIZE_KB
        valid_extensions = profile.get("code_extensions", GENERIC_PROFILE["code_extensions"])

        # Also allow config-type extensions for priority files
        config_extensions = {".conf", ".properties", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".env", ".sql", ".prisma"}
        all_valid = valid_extensions | config_extensions

        # Collect all non-skip files
        all_files = {}  # type: Dict[str, Dict[str, Any]]
        for root, dirs, files in os.walk(self.repo_path):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fname in files:
                fpath = Path(root) / fname
                rel = fpath.relative_to(self.repo_path)
                rel_str = str(rel)

                # Skip tests
                lower_name = fname.lower()
                if "test" in lower_name or "spec" in lower_name:
                    continue

                # Must have valid extension
                if fpath.suffix not in all_valid:
                    continue

                # Size check
                try:
                    size_kb = fpath.stat().st_size / 1024
                    if size_kb > max_size_kb:
                        continue
                except Exception:
                    continue

                all_files[rel_str] = {
                    "path": rel_str,
                    "abs_path": str(fpath),
                    "size_kb": size_kb,
                }

        # Match priority patterns
        priority_set = set()  # type: set
        for pattern in profile.get("priority_patterns", []):
            for match in self.repo_path.glob(pattern):
                if match.is_file():
                    rel_str = str(match.relative_to(self.repo_path))
                    if rel_str in all_files:
                        priority_set.add(rel_str)

        # Match supporting patterns (minus priority)
        supporting_set = set()  # type: set
        for pattern in profile.get("supporting_patterns", []):
            for match in self.repo_path.glob(pattern):
                if match.is_file():
                    rel_str = str(match.relative_to(self.repo_path))
                    if rel_str in all_files and rel_str not in priority_set:
                        supporting_set.add(rel_str)

        # Read file contents
        def _read_files(file_keys, char_limit):
            # type: (set, int) -> List[Dict[str, Any]]
            result = []
            for key in sorted(file_keys):
                info = all_files[key]
                try:
                    with open(info["abs_path"], "r", encoding="utf-8") as f:
                        content = f.read()
                        if char_limit > 0:
                            content = content[:char_limit]
                        result.append({
                            "path": info["path"],
                            "content": content,
                            "size_kb": info["size_kb"],
                        })
                except Exception:
                    continue
            return result

        if self.is_first_sync:
            # First sync: no char limit, generous file limits
            priority_files = _read_files(priority_set, 0)
            supporting_files = _read_files(supporting_set, 0)
            max_supporting = settings.FIRST_SYNC_MAX_FILES - len(priority_files)
            supporting_files = supporting_files[:max(0, max_supporting)]
        else:
            # Re-sync: char limits on supporting files
            priority_files = _read_files(priority_set, 0)  # Priority always read in full
            supporting_files = _read_files(supporting_set, settings.RESYNC_MAX_CHARS_PER_FILE)
            max_supporting = settings.RESYNC_MAX_FILES - len(priority_files)
            supporting_files = supporting_files[:max(0, max_supporting)]

        print(f"  Priority files: {len(priority_files)}, Supporting files: {len(supporting_files)}")
        return priority_files, supporting_files

    # ------------------------------------------------------------------
    # OpenAPI spec discovery
    # ------------------------------------------------------------------

    def find_openapi_specs(self) -> List[Path]:
        """Find OpenAPI/Swagger specification files"""
        if not self.repo_path:
            return []
        specs = []  # type: List[Path]
        for pattern in ["**/swagger.json", "**/swagger.yaml", "**/openapi.json", "**/openapi.yaml"]:
            specs.extend(self.repo_path.glob(pattern))
        return specs

    # ------------------------------------------------------------------
    # Framework-specific prompt building
    # ------------------------------------------------------------------

    def _build_framework_prompt_section(self, framework: str) -> str:
        """Return framework-specific analysis instructions."""
        sections = {
            "play": """
FRAMEWORK: Play Framework (Java/Scala)
SPECIFIC INSTRUCTIONS:
- Parse the `conf/routes` file line by line. Each line has format: METHOD /path controller.method
  Extract EVERY route as an API endpoint.
- For each route, trace into the corresponding controller method to understand:
  - What request body/params it accepts
  - What service classes it calls
  - What response it returns
- Analyze `conf/evolutions/` SQL files to extract the COMPLETE database schema:
  - All tables with columns, types, constraints
  - Primary keys and foreign keys
  - Join relationships between tables (which FK connects which tables)
  - Indexes
- Check `conf/application.conf` for:
  - External service URLs (ws.url, api.*, *.baseUrl)
  - Database connection strings
  - Authentication/security configuration
  - Feature flags
""",
            "spring": """
FRAMEWORK: Spring Boot (Java/Kotlin)
SPECIFIC INSTRUCTIONS:
- Find ALL @RestController and @Controller classes
- For each controller, extract endpoints from @GetMapping, @PostMapping, @PutMapping, @DeleteMapping, @RequestMapping
- Include the class-level @RequestMapping prefix in the path
- Trace @Autowired/@Inject service dependencies from controllers into service layer
- Analyze @Entity classes for JPA relationships:
  - @OneToMany, @ManyToOne, @ManyToMany, @OneToOne
  - @JoinColumn, @JoinTable
  - Extract the complete entity-relationship map
- Check Flyway/Liquibase migration files for database schema
- Check application.properties/yml for external service URLs, DB config, auth config
""",
            "fastapi": """
FRAMEWORK: FastAPI (Python)
SPECIFIC INSTRUCTIONS:
- Find ALL APIRouter instances and their prefix paths
- Extract every @router.get/post/put/delete/patch endpoint
- Check for Depends() to identify auth requirements and dependency injection
- Trace route handlers -> service functions -> database queries
- Analyze SQLAlchemy/Tortoise/Pydantic models for:
  - Table definitions with columns and types
  - Relationships (relationship(), ForeignKey)
  - Pydantic schemas for request/response validation
- Check Alembic migration files for database schema evolution
- Look for environment variable usage (os.environ, settings.*)
""",
            "django": """
FRAMEWORK: Django (Python)
SPECIFIC INSTRUCTIONS:
- Parse ALL urls.py files to extract URL patterns and views
- Trace urlpatterns -> views -> serializers -> models
- Analyze models.py for:
  - All Model classes with fields and types
  - ForeignKey, ManyToManyField, OneToOneField relationships
  - Meta classes for ordering, constraints, indexes
- Check migrations/ for database schema evolution
- Analyze serializers.py for API request/response formats
- Check settings.py for databases, auth backends, middleware
""",
            "express": """
FRAMEWORK: Express.js (Node.js)
SPECIFIC INSTRUCTIONS:
- Find ALL router.get/post/put/delete/patch and app.get/post/put/delete/patch calls
- Trace the middleware chain for each route (auth middleware, validation, etc.)
- Analyze Prisma schema or Mongoose/Sequelize models for:
  - All models/tables with fields and types
  - Relations (references, @relation)
  - Indexes and unique constraints
- Check for JWT/passport.js authentication setup
- Look for external API calls (axios, fetch, node-fetch)
- Check .env.example or config files for environment variables
""",
            "k8s_operator": """
FRAMEWORK: Kubernetes Operator (Go / Kubebuilder)
SPECIFIC INSTRUCTIONS:
- Parse CRD type definitions from api/ directory (*_types.go)
  - Extract Spec and Status fields
  - Extract validation markers (+kubebuilder:validation:*)
- Analyze Reconcile() function in each controller:
  - What Kubernetes resources does it create/update/delete?
  - What external services does it call?
  - What conditions/status does it set?
- Check config/rbac/ for RBAC permissions (what resources it can access)
- Extract CRD names, groups, versions from PROJECT file
- Look for webhooks (admission, conversion)
""",
        }
        return sections.get(framework, "")

    def _build_analysis_prompt(
        self,
        files_text: str,
        tech_stack: Dict[str, Any],
        framework_info: Dict[str, Any],
    ) -> str:
        """Build the full analysis prompt."""
        framework = framework_info["framework"]
        framework_label = framework_info["label"]
        fw_section = self._build_framework_prompt_section(framework)

        prompt = f"""Analyze this microservice codebase and extract COMPREHENSIVE structured information.

DETECTED FRAMEWORK: {framework_label}
TECH STACK: {json.dumps(tech_stack, indent=2)}
{fw_section}

GENERAL INSTRUCTIONS (apply to ALL frameworks):
1. Extract EVERY API endpoint you can find. Do not skip any.
2. For each endpoint: method, full path, description, auth requirement, request/response schemas
3. Trace the full chain: route -> controller -> service -> model/database
4. Extract the COMPLETE database schema:
   - All tables/models with their columns, types, and constraints
   - Primary keys and foreign keys
   - Join relationships between tables (which FK in table A references table B)
   - Indexes
   Include this in the "data_models" section with a special entry for "DatabaseSchema"
5. Identify ALL external service dependencies (HTTP calls, message queues, gRPC, etc.)
6. Document the authentication mechanism in detail
7. List ALL environment variables with their purpose
8. Describe key business features

CODE FILES:
{files_text}

Respond with a JSON object (no markdown wrapping) with this EXACT structure:
{{
    "overview": "Comprehensive description of what this service does, its purpose, and key responsibilities",
    "api_endpoints": [
        {{
            "method": "GET|POST|PUT|DELETE|PATCH",
            "path": "/full/api/path",
            "description": "Detailed description of what this endpoint does",
            "auth_required": true,
            "auth_type": "JWT|API_KEY|OAuth|Cookie|None",
            "request_schema": {{"field": "type"}},
            "response_schema": {{"field": "type"}}
        }}
    ],
    "data_models": [
        {{
            "name": "ModelName",
            "description": "What this model/table represents",
            "fields": {{
                "field_name": {{"type": "String/Int/UUID/etc", "description": "purpose", "constraints": "PK/FK/unique/nullable"}}
            }},
            "relationships": [
                "ModelName has many OtherModel via foreign_key"
            ]
        }},
        {{
            "name": "DatabaseSchema",
            "description": "Complete database structure with join relationships",
            "fields": {{
                "tables": "list of all tables",
                "join_keys": "table_a.col -> table_b.col for each FK relationship"
            }},
            "relationships": [
                "table_a.foreign_key_col references table_b.primary_key_col"
            ]
        }}
    ],
    "dependencies": [
        {{
            "service_name": "ExternalServiceName",
            "type": "api_call|database|event|grpc|message_queue",
            "description": "How and why this dependency is used",
            "endpoints_used": ["/path/called"]
        }}
    ],
    "authentication": {{
        "type": "JWT|OAuth|API_KEY|Session|None",
        "description": "Detailed description of how authentication and authorization work",
        "flows": ["login flow description", "token refresh flow"],
        "endpoints": ["/auth/login", "/auth/refresh"]
    }},
    "environment_variables": [
        {{"name": "VAR_NAME", "purpose": "What this variable configures", "required": true}}
    ],
    "key_features": ["feature1 - description", "feature2 - description"],
    "config": {{
        "database_url_pattern": "description of DB connection",
        "external_services": ["service URLs configured"],
        "feature_flags": ["any feature flags found"]
    }}
}}

IMPORTANT: Return ONLY valid JSON. No markdown code fences. No extra text before or after the JSON."""

        return prompt

    # ------------------------------------------------------------------
    # Claude analysis (with batching for large repos)
    # ------------------------------------------------------------------

    def _extract_json(self, response_text: str) -> Dict[str, Any]:
        """Extract JSON from Claude response, handling markdown fences."""
        text = response_text.strip()
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()
        return json.loads(text)

    def _prepare_files_text(self, files: List[Dict[str, Any]], char_limit: int = 0) -> str:
        """Format files into a single text block for the prompt."""
        parts = []
        for f in files:
            content = f["content"]
            if char_limit > 0:
                content = content[:char_limit]
            parts.append(f"=== {f['path']} ===\n{content}")
        return "\n\n".join(parts)

    async def analyze_with_claude(
        self,
        priority_files: List[Dict[str, Any]],
        supporting_files: List[Dict[str, Any]],
        tech_stack: Dict[str, Any],
        framework_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Use Claude to analyze code and extract structured context.
        Automatically batches if content is too large.
        """
        all_files = priority_files + supporting_files
        total_chars = sum(len(f["content"]) for f in all_files)

        print(f"  Total content size: {total_chars:,} chars across {len(all_files)} files")

        # If content fits in a single call (~80K chars to leave room for prompt + response)
        if total_chars <= 80000:
            return await self._single_analysis(all_files, tech_stack, framework_info)
        else:
            return await self._batched_analysis(
                priority_files, supporting_files, tech_stack, framework_info
            )

    async def _single_analysis(
        self,
        files: List[Dict[str, Any]],
        tech_stack: Dict[str, Any],
        framework_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Single-pass analysis for smaller repos."""
        files_text = self._prepare_files_text(files)
        prompt = self._build_analysis_prompt(files_text, tech_stack, framework_info)

        try:
            message = self.anthropic_client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=8192,
                messages=[{"role": "user", "content": prompt}],
            )
            return self._extract_json(message.content[0].text)
        except Exception as e:
            print(f"Error analyzing with Claude: {e}")
            return self._empty_analysis()

    async def _batched_analysis(
        self,
        priority_files: List[Dict[str, Any]],
        supporting_files: List[Dict[str, Any]],
        tech_stack: Dict[str, Any],
        framework_info: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Multi-pass analysis for large repos.
        Batch 1: Routes/controllers/config -> APIs, auth, config
        Batch 2: Models/migrations/evolutions -> models, DB structure
        Batch 3: Services/remaining -> dependencies, overview
        Then merge results.
        """
        framework = framework_info["framework"]

        # Categorize files
        route_files = []  # type: List[Dict[str, Any]]
        model_files = []  # type: List[Dict[str, Any]]
        other_files = []  # type: List[Dict[str, Any]]

        route_keywords = {"route", "controller", "handler", "endpoint", "api", "urls", "views"}
        model_keywords = {"model", "schema", "entity", "migration", "evolution", "types"}
        config_keywords = {"config", "conf", "application", "settings", "env"}

        for f in priority_files + supporting_files:
            lower_path = f["path"].lower()
            if any(kw in lower_path for kw in route_keywords) or lower_path.endswith("routes"):
                route_files.append(f)
            elif any(kw in lower_path for kw in model_keywords):
                model_files.append(f)
            elif any(kw in lower_path for kw in config_keywords):
                route_files.append(f)  # Config goes with routes batch for auth/config extraction
            else:
                other_files.append(f)

        merged = self._empty_analysis()

        # Batch 1: Routes + controllers + config
        if route_files:
            print(f"  Batch 1: Analyzing {len(route_files)} route/controller/config files...")
            batch1_prompt = self._build_analysis_prompt(
                self._prepare_files_text(route_files), tech_stack, framework_info
            )
            try:
                msg = self.anthropic_client.messages.create(
                    model=settings.ANTHROPIC_MODEL,
                    max_tokens=8192,
                    messages=[{"role": "user", "content": batch1_prompt}],
                )
                b1 = self._extract_json(msg.content[0].text)
                merged["api_endpoints"].extend(b1.get("api_endpoints", []))
                merged["authentication"] = b1.get("authentication", {})
                merged["environment_variables"].extend(b1.get("environment_variables", []))
                merged["config"] = b1.get("config", {})
                if b1.get("overview"):
                    merged["overview"] = b1["overview"]
            except Exception as e:
                print(f"  Batch 1 error: {e}")

        # Batch 2: Models + migrations
        if model_files:
            print(f"  Batch 2: Analyzing {len(model_files)} model/migration files...")
            batch2_prompt = self._build_analysis_prompt(
                self._prepare_files_text(model_files), tech_stack, framework_info
            )
            try:
                msg = self.anthropic_client.messages.create(
                    model=settings.ANTHROPIC_MODEL,
                    max_tokens=8192,
                    messages=[{"role": "user", "content": batch2_prompt}],
                )
                b2 = self._extract_json(msg.content[0].text)
                merged["data_models"].extend(b2.get("data_models", []))
                # Also pick up any endpoints defined alongside models
                merged["api_endpoints"].extend(b2.get("api_endpoints", []))
            except Exception as e:
                print(f"  Batch 2 error: {e}")

        # Batch 3: Services + remaining
        if other_files:
            print(f"  Batch 3: Analyzing {len(other_files)} service/other files...")
            batch3_prompt = self._build_analysis_prompt(
                self._prepare_files_text(other_files), tech_stack, framework_info
            )
            try:
                msg = self.anthropic_client.messages.create(
                    model=settings.ANTHROPIC_MODEL,
                    max_tokens=8192,
                    messages=[{"role": "user", "content": batch3_prompt}],
                )
                b3 = self._extract_json(msg.content[0].text)
                merged["dependencies"].extend(b3.get("dependencies", []))
                merged["key_features"].extend(b3.get("key_features", []))
                # Enrich overview
                if b3.get("overview") and not merged["overview"]:
                    merged["overview"] = b3["overview"]
                elif b3.get("overview"):
                    merged["overview"] += "\n\n" + b3["overview"]
            except Exception as e:
                print(f"  Batch 3 error: {e}")

        return merged

    def _empty_analysis(self) -> Dict[str, Any]:
        """Return empty analysis structure."""
        return {
            "overview": "",
            "api_endpoints": [],
            "data_models": [],
            "dependencies": [],
            "authentication": {},
            "environment_variables": [],
            "key_features": [],
            "config": {},
        }

    # ------------------------------------------------------------------
    # Save to database using context_splitter
    # ------------------------------------------------------------------

    async def save_context_to_db(self, service_id: str, context_data: Dict[str, Any]):
        """
        Save extracted context to database.
        Uses context_splitter to create all 6 context types.
        Replace-on-sync: delete old, insert new.
        """
        async with AsyncSessionLocal() as db:
            service_uuid = UUID(service_id)

            # Delete old contexts and API endpoints (replace-on-sync)
            await db.execute(
                delete(ServiceContext).where(ServiceContext.service_id == service_uuid)
            )
            await db.execute(
                delete(APIEndpoint).where(APIEndpoint.service_id == service_uuid)
            )

            # --- Use context_splitter for all 6 context types ---
            # Normalize environment_variables to list of strings for splitter
            env_vars_raw = context_data.get("environment_variables", [])
            env_vars_for_splitter = []
            for ev in env_vars_raw:
                if isinstance(ev, dict):
                    name = ev.get("name", "")
                    purpose = ev.get("purpose", "")
                    env_vars_for_splitter.append(f"{name}: {purpose}" if purpose else name)
                else:
                    env_vars_for_splitter.append(str(ev))

            splitter_input = {
                "overview": context_data.get("overview", ""),
                "api_endpoints": context_data.get("api_endpoints", []),
                "data_models": context_data.get("data_models", []),
                "dependencies": context_data.get("dependencies", []),
                "authentication": context_data.get("authentication", {}),
                "environment_variables": env_vars_for_splitter,
                "key_features": context_data.get("key_features", []),
                "tech_stack": context_data.get("tech_stack", {}),
                "config": context_data.get("config", {}),
            }

            split_contexts = split_service_context(splitter_input)

            for ctx_type, ctx_info in split_contexts.items():
                sc = ServiceContext(
                    service_id=service_uuid,
                    context_type=ctx_type,
                    content=ctx_info["content"],
                    line_count=ctx_info["line_count"],
                    context_metadata={
                        "tech_stack": context_data.get("tech_stack", {}),
                    } if ctx_type == "overview" else {},
                )
                db.add(sc)

            # --- Save API endpoints to dedicated table ---
            for endpoint in context_data.get("api_endpoints", []):
                api_ep = APIEndpoint(
                    service_id=service_uuid,
                    method=endpoint.get("method", "GET"),
                    path=endpoint.get("path", ""),
                    description=endpoint.get("description"),
                    auth_required=endpoint.get("auth_required", False),
                    auth_type=endpoint.get("auth_type"),
                    request_schema=endpoint.get("request_schema"),
                    response_schema=endpoint.get("response_schema"),
                    example_request=endpoint.get("example_request"),
                    example_response=endpoint.get("example_response"),
                )
                db.add(api_ep)

            await db.commit()
            print(f"  Saved {len(split_contexts)} context types and {len(context_data.get('api_endpoints', []))} API endpoints")


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def extract_service_context(
    service_id: str,
    repository_url: str,
    force: bool = False,
    github_token: Optional[str] = None,
    anthropic_api_key: Optional[str] = None,
    is_first_sync: bool = True,
) -> Dict[str, Any]:
    """
    Main function to extract context from a service repository.

    Args:
        service_id: UUID of the service
        repository_url: GitHub repository URL
        force: Force re-analysis even if no changes
        github_token: Optional GitHub token (from user account)
        anthropic_api_key: Optional Anthropic API key (from user account)
        is_first_sync: True for first sync (no limits), False for re-sync (with limits)

    Returns:
        Dictionary with context data and metadata
    """
    extractor = ContextExtractor(
        repository_url,
        github_token=github_token,
        anthropic_api_key=anthropic_api_key,
        is_first_sync=is_first_sync,
    )

    # Clone/pull repository
    print(f"{'First' if is_first_sync else 'Re'}-sync for service {service_id}")
    await extractor.clone_or_pull_repo()

    # Get commit SHA
    commit_sha = extractor.get_latest_commit_sha()

    # Detect framework
    framework_info = extractor.detect_framework()
    print(f"  Detected framework: {framework_info['label']}")

    # Detect tech stack
    tech_stack = extractor.detect_tech_stack()

    # Get important files (framework-aware)
    priority_files, supporting_files = extractor.get_important_files(framework_info)
    total_files = len(priority_files) + len(supporting_files)
    print(f"  Found {total_files} files to analyze ({len(priority_files)} priority)")

    # Analyze with Claude
    analysis = await extractor.analyze_with_claude(
        priority_files, supporting_files, tech_stack, framework_info
    )
    analysis["tech_stack"] = tech_stack

    # Save to database
    await extractor.save_context_to_db(service_id, analysis)

    return {
        "commit_sha": commit_sha,
        "tech_stack": tech_stack,
        "framework": framework_info["label"],
        "files_analyzed": total_files,
        "changes": {
            "apis": len(analysis.get("api_endpoints", [])),
            "models": len(analysis.get("data_models", [])),
            "dependencies": len(analysis.get("dependencies", [])),
        },
    }
