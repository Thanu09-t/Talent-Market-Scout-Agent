"""Canonical skills taxonomy, categorization, and deterministic skill matching."""

import re
from typing import Literal

SkillCategory = Literal[
    "languages",
    "ai_ml_frameworks",
    "cloud_devops",
    "data_databases",
    "tools_other",
]

# Canonical skill name -> (category, aliases/patterns, is_emerging)
SKILL_CATALOG: dict[str, tuple[SkillCategory, tuple[str, ...], bool]] = {
    # Programming Languages
    "Python": ("languages", (r"\bpython\b",), False),
    "TypeScript": ("languages", (r"\btypescript\b",), False),
    "JavaScript": ("languages", (r"\bjavascript\b", r"\bjs\b", r"\bnode\.?js\b"), False),
    "SQL": ("languages", (r"\bsql\b",), False),
    "Go": ("languages", (r"\bgolang\b", r"\bgo\s+programming\b"), False),
    "Java": ("languages", (r"\bjava\b",), False),
    "C++": ("languages", (r"\bc\+\+\b",), False),
    "Rust": ("languages", (r"\brust\b",), True),
    "Scala": ("languages", (r"\bscala\b",), False),
    "Bash": ("languages", (r"\bbash\b", r"\bshell\s+scripting\b"), False),

    # AI, ML & Generative AI Frameworks / Concepts
    "LLMs": ("ai_ml_frameworks", (r"\bllms?\b", r"\blarge\s+language\s+models?\b"), False),
    "RAG": ("ai_ml_frameworks", (r"\brag\b", r"\bretrieval[- ]augmented\s+generation\b"), True),
    "LangChain": ("ai_ml_frameworks", (r"\blangchain\b",), False),
    "LangGraph": ("ai_ml_frameworks", (r"\blanggraph\b",), True),
    "LlamaIndex": ("ai_ml_frameworks", (r"\bllamaindex\b", r"\bllama[- ]index\b"), True),
    "AI Agents": ("ai_ml_frameworks", (r"\bai\s+agents?\b", r"\bmulti[- ]agent\b", r"\bagentic\b", r"\bautonomous\s+agents?\b"), True),
    "MCP": ("ai_ml_frameworks", (r"\bmodel\s+context\s+protocol\b", r"\bmcp\b"), True),
    "Prompt Engineering": ("ai_ml_frameworks", (r"\bprompt\s+engineering\b", r"\bprompting\b"), False),
    "Fine-tuning": ("ai_ml_frameworks", (r"\bfine[- ]tuning\b", r"\blora\b", r"\bqlora\b", r"\bpeft\b", r"\brlhf\b"), True),
    "PyTorch": ("ai_ml_frameworks", (r"\bpytorch\b",), False),
    "TensorFlow": ("ai_ml_frameworks", (r"\btensorflow\b",), False),
    "Hugging Face": ("ai_ml_frameworks", (r"\bhugging\s*face\b", r"\btransformers\b"), False),
    "OpenAI API": ("ai_ml_frameworks", (r"\bopenai\b", r"\bgpt-?4\b"), False),
    "Gemini API": ("ai_ml_frameworks", (r"\bgemini\b", r"\bgoogle\s+genai\b", r"\bvertex\s+ai\b"), True),
    "Anthropic Claude": ("ai_ml_frameworks", (r"\bclaude\b", r"\banthropic\b"), True),
    "vLLM": ("ai_ml_frameworks", (r"\bvllm\b",), True),
    "Ollama": ("ai_ml_frameworks", (r"\bollama\b",), True),
    "CrewAI": ("ai_ml_frameworks", (r"\bcrewai\b",), True),
    "AutoGen": ("ai_ml_frameworks", (r"\bautogen\b",), True),
    "DSPy": ("ai_ml_frameworks", (r"\bdspy\b",), True),
    "LangSmith": ("ai_ml_frameworks", (r"\blangsmith\b",), True),
    "LLM Evaluation": ("ai_ml_frameworks", (r"\bllm\s+evals?\b", r"\bragas\b", r"\bdeepeval\b", r"\bevaluation\s+pipelines?\b"), True),
    "Guardrails": ("ai_ml_frameworks", (r"\bguardrails\b", r"\bnemo\s+guardrails\b"), True),
    "GraphRAG": ("ai_ml_frameworks", (r"\bgraphrag\b", r"\bknowledge\s+graphs?\b"), True),
    "Multimodal AI": ("ai_ml_frameworks", (r"\bmultimodal\b", r"\bvision[- ]language\b"), True),
    "Embeddings": ("ai_ml_frameworks", (r"\bembeddings?\b", r"\bsemantic\s+search\b"), False),
    "Scikit-learn": ("ai_ml_frameworks", (r"\bscikit[- ]learn\b", r"\bsklearn\b"), False),
    "NLP": ("ai_ml_frameworks", (r"\bnlp\b", r"\bnatural\s+language\s+processing\b"), False),
    "MLOps": ("ai_ml_frameworks", (r"\bmlops\b", r"\bllmops\b", r"\bmlflow\b"), True),

    # Cloud, Backend & DevOps
    "FastAPI": ("cloud_devops", (r"\bfastapi\b",), False),
    "Django": ("cloud_devops", (r"\bdjango\b",), False),
    "Flask": ("cloud_devops", (r"\bflask\b",), False),
    "Spring Boot": ("cloud_devops", (r"\bspring\s+boot\b",), False),
    "C#": ("languages", (r"(?<![A-Za-z0-9])c#(?![A-Za-z0-9])",), False),
    ".NET": ("cloud_devops", (r"(?<![A-Za-z0-9])\.net(?:\s+core)?\b",), False),
    "Docker": ("cloud_devops", (r"\bdocker\b",), False),
    "Kubernetes": ("cloud_devops", (r"\bkubernetes\b", r"\bk8s\b"), False),
    "AWS": ("cloud_devops", (r"\baws\b", r"\bamazon\s+web\s+services\b", r"\bbedrock\b", r"\bsagemaker\b"), False),
    "GCP": ("cloud_devops", (r"\bgcp\b", r"\bgoogle\s+cloud\b"), False),
    "Azure": ("cloud_devops", (r"\bazure\b",), False),
    "REST APIs": ("cloud_devops", (r"\brest\s+apis?\b", r"\brestful\b"), False),
    "CI/CD": ("cloud_devops", (r"\bci/cd\b", r"\bgithub\s+actions\b"), False),
    "Terraform": ("cloud_devops", (r"\bterraform\b",), False),
    "React": ("cloud_devops", (r"\breact(?:\.js)?\b",), False),
    "Next.js": ("cloud_devops", (r"\bnext\.js\b",), False),
    "Angular": ("cloud_devops", (r"\bangular\b",), False),
    "Vue.js": ("cloud_devops", (r"\bvue(?:\.js)?\b",), False),
    "Tailwind CSS": ("cloud_devops", (r"\btailwind(?:\s*css)?\b",), False),
    "Ray": ("cloud_devops", (r"\bray\s+serve\b", r"\bray\.io\b"), True),
    "Microservices": ("cloud_devops", (r"\bmicroservices\b",), False),
    "Linux": ("cloud_devops", (r"\blinux\b",), False),

    # Data, Vector Stores & Databases
    "Vector Databases": ("data_databases", (r"\bvector\s+databases?\b", r"\bvector\s+stores?\b"), False),
    "Pinecone": ("data_databases", (r"\bpinecone\b",), False),
    "Qdrant": ("data_databases", (r"\bqdrant\b",), True),
    "Weaviate": ("data_databases", (r"\bweaviate\b",), True),
    "ChromaDB": ("data_databases", (r"\bchromadb\b", r"\bchroma\b"), True),
    "FAISS": ("data_databases", (r"\bfaiss\b",), False),
    "pgvector": ("data_databases", (r"\bpgvector\b",), True),
    "PostgreSQL": ("data_databases", (r"\bpostgres(?:ql)?\b",), False),
    "SQLite": ("data_databases", (r"\bsqlite\b",), False),
    "MongoDB": ("data_databases", (r"\bmongodb\b",), False),
    "Redis": ("data_databases", (r"\bredis\b",), False),
    "Pandas": ("data_databases", (r"\bpandas\b",), False),
    "NumPy": ("data_databases", (r"\bnumpy\b",), False),
    "Spark": ("data_databases", (r"\bapache\s+spark\b", r"\bpyspark\b"), False),
    "Databricks": ("data_databases", (r"\bdatabricks\b",), False),
    "Apache Airflow": ("data_databases", (r"\b(?:apache\s+)?airflow\b",), False),
    "dbt": ("data_databases", (r"\bdbt\b",), False),
    "Elasticsearch": ("data_databases", (r"\belasticsearch\b", r"\bopensearch\b"), False),
    "Snowflake": ("data_databases", (r"\bsnowflake\b",), False),
    "BigQuery": ("data_databases", (r"\bbigquery\b",), False),
    "Kafka": ("data_databases", (r"\bkafka\b",), False),

    # Engineering Tools & Practices
    "Pydantic": ("tools_other", (r"\bpydantic\b",), True),
    "Git": ("tools_other", (r"\bgit\b",), False),
    "Pytest": ("tools_other", (r"\bpytest\b",), False),
    "Weights & Biases": ("tools_other", (r"\bweights\s*&\s*biases\b", r"\bwandb\b"), False),
    "GraphQL": ("tools_other", (r"\bgraphql\b",), False),
}

_COMPILED_PATTERNS: list[tuple[str, SkillCategory, list[re.Pattern[str]], bool]] = [
    (name, cat, [re.compile(pat, re.IGNORECASE) for pat in pats], emerging)
    for name, (cat, pats, emerging) in SKILL_CATALOG.items()
]

_CANONICAL_LOOKUP: dict[str, str] = {name.lower(): name for name in SKILL_CATALOG}
_SYNONYMS: dict[str, str] = {
    "llm": "LLMs",
    "large language models": "LLMs",
    "retrieval augmented generation": "RAG",
    "retrieval-augmented generation": "RAG",
    "lang graph": "LangGraph",
    "lang chain": "LangChain",
    "llama index": "LlamaIndex",
    "google cloud": "GCP",
    "amazon web services": "AWS",
    "postgres": "PostgreSQL",
    "k8s": "Kubernetes",
    "js": "JavaScript",
    "nodejs": "JavaScript",
    "node.js": "JavaScript",
    "sklearn": "Scikit-learn",
    "huggingface": "Hugging Face",
    "agents": "AI Agents",
    "agentic ai": "AI Agents",
    "multi-agent": "AI Agents",
    "model context protocol": "MCP",
    "fine tuning": "Fine-tuning",
}


def normalize_skill_name(raw_skill: str) -> str:
    """Normalize a skill string to canonical taxonomy casing if known."""
    cleaned = " ".join(raw_skill.strip().split())
    lower = cleaned.lower()
    if lower in _CANONICAL_LOOKUP:
        return _CANONICAL_LOOKUP[lower]
    if lower in _SYNONYMS:
        return _SYNONYMS[lower]
    return cleaned


def categorize_skill(skill: str) -> SkillCategory:
    """Map a skill name into one of the five market report categories."""
    canonical = normalize_skill_name(skill)
    if canonical in SKILL_CATALOG:
        return SKILL_CATALOG[canonical][0]
    lower = canonical.lower()
    for name, cat, compiled, _ in _COMPILED_PATTERNS:
        if name.lower() == lower or any(p.search(lower) for p in compiled):
            return cat
    return "tools_other"


def is_emerging_technology(skill: str) -> bool:
    """Return True if the skill is tagged as an emerging AI/engineering technology."""
    canonical = normalize_skill_name(skill)
    entry = SKILL_CATALOG.get(canonical)
    return bool(entry[2]) if entry else False


def extract_skills_from_text(text: str, extra_tags: list[str] | None = None) -> list[str]:
    """Deterministically extract canonical skills mentioned in text and tags."""
    if not text and not extra_tags:
        return []
    combined = text or ""
    found: list[str] = []
    seen: set[str] = set()

    for name, _, compiled, _ in _COMPILED_PATTERNS:
        if any(pattern.search(combined) for pattern in compiled):
            if name.lower() not in seen:
                seen.add(name.lower())
                found.append(name)

    for tag in extra_tags or []:
        norm = normalize_skill_name(tag)
        if not norm or len(norm) > 45:
            continue
        if norm in SKILL_CATALOG:
            if norm.lower() not in seen:
                seen.add(norm.lower())
                found.append(norm)
            continue
        # Check canonical patterns only (never promote generic board/job-title/company tags into skills)
        for name, _, compiled, _ in _COMPILED_PATTERNS:
            if any(pattern.search(norm) for pattern in compiled):
                if name.lower() not in seen:
                    seen.add(name.lower())
                    found.append(name)

    return found
