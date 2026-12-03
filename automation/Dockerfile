FROM node:22-bookworm-slim
ARG CLAUDE_VERSION=2.1.318
ARG CODEX_VERSION=0.155.1
ARG AGENT_UID=1000
ARG AGENT_GID=1000
RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates ripgrep \
    && rm -rf /var/lib/apt/lists/* \
    && npm install --global @anthropic-ai/claude-code@${CLAUDE_VERSION} @openai/codex@${CODEX_VERSION} \
    && npm cache clean --force \
    && groupmod -o -g ${AGENT_GID} node \
    && usermod -o -u ${AGENT_UID} -g ${AGENT_GID} node \
    && chown -R ${AGENT_UID}:${AGENT_GID} /home/node
USER node
WORKDIR /work
