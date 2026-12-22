import asyncio
from collections.abc import Callable
from time import monotonic
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from app.schemas.intelligence import Run
from app.schemas.reconciliation import Snapshot

from .contracts import Answer, Citation, Claim, Intent, Question
from .provider import Guidance, interpretations
from .retrieval import Context, classify, retrieve


class State(TypedDict):
    intent: Intent
    trace: list[str]
    extended: bool


Reasoner = Callable[[Context, Intent, bool], tuple[list[Claim], list[str]]]
Validator = Callable[[Context, Intent, list[Claim], bool], list[Citation]]


async def execute(
    q: Question,
    load: Callable[[], tuple[Snapshot, Run | None]],
    reason: Reasoner,
    validate: Validator,
    save: Callable[[Answer], None],
    guidance: Guidance | None = None,
) -> Answer:
    start = monotonic()
    trace: list[str] = []
    claims: list[Claim] = []
    gaps: list[str] = []
    citations: list[Citation] = []
    context: Context
    result: Answer
    period = "Current reconciliation"
    graph = StateGraph(State)

    def step(state: State, name: str) -> State:
        trace.append(name)
        return {**state, "trace": trace.copy()}

    def interpret(state: State) -> State:
        state["intent"] = classify(q.question)
        return step(state, "intent")

    def plan(state: State) -> State:
        return step(state, "graph" if state["intent"] in ("anomaly", "relationship") else "ledger")

    def fetch(state: State) -> State:
        nonlocal context, period
        snapshot, run = load()
        context = retrieve(q, state["intent"], snapshot, run)
        if run and state["intent"] in ("anomaly", "relationship"):
            w = run.window
            period = f"{w.start} to {w.end} · baseline from {w.since} · {w.periods} prior windows"
        return step(state, "retrieve")

    def assemble(state: State) -> State:
        if len(context.refs) > 100:
            raise ValueError("Narrow scope")
        return step(state, "assemble")

    def investigate(state: State) -> State:
        nonlocal claims, gaps
        if q.action == "ask":
            claims, gaps = reason(context, state["intent"], state["extended"])
        return step(state, "reason")

    def expand(state: State) -> State:
        state["extended"] = True
        return step(state, "linked_evidence")

    def verify(state: State) -> State:
        nonlocal citations
        if claims:
            citations = validate(context, state["intent"], claims, state["extended"])
            if guidance and (
                not guidance.audit
                or any(
                    outcome in ("failed", "timeout", "unsupported")
                    for _, outcome, _ in guidance.audit
                )
            ):
                gaps.append(
                    "Optional AI guidance was unavailable or rejected. Only validated results are shown."
                )
            if guidance:
                recommendations = interpretations(context, claims, guidance)
                for recommendation in recommendations:
                    if not any(
                        c.source == recommendation.source
                        and c.references == recommendation.references
                        for c in claims
                    ):
                        raise ValueError("Invalid interpretation")
                claims.extend(recommendations)
        return step(state, "validate")

    def render(state: State) -> State:
        nonlocal result
        state = step(state, "respond")
        result = Answer(
            intent=state["intent"],
            claims=claims,
            citations=citations,
            gaps=gaps,
            period=period,
            trace=trace + ["persist"],
            provider="local + offline Groq guidance (" + guidance.model + ")"
            if guidance and any(c.kind == "interpretation" for c in claims)
            else "local",
            subject=context.focus,
            destination=context.target,
            synthetic_audit=list(guidance.audit) if guidance else [],
            status="closed"
            if q.action == "close"
            else "recorded"
            if q.action == "record"
            else "answered"
            if claims
            else "insufficient",
            elapsed_ms=int((monotonic() - start) * 1000),
        )
        return state

    def persist(state: State) -> State:
        state = step(state, "persist")
        save(result)
        return state

    graph.add_node("interpret", interpret)
    graph.add_node("plan", plan)
    graph.add_node("fetch", fetch)
    graph.add_node("assemble", assemble)
    graph.add_node("investigate", investigate)
    graph.add_node("expand", expand)
    graph.add_node("verify", verify)
    graph.add_node("render", render)
    graph.add_node("persist", persist)
    graph.add_edge(START, "interpret")
    graph.add_edge("interpret", "plan")
    graph.add_edge("plan", "fetch")
    graph.add_edge("fetch", "assemble")
    graph.add_edge("assemble", "investigate")
    graph.add_conditional_edges(
        "investigate",
        lambda state: (
            "expand"
            if state["intent"] == "trail" and not state["extended"] and context.focus
            else "verify"
        ),
        ["expand", "verify"],
    )
    graph.add_edge("expand", "investigate")
    graph.add_edge("verify", "render")
    graph.add_edge("render", "persist")
    graph.add_edge("persist", END)
    with tracing_context(enabled=False):
        try:
            async with asyncio.timeout(30):
                await graph.compile().ainvoke(
                    State(intent="unknown", trace=[], extended=False),
                    config={"recursion_limit": 14},
                )
        except (ValueError, ArithmeticError, TimeoutError):
            if "persist" in trace:
                raise
            result = Answer(
                intent="unknown",
                claims=[],
                citations=[],
                gaps=["Evidence could not be validated. Refresh or narrow the scope."],
                period=period,
                trace=trace + ["failed"],
                status="failed",
            )
            await asyncio.to_thread(save, result)
    return result
