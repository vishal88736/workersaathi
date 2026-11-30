"""Verify that the .env file is loaded and API keys are present."""

from dotenv import load_dotenv
import os

load_dotenv()

wispr_key = os.getenv("WISPR_FLOW_API_KEY")
llm_key = os.getenv("LLM_API_KEY")
embed_key = os.getenv("EMBEDDING_API_KEY") or os.getenv("OPENROUTER_API_KEY")

print("Wispr Flow API key loaded:", bool(wispr_key))
print("LLM API key loaded       :", bool(llm_key and not llm_key.startswith("<")))
print("Embedding API key loaded :", bool(embed_key and not embed_key.startswith("<")))
