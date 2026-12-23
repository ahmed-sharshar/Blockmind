"""
BLOCKMIND: shared package for the benchmark.

config           paths, the material catalogue, credentials
hierarchy        catalogue loading with explicit field selection
human_benchmark  Stage 1 points: dataset, rendering, catalogue physics
level2           Stage 2 walks: dataset, prompts, rendering, runner, scoring, ray test
openai_compat_client, provider_clients   model clients (local servers; Anthropic, OpenAI, Google)
"""

__version__ = "3.0.0"

from . import config, hierarchy  # noqa: F401
