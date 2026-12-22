# ADR-003 — Supabase Auth and PostgreSQL RLS

Accepted foundation

## Context

One identity may participate in several firms.

## Problem

Session validity alone cannot authorize a tenant.

## Options evaluated

Auth plus RLS, custom password service, client-only route gating.

## Decision

Use cookie-based SSR, online getUser checks, asymmetric API verification and caller-scoped database requests.

## Reasons

Managed identity avoids storing passwords. Current membership checks reflect revocation even before JWT expiry.

## Trade-offs

Auth lookups cost a network hop. Cached keys and issued tokens have a revocation window.

## When to revisit

Enterprise SSO, step-up authentication or immediate session revocation becomes mandatory.
