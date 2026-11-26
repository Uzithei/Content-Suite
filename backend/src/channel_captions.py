"""Apply explicit creator corrections to a copy of an editable transcript."""

import unicodedata

from .caption_templates import get_template
from .creator_projects import ChannelProfile, normalize_glossary_term as normalized
from .editor_document import CaptionStyle, EditDocument, Word


def apply_channel(document: EditDocument, profile: ChannelProfile) -> tuple[EditDocument, list[dict]]:
    result = document.model_copy(deep=True)
    aliases = sorted([(normalized(alias), replacement) for alias, replacement in profile.glossary.items()], key=lambda item: len(item[0].split()), reverse=True)
    words = sorted(result.words, key=lambda word: word.start)
    corrected, changes = [], []
    index = 0
    while index < len(words):
        matched = False
        for alias, replacement in aliases:
            group = []
            for count in range(1, len(alias.split()) + 1):
                candidate = words[index:index+count]
                if len(candidate) != count or any(candidate[i+1].start - candidate[i].end > 0.75 for i in range(len(candidate)-1)):
                    break
                if normalized(" ".join(word.text for word in candidate)) == alias:
                    group = candidate
                    break
            if not group:
                continue
            before = " ".join(word.text for word in group)
            suffix = ""
            for char in reversed(group[-1].text.rstrip()):
                if unicodedata.category(char)[0] not in "PS":
                    break
                suffix = char + suffix
            prefix = ""
            for char in group[0].text.lstrip():
                if unicodedata.category(char)[0] not in "PS":
                    break
                prefix += char
            after = (prefix if prefix and not replacement.lstrip().startswith(prefix) else "") + replacement.strip() + (suffix if suffix and not replacement.rstrip().endswith(suffix) else "")
            updated = Word.model_validate({**group[0].model_dump(), "end": group[-1].end, "text": after, "highlight": any(word.highlight for word in group)})
            corrected.append(updated)
            if before != after:
                changes.append({"before": before, "after": after, "start": group[0].start, "end": group[-1].end})
            index += count; matched = True
            break
        if not matched:
            corrected.append(words[index]); index += 1
    result.words = corrected
    template = get_template(profile.caption_template)
    # Keep the creator's chosen size and placement; update the named look and
    # channel accent, which are independent of the underlying word timings.
    result.captions = CaptionStyle.model_validate({
        **result.captions.model_dump(), "template": profile.caption_template,
        "accent": profile.brand_color, "font": template.get("font_family", "Poppins-ExtraBold"),
        "color": template.get("font_color", "#FFFFFF"), "uppercase": bool(template.get("uppercase", False)),
        "karaoke": template.get("animation") == "karaoke", "background": bool(template.get("background", False)),
    })
    return result, changes
