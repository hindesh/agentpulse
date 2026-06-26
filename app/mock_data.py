"""
Canned queries, responses, tool traces, and judge scores for simulated mode.
One deliberately low score (2/5) is included to show the judge catches bad responses.
"""

MOCK_EXAMPLES = [
    {
        "id": "mock-001",
        "keywords": ["latency", "p99", "slow", "response time", "performance"],
        "query": "Why is our API showing high P99 latency?",
        "response": (
            "Based on the metrics I retrieved, your P99 API latency spiked to 2.3s "
            "starting at 14:22 UTC today — up from a baseline of 180ms. The root cause "
            "appears to be a downstream dependency: the `user-profile-service` is returning "
            "503 errors on ~12% of requests, causing retries that inflate tail latency. "
            "Recommend: (1) add a circuit breaker around user-profile-service calls, "
            "(2) check if a recent deploy (14:15 UTC, commit a3f9c2b) introduced a regression, "
            "(3) temporarily increase the timeout threshold to avoid cascading failures."
        ),
        "tool_calls": [
            {
                "tool": "metrics_lookup",
                "input": {"metric": "api.latency.p99", "window": "1h"},
                "output": {"p99_ms": 2318, "baseline_ms": 182, "spike_start": "14:22 UTC"},
                "latency_ms": 210,
            },
            {
                "tool": "dependency_health_check",
                "input": {"service": "user-profile-service"},
                "output": {"status": "degraded", "error_rate": 0.12, "last_deploy": "14:15 UTC"},
                "latency_ms": 145,
            },
        ],
        "judge_score": 5,
        "judge_justification": "Response is highly relevant, identifies root cause with specific evidence, and provides actionable remediation steps.",
    },
    {
        "id": "mock-002",
        "keywords": ["error rate", "errors", "5xx", "exceptions", "failures"],
        "query": "What's causing the elevated error rate in production?",
        "response": (
            "The error rate query shows a 4.7% 5xx error rate on the `/checkout` endpoint "
            "over the past 30 minutes. Log analysis reveals the pattern: "
            "`NullPointerException` in `PaymentProcessor.validate()` — triggered when the "
            "promo code field is empty (not null). This affects ~23% of checkout attempts. "
            "Immediate fix: add a null-check guard before the validator. Longer term, "
            "consider adding contract tests for optional fields."
        ),
        "tool_calls": [
            {
                "tool": "log_search",
                "input": {"service": "checkout-api", "level": "ERROR", "window": "30m"},
                "output": {
                    "top_error": "NullPointerException in PaymentProcessor.validate()",
                    "count": 847,
                    "affected_endpoint": "/checkout",
                },
                "latency_ms": 320,
            },
        ],
        "judge_score": 4,
        "judge_justification": "Correct diagnosis with specific code-level evidence. Loses one point for not quantifying revenue impact of the checkout failures.",
    },
    {
        "id": "mock-003",
        "keywords": ["memory", "oom", "out of memory", "heap", "ram", "gc"],
        "query": "Is there a memory leak in the worker service?",
        "response": (
            "Memory usage in `worker-service` has grown from 512MB to 1.8GB over the last "
            "6 hours without any corresponding traffic increase — a strong signal of a leak. "
            "The GC log shows frequent full-GC pauses (every ~8 min) but heap is never "
            "fully reclaimed. The leak likely stems from the task queue accumulating "
            "unprocessed items in memory. Recommend: (1) add a dead-letter queue for "
            "stuck tasks, (2) profile with async-profiler targeting the queue consumer thread, "
            "(3) rolling restart as a short-term mitigation."
        ),
        "tool_calls": [
            {
                "tool": "metrics_lookup",
                "input": {"metric": "worker.heap_used_mb", "window": "6h"},
                "output": {"current_mb": 1842, "baseline_mb": 512, "trend": "monotonic_increase"},
                "latency_ms": 190,
            },
            {
                "tool": "log_search",
                "input": {"service": "worker-service", "pattern": "GC", "window": "6h"},
                "output": {"gc_full_count": 47, "avg_pause_ms": 1200, "heap_reclaim_pct": 8},
                "latency_ms": 255,
            },
        ],
        "judge_score": 5,
        "judge_justification": "Comprehensive analysis with quantified evidence, likely root cause, short-term and long-term recommendations.",
    },
    {
        "id": "mock-004",
        "keywords": ["deploy", "deployment", "rollback", "release", "version"],
        "query": "Should we rollback the latest deployment?",
        "response": (
            "The latest deployment (v2.4.1, deployed 22 minutes ago) correlates with a "
            "3x increase in error rate and a 40% drop in successful transactions. "
            "I recommend initiating a rollback to v2.4.0 immediately. The change log "
            "shows v2.4.1 touched the payment flow — high-risk surface area. Rollback "
            "should restore stability within 2–3 minutes."
        ),
        "tool_calls": [
            {
                "tool": "deployment_info",
                "input": {"environment": "production"},
                "output": {"current_version": "v2.4.1", "deployed_at": "22m ago", "previous_version": "v2.4.0"},
                "latency_ms": 98,
            },
        ],
        "judge_score": 2,
        "judge_justification": "Recommendation is directionally reasonable but lacks depth: doesn't check whether the error spike predates the deploy, doesn't confirm the rollback plan with stakeholders, and doesn't suggest a canary re-deploy for root cause analysis. Could cause unnecessary rollback if correlation is coincidental.",
    },
    {
        "id": "mock-005",
        "keywords": ["cpu", "throttling", "compute", "utilization", "capacity"],
        "query": "Are we experiencing CPU throttling on the API pods?",
        "response": (
            "Yes — CPU throttling is confirmed on 3 of 5 `api-gateway` pods. Average "
            "throttling ratio is 68%, meaning pods are being starved of CPU for 68% of "
            "their requested time. The pods are configured with a 500m CPU limit, but "
            "current usage spikes to 1.2 cores during peak traffic (13:00–15:00 UTC). "
            "Recommended actions: (1) increase CPU limit to 1.5 cores, "
            "(2) add a horizontal pod autoscaler targeting 60% CPU utilization, "
            "(3) review whether any recent change increased compute demand."
        ),
        "tool_calls": [
            {
                "tool": "metrics_lookup",
                "input": {"metric": "k8s.cpu.throttle_ratio", "service": "api-gateway"},
                "output": {"throttle_ratio": 0.68, "affected_pods": 3, "total_pods": 5},
                "latency_ms": 175,
            },
            {
                "tool": "metrics_lookup",
                "input": {"metric": "k8s.cpu.usage_cores", "service": "api-gateway", "window": "24h"},
                "output": {"current_cores": 1.2, "limit_cores": 0.5, "peak_window": "13:00-15:00 UTC"},
                "latency_ms": 160,
            },
        ],
        "judge_score": 4,
        "judge_justification": "Accurate identification of throttling with concrete metrics and actionable fixes. Minor gap: doesn't estimate traffic growth trend to right-size the new limit more precisely.",
    },
]

DEFAULT_MOCK_RESPONSE = (
    "I've analyzed the available metrics and logs. No critical anomalies were detected "
    "in the current observation window. All services appear to be operating within normal "
    "thresholds. If you have a specific metric or service in mind, try asking about "
    "latency, error rates, memory, CPU, or recent deployments."
)

# Quick lookup by ID for observability module
MOCK_BY_ID = {ex["id"]: ex for ex in MOCK_EXAMPLES}
