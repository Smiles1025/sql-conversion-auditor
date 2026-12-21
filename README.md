# SQL-to-Natural-Language Conversion Auditor

> **Deterministic SQL AST auditing (`sqlglot`) + structured AI translation (`Pydantic`/OpenAI) that converts legacy HCM/Payroll SQL scripts into stakeholder-ready plain-English audit reports—flagging cutover, join-logic, and tax-compliance risks before go-live.**

## Why I Built This
In enterprise payroll and HCM migrations, cutovers rarely fail because developers can't write SQL—they fail because **Payroll, Tax, and Compliance stakeholders can't read 400 lines of legacy T-SQL to sign off on business rules before go-live.**

Relying purely on an LLM to "explain SQL" introduces hallucination risk. This proof-of-concept pairs a **deterministic Abstract Syntax Tree (AST) parser** with **structured AI orchestration** so that every table, filter, join risk, and hardcoded tax threshold is extracted mathematically first, and translated into plain English second.

## Architecture
```text
Legacy T-SQL Script
       │
       ▼
[1. Deterministic AST Layer — sqlglot]
  • Extracts target & source tables
  • Captures WHERE filters
  • Flags migration risks (NOLOCK dirty reads, LEFT JOIN traps, hardcoded tax caps)
       │
       ▼
[2. AI Translation Layer — OpenAI + Pydantic]  *(includes offline deterministic fallback)*
  • Enforces strict structured output schema
  • Translates technical logic into Payroll/Tax business English
  • Generates exact pre-cutover sign-off questions
       │
       ▼
Stakeholder-Ready Audit Artifact (`AUDIT_REPORT.md`)