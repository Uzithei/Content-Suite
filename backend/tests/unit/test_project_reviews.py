from copy import deepcopy

import pytest

from src.project_reviews import ReviewApproval, approved_segments, transcript_cues


def checkpoint():
    return {"review": {"offset": 360, "duration": 90, "segments": [{"start_time": "06:25", "end_time": "06:55", "keep_ranges": [[385, 415]], "hook_start_time": "06:25", "workflow_meta": {"moment_detection": {"focus_seconds": 395, "evidence": [{"at": 395}]}}}]}, "transcript_data": {"words": [{"start": 35000, "end": 36000, "text": "Payoff"}, {"start": 37000, "end": 38000, "text": "Reaction"}]}}


def test_review_uses_original_clock_and_approval_returns_excerpt_clock():
    payload = checkpoint()
    original = deepcopy(payload)
    result = approved_segments(payload, ReviewApproval(cuts=[{"index": 0, "start": 390, "end": 410}]))
    assert result[0]["keep_ranges"] == [[30, 50]]
    assert result[0]["source_ranges"] == [[30, 50]]
    assert result[0]["text"] == "Payoff Reaction"
    assert "hook_start_time" not in result[0]
    assert result[0]["workflow_meta"]["moment_detection"]["evidence"][0]["at"] == 35
    assert payload == original
    cues = transcript_cues(payload)
    assert cues[0]["start"] == 395


@pytest.mark.parametrize("cuts", [[{"index": 0, "start": 350, "end": 390}], [{"index": 0, "start": 440, "end": 460}], [{"index": 5, "start": 390, "end": 410}], [{"index": 0, "start": 390, "end": 410}] * 2])
def test_invalid_cut_does_not_change_checkpoint(cuts):
    payload = checkpoint()
    original = deepcopy(payload)
    with pytest.raises(ValueError):
        approved_segments(payload, ReviewApproval(cuts=cuts))
    assert payload == original


def test_review_cannot_approve_nonfinite_or_empty_ranges():
    for end in [float('nan'), float('inf'), 390, 390.5, 600]:
        with pytest.raises(ValueError):
            ReviewApproval(cuts=[{'index': 0, 'start': 390, 'end': end}])


def test_approved_review_displays_the_actual_cut_not_the_original_suggestion():
    from src.project_reviews import visible_review
    payload = checkpoint()
    payload.update(review_approved=True, review_cuts={'cuts':[{'index':0,'start':390,'end':410}]})
    shown = visible_review(payload)
    assert shown['segments'][0]['source_ranges'] == [[390,410]]
    assert shown['segments'][0]['start_time'] == '06:30'
    assert payload['review']['segments'][0]['start_time'] == '06:25'


def test_saved_review_reuses_only_the_exact_owned_excerpt(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from src.project_reviews import saved_review_source
    from src.youtube_source import TimeMap, TimeSpan, save_time_map
    import src.config
    monkeypatch.setattr(src.config, "get_config", lambda: SimpleNamespace(local_only=True, temp_dir=str(tmp_path)))
    # directed_source imports get_config directly.
    monkeypatch.setattr("src.directed_source.get_config", src.config.get_config)
    path = tmp_path / "directed-sources" / "demo" / "source.mp4"
    path.parent.mkdir(parents=True); path.write_bytes(b"demo")
    save_time_map(path, TimeMap((TimeSpan(360, 450, 0),)))
    payload = {**checkpoint(), "review_media": str(path)}
    options = SimpleNamespace(directed=True, focus_seconds=395)
    assert saved_review_source(payload, options) == (path, (360, 450))
    save_time_map(path, TimeMap((TimeSpan(350, 440, 0),)))
    with pytest.raises(ValueError, match="does not match"):
        saved_review_source(payload, options)
    assert saved_review_source({**payload, "review_media": str(tmp_path / "elsewhere.mp4")}, options) is None
