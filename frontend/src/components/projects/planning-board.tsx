"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type Idea, type ProjectDocument } from "@/lib/creator-projects";

const stages: Idea["stage"][] = ["idea", "planned", "recorded", "editing", "ready", "published"];

export function PlanningBoard({ document, change }: { document: ProjectDocument; change: (next: ProjectDocument) => void }) {
  const [title, setTitle] = useState("");
  function update(idea: Idea, patch: Partial<Idea>) { change({ ...document, ideas: document.ideas.map(item => item.id === idea.id ? { ...idea, ...patch } : item) }); }
  return <div className="space-y-6"><div><h2 className="text-xl font-semibold">From idea to upload</h2><p className="mt-1 text-sm text-muted-foreground">Keep the premise, script, and shots beside the recordings they become.</p></div>
    <form className="flex gap-3" onSubmit={event => { event.preventDefault(); if (!title.trim()) return; change({ ...document, ideas: [...document.ideas, { id: crypto.randomUUID(), title: title.trim(), stage: "idea", outline: "", shot_list: "" }] }); setTitle(""); }}><Input aria-label="New idea" placeholder="What do you want to make?" value={title} maxLength={255} onChange={event => setTitle(event.target.value)} /><Button disabled={!title.trim()}>Add idea</Button></form>
    <div className="grid gap-3 sm:grid-cols-3 xl:grid-cols-6">{stages.map(stage => <div key={stage} className="rounded-xl border bg-card p-3"><h3 className="mb-3 text-sm font-semibold capitalize">{stage} <span className="text-muted-foreground">{document.ideas.filter(idea => idea.stage === stage).length}</span></h3>{document.ideas.filter(idea => idea.stage === stage).map(idea => <a key={idea.id} href={`#idea-${idea.id}`} className="mb-2 block break-words rounded-lg bg-muted/60 p-3 text-sm hover:bg-muted">{idea.title}</a>)}</div>)}</div>
    {document.ideas.map(idea => <article id={`idea-${idea.id}`} key={idea.id} className="scroll-mt-20 space-y-4 rounded-xl border bg-card p-5"><div className="flex flex-wrap items-center justify-between gap-3"><h3 className="font-semibold">{idea.title}</h3><select aria-label={`Stage for ${idea.title}`} className="h-9 rounded-md border bg-background px-3 text-sm capitalize" value={idea.stage} onChange={event => update(idea, { stage: event.target.value as Idea["stage"] })}>{stages.map(stage => <option key={stage} value={stage}>{stage}</option>)}</select></div><label className="grid gap-2 text-sm">Outline / script<textarea className="min-h-36 rounded-md border bg-background p-3" value={idea.outline} onChange={event => update(idea, { outline: event.target.value })} placeholder="Opening hook, setup, main moments, ending…" /></label><label className="grid gap-2 text-sm">Shot list<textarea className="min-h-24 rounded-md border bg-background p-3" value={idea.shot_list} onChange={event => update(idea, { shot_list: event.target.value })} placeholder="Gameplay, facecam reactions, thumbnail frame…" /></label></article>)}
  </div>;
}
