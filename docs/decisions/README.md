# Architecture Decision Records (ADRs)

Important architectural, security, schema, and tooling decisions for Tracewise are recorded in this directory so contributors understand **why** the codebase is structured the way it is.

## Conventions

- Number ADRs sequentially: `ADR-0001-short-kebab-title.md`, `ADR-0002-...`.
- Keep each ADR concise and focused on one coherent decision.
- Do not include private maintainer notes or secrets in ADRs.

## ADR Template

```markdown
# ADR-XXXX: <Title>

- **Status:** Proposed | Accepted | Superseded
- **Date:** YYYY-MM-DD

## Context
What problem or constraint prompted this decision?

## Decision
What was decided?

## Alternatives Considered
What other options were evaluated and why were they not chosen?

## Consequences
What trade-offs, invariants, or follow-up requirements follow from this decision?
```

## Index

- [ADR-0001: Pre-LLM Deterministic Foundation, MIT License, and Core Stack](ADR-0001-pre-llm-foundation-and-tech-stack.md)
- [ADR-0002: Post-M8 AI Architecture, BYOK Security, and Provider Strategy](ADR-0002-post-m8-ai-architecture-and-security.md)
