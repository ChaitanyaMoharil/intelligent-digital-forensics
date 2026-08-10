# backend/app/fusion/correlator.py
"""
Fusion Layer — correlates Finding objects across agents by case_id + time proximity.
Groups findings that occur close together in time, likely representing the same event.
"""
from typing import List, Dict
from app.contracts.finding import Finding


def correlate(findings: List[Finding], time_window_ms: int = 5 * 60 * 1000) -> List[Dict]:
    """
    findings: all Finding objects for a case (from all agents)
    time_window_ms: findings within this window of each other are grouped (default 5 min)
    Returns: list of correlated clusters, each combining related findings across agents.
    """
    if not findings:
        return []

    timed = sorted([f for f in findings if f.timestamp_ms is not None], key=lambda f: f.timestamp_ms)
    untimed = [f for f in findings if f.timestamp_ms is None]

    clusters: List[List[Finding]] = []
    current_cluster: List[Finding] = []

    for f in timed:
        if not current_cluster:
            current_cluster = [f]
            continue
        if f.timestamp_ms - current_cluster[-1].timestamp_ms <= time_window_ms:
            current_cluster.append(f)
        else:
            clusters.append(current_cluster)
            current_cluster = [f]
    if current_cluster:
        clusters.append(current_cluster)

    for f in untimed:
        clusters.append([f])

    return [
        {
            "cluster_id": i,
            "finding_ids": [f.id for f in cluster],
            "agents_involved": list({f.agent_name for f in cluster}),
            "combined_evidence_ids": list({eid for f in cluster for eid in f.source_evidence_ids}),
            "claims": [f.claim for f in cluster],
            "avg_confidence": round(sum(f.confidence for f in cluster) / len(cluster), 3),
            "time_range_ms": [
                min((f.timestamp_ms for f in cluster if f.timestamp_ms is not None), default=None),
                max((f.timestamp_ms for f in cluster if f.timestamp_ms is not None), default=None),
            ],
        }
        for i, cluster in enumerate(clusters)
    ]