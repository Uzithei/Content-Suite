# Creator projects

Open **Projects** in the sidebar. **Generations** retains the existing job and clip history. A project groups multiple recording references, reviewed moments, generation jobs, planning notes, channel settings, publications, and observed results.

## Make a reel from a project

1. Create a project and add a recording URL or upload a video under **Sources**, or reuse a generation you already own.
2. Under **Moments**, bookmark the setup and payoff using `m:ss` or `h:mm:ss`. Describe the intended reel and choose speech, visuals, either, or agreement between both detectors.
3. Preview the source inside the project; local recordings also have a **Bookmark playhead** control. Save bookmarks, write the intention, and accept the moment. **Make reel** saves the project and starts the bounded local pipeline. The bookmark is a review range; the detector chooses a cut around its focus. Adjust the final cut in the existing editor.
4. Follow the linked generation under **Sources** for logs, transcription progress, and completed clips.

Project changes use an explicit **Save changes** button. Conflicting edits return a reload message while keeping the local edits visible. Export metadata before reloading if you need to retain that draft. Removed generation links are detached on read; notes, publication copy, and recorded results remain available.

## Review before rendering

Use **Analyse before rendering** on a bookmarked moment to run the bounded local speech/visual pipeline and stop before rendering. Follow analysis progress and read the analysed transcript below the bookmarks. Search for a phrase and click a passage to seek to it. Times refer to the original recording; the preview plays only the downloaded/extracted section.

Choose the candidate cuts to keep and adjust their start/end within that section. **Approve selected cuts and render** freezes those boundaries and queues the existing render worker, reusing transcription and analysis. The same request can retry a queue failure without approving a different cut. After rendering, make further changes in the editor. A detector that finds no supported candidate still reports that failure rather than suggesting an unrelated moment.

## Assemble a longer video

Under **Assembly**, create a sequence, add 2–20 saved project clips, choose generated or specific completed editor versions, arrange the order, and label the chapters. Save the project to retain this draft. Prepare the first clip in the editor once before starting assembly.

Assembly fits each selected version inside a landscape, vertical, or square frame and processes one input at a time. It preserves already-rendered captions and effects; these are baked into the new recording. The finished video becomes a new project recording and generation, so it can be trimmed, repurposed, and packaged without uploading it again. It does not replace the original clips. Use **Refresh project** after the job completes to load the new source and generation.

Chapter timestamps are calculated from the normalized media durations. Copy them from the assembly job; publishing packages for the original assembled clip also include `chapters.txt`. A later editor export may change timing, so its package does not reuse potentially stale chapter timestamps. Assembly currently supports local media and up to two hours of selected footage.

## Bring in recording folders

**Sources → Import from a recording folder** connects a folder explicitly selected on this computer. The folder path is stored privately in the local database and is excluded from project metadata exports. Cloud-sync folders and symlinks are rejected. Scanning stays within the chosen directory.

Files must be unchanged for one minute before import. Import one recording or the next ten ready files. The copy is streamed and hashed, checked for changes during copying, and deduplicated through the existing upload store. Originals are never moved or removed. The optional 15-second refresh only scans while that project page stays open; importing remains an explicit action. Disconnecting a folder preserves recordings already imported into the project.

## Channel captions

**Channel** stores a caption look, brand accent, spoken and writing languages, and a glossary of exact mishearings and preferred spellings. Save a named preset to reuse it in another project. Presets are private to the workspace owner.

New project reels use the caption template. For local Whisper recognition, choose **Spoken language** and save the project before generating. Use Hindi as a starting point for Hindi/Hinglish streams, an explicit language for known speech, or automatic detection. Recognition preserves speech; it does not translate it. **Use workspace setting** captures the current workspace language when the job is queued. Retries and original-source edits retain that captured choice even if the project or workspace changes later. Different language/model settings use separate transcripts, including when projects share a recording. Existing generations are unchanged.

**Writing language** separately guides local publication descriptions. Language choices are included in reusable channel presets.

For an existing clip, prepare it in the editor, then choose **Review caption changes** in the project. Review the before/after text and apply it to the editor draft. Corrections preserve timing, match whole terms, support phrases, and do not rewrite the raw transcription cache. A draft changed in another tab must be reviewed again. Export the corrected draft before selecting it for publication.

## Prepare an upload

**Publishing** holds editable titles, descriptions, manual status, and a calendar. Choose a project clip and either its generated file or a particular completed editor export. The selected version is explicit; unsaved editor changes are not packaged.

The thumbnail studio uses a paused video frame or a numeric frame time. Choose full-frame fit or a landscape crop, text and an accent, then a classic hook, split reaction, top headline or minimal-caption template. Channel presets remember the default template for new publications. Preview and download the resulting 1280 × 720 JPEG.

**Cut out a subject** opens the chosen frame. Click around a face, character or object in order, then **Apply cutout**. Undo individual points or clear the outline; keyboard users can move the cursor with arrow keys and add points with Enter. Adjust the subject's size and position, with an optional brand-color outline. The trace is manual and uses no additional model. Changing the source frame or fit/crop layout clears it so an outline cannot silently target a different subject. Preview again to see changes. Saved projects, backups and publishing packages retain the complete design.

**Download publishing package** produces a ZIP with the selected MP4, thumbnail, title, description, transcript, and publication metadata. Editor exports with timed words also include SRT subtitles mapped to the edited clip order. Packaging currently supports local media up to 2 GB. Dates are reminders; packages do not schedule or upload to external platforms.

## Record results

**Results** accepts views, likes, comments, and average watch time, with opening-hook and version labels. Export the CSV template, fill it in, then import it. Imports are atomic: malformed numbers, duplicate publications, unknown references, or stale revisions leave saved results unchanged. Blank metric cells preserve existing values; zero is a valid observation.

Compare results over equivalent observation periods. The table reports observed counts and `(likes + comments) / views`, not a causal claim or an estimated virality score.

## Back up and restore a project

**Back up media** saves pending project changes and builds a local ZIP containing imported recordings, locally captured source sections and their timing data, generated clips, prepared editor media, drafts, retained drafts, music, completed export versions, and project planning/publishing settings. Online VODs remain URL references with any captured sections; this does not download whole streams. Models, credentials, sharing tokens, and recording-folder connections are excluded.

Wait for generation and editor jobs to finish before backing up. If an online clip has neither a captured source nor a prepared editor draft, open it in the editor first. Backups are limited to 8 GB of media. Keep enough disk space for the ZIP; restoration temporarily needs space for both the received archive and its extracted media.

On **Projects**, choose **Restore backup** and select an unmodified ContentSuite backup ZIP. Restoration verifies file checksums and media, creates a separate project, and remaps its recording, generation, clip and export references together. Existing projects stay intact. Saved publication versions and assembly entries retain their selected outputs, and prepared drafts can be edited and exported locally with their music. A reviewed excerpt retains its transcript and original timestamps for later approval.

The workspace keeps generated backup ZIPs until you remove expired packages in Settings. Save the downloaded ZIP somewhere you control. **Export metadata / Import project** remains a smaller planning-only option and requires any linked generations to exist in the same workspace.

## Storage and local AI

Project documents and channel presets live in PostgreSQL. Recording URLs refer to existing import/cache machinery. Metadata exports contain references and project settings, not source video files, model weights, or editor-session backups. Importing a metadata file with linked jobs requires those jobs to remain available to the same owner.

With `LOCAL_WORKSPACE=true`, creation validates local Whisper, Ollama, and direct yt-dlp settings. Gameplay processing, local project-copy drafting, and local editor planning share a process-safe inference lease. Installed model metadata is checked before sending transcript content through local project tools; cloud models and hosted fallback are rejected. Ollama post-copy generation also works when selected as the configured LLM outside local-workspace mode.

The implementation roadmap and outstanding work are tracked in [the creator suite plan](creator-suite-plan.md).

## Check local readiness

**Settings → Local workspace health** checks the worker heartbeat, FFmpeg caption support, cached Whisper weights, and each configured local Ollama model. It also shows free disk space and storage by category without loading model weights. **Remove expired packages and backups** removes generated publishing ZIP/JPEG files and completed workspace backup ZIPs older than seven days. Downloaded copies, source recordings, clips, restored project media, and editor sessions are retained.

## Edit gaming reactions

Open a clip in the editor and choose **Framing**. **Independent facecam** crops a camera region from the original recording and places it separately over gameplay. Click the source preview or use the crop sliders, then expand the position controls to move and resize the overlay. Enabling it switches an automatic layout to the full source. It does not remove a camera already baked into that recording.

**Timed zooms** adds a two-second punch-in at the playhead. Adjust its start, end, zoom and focus. Cues cannot overlap and follow source time, so trims and replays carry them along. Dragging gameplay during a cue adjusts that cue's focus; outside a cue it adjusts the base framing. Facecam placement remains independent.

For **Instant replay**, put the playhead at the end of the moment and choose how many preceding seconds to repeat. The editor inserts that range immediately and resumes the rest of the cut, including its audio and captions. Undo, timeline trim and removal remain available. Saved drafts retain all of these controls; both browser and background exports use them.

For a longer video with different facecam layouts, export each clip and select those saved versions in the project's **Assembly** section. The older same-generation draft-combine command uses the first clip's style and directs independent-facecam edits to saved-version assembly instead of dropping their layouts.

## Add local music

In the clip editor, choose **Audio → Music bed** and import a WAV, MP3, FLAC, Ogg/Opus, M4A or AAC file (up to 50 MB and 10 minutes). Imports are decoded locally to stereo audio and scoped to that clip's editor session. No music service or paid provider is contacted.

Choose the music volume, source start offset, looping and fade lengths. A nonlooping track fades at its own end if it is shorter than the edit; a looping track repeats from the chosen offset. Removing music changes the draft and remains undoable.

**Lower music during speech** follows timed transcript words, whether captions are visible or hidden. The speech level is a percentage of the music volume: 25% at an 18% music volume plays at 4.5% during speech. It eases down just before speech, holds through short phrase gaps, and eases back up afterwards. Cuts and replays carry these timings along. Muting the original audio or setting its volume to zero disables speech ducking while keeping the music audible. Clips without a source audio track can still use music.

Preview and both export modes use the same timing and mixing rules. To assemble clips with different music choices, export them first and select the saved versions in **Assembly**. Imported tracks are local editor assets; the current metadata-only project export does not include them.
