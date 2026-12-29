#!/bin/bash
# The untrained 1.5B model in the same agent, on the same 240 resumes. Ollama forces its reply into the right JSON shape,
# because an untrained model is never told the shape in the prompt.
set -e
apt-get -qq install -y zstd > /dev/null 2>&1; curl -fsSL https://ollama.com/install.sh | sh > /dev/null 2>&1
export OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_NUM_PARALLEL=4 LLM_BASE_URL=http://127.0.0.1:11434/v1 LLM_MODEL=qwen2.5:1.5b
nohup ollama serve > /dev/null 2>&1 & sleep 6
ollama pull $LLM_MODEL > /dev/null 2>&1
for split in test fresh; do python -m agent.evaluate --split $split --agent-only --name finetune_before_$split; done
