from src.channel_captions import apply_channel, normalized
from src.creator_projects import ChannelProfile
from src.editor_document import EditDocument


def doc(words):
    return EditDocument(segments=[{"id": "segment", "start": 0, "end": 30}], words=[{"id": f"word-{i}", "start": start, "end": end, "text": text} for i, (start, end, text) in enumerate(words)])


def test_corrects_names_without_changing_original_or_word_timing():
    original = doc([(1, 1.5, "Zeram,"), (1.6, 2, "laughed.")])
    result, changes = apply_channel(original, ChannelProfile(glossary={"zeram": "Zerum"}, brand_color="#abcdef"))
    assert result.words[0].text == "Zerum,"
    assert result.words[0].start == 1 and result.words[0].end == 1.5
    assert result.captions.accent == "#abcdef"
    assert original.words[0].text == "Zeram,"
    assert changes[0]["before"] == "Zeram,"


def test_phrase_corrections_preserve_span_and_prefer_longest_match():
    result, changes = apply_channel(doc([(1, 1.5, "gta"), (1.6, 2, "six!")]), ChannelProfile(glossary={"gta": "GTA", "gta six": "GTA 6"}))
    assert len(result.words) == 1
    assert result.words[0].text == "GTA 6!"
    assert (result.words[0].start, result.words[0].end) == (1, 2)
    assert len(changes) == 1


def test_does_not_correct_substrings_or_across_long_silences():
    result, changes = apply_channel(doc([(1, 1.2, "catastrophe"), (2, 2.5, "gta"), (12, 12.5, "six")]), ChannelProfile(glossary={"cat": "dog", "gta six": "GTA 6"}))
    assert not changes
    assert [word.text for word in result.words] == ["catastrophe", "gta", "six"]


def test_hindi_vowels_are_preserved_and_not_treated_as_punctuation():
    assert normalized("कला") != normalized("काला")
    original = doc([(1, 2, "कला")])
    result, _ = apply_channel(original, ChannelProfile(glossary={"कला": "काला"}))
    assert result.words[0].text == "काला"
