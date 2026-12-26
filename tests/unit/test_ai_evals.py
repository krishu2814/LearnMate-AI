import pytest

from evals.run_evals import run_all_evals


@pytest.mark.asyncio
async def test_ai_evaluation_benchmarks_meet_thresholds():
    report = await run_all_evals()
    assert report.rag_recall_at_3_pct == 100.0
    assert report.rag_mean_faithfulness >= 0.75
    assert report.semantic_cache_pair_accuracy_pct == 100.0
    assert report.schema_compliance_pct == 100.0
    assert report.code_review_calibration_pct == 100.0
    assert report.voice_barge_in_success_pct == 100.0
    assert report.voice_p95_mouth_to_ear_ms > 0
