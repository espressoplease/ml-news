*From [ML News](https://mlnews.fyi) · Made with [SmallDocs](https://smalldocs.org) — the all-in-one document format for LLMs. Ask your agent: "sdoc me a ..."*

# CertMem — Simple Visual Explainer

~~~slide
@extends cover
#eyebrow: ML NEWS · PAPER EXPLAINER
#title: CertMem: Memory That Knows When It's Unsure
#subtitle: Stopping AI agents from guessing when saved memories contradict each other
#meta: Enhao Huang et al. · arXiv:2612.24625 · 5-slide visual guide
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | In ML, agents use **Long-Term Memory** across weeks
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | After each chat, the agent extracts key facts and saves them for future sessions.

r 1.2 3.5 3.4 2.2 #chat stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Week 1–4 Chats**

  User shares prefs & plans
cyl 6.3 3.4 3.4 2.4 #mem fill=#f1f5f9 stroke=#94a3b8 strokeWidth=0.02 align=center valign=center |
  **Memory Store**

  Saved facts
r 11.4 3.5 3.4 2.2 #reply fill=#172038 color=#ffffff align=center valign=center |
  **Week 5 Reply**

  Recalls facts to answer

a @chat.right @mem.left stroke=#64748b strokeWidth=0.03
a @mem.right @reply.left stroke=#172038 strokeWidth=0.04

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Used when an assistant works with you over days or months and can't fit everything in one prompt.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | The catch: **real memories conflict and go stale**
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | Normal agent memory forces a single winner — so it guesses with false confidence.

r 1.2 3.2 4.4 1.3 #f1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Note A:** "Team uses AWS" (undated)
r 1.2 4.8 4.4 1.3 #f2 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Note B:** "Migrated to GCP?" (rumor)
r 1.2 6.4 4.4 1.3 #f3 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center | **Note C:** "Deploy script needs AWS"

r 7.8 4.3 7.0 2.1 #bad fill=#fee2e2 stroke=#fca5a5 strokeWidth=0.02 align=center valign=center |
  **Standard Memory Picks 1 Winner**

  Answers confidently even when evidence conflicts

a @f1.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @f2.right @bad.left stroke=#dc2626 strokeWidth=0.03
a @f3.right @bad.left stroke=#dc2626 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Overwriting old facts or letting the LLM pick at read time silently hallucinates when order is unclear.
~~~

~~~slide
grid 16 9
r 1 0.6 14 0.9 text=subtitle align=left valign=center | This paper's twist: **"Certain Answers"** from databases
r 1 1.7 14 0.8 text=body color=#475569 align=left valign=top | CertMem keeps every valid version and only commits when ALL valid timelines agree.

r 1.0 3.4 4.0 2.5 #v1 stroke=#cbd5e1 strokeWidth=0.02 align=center valign=center |
  **Keep All Versions**

  Facts + source trust + rules
r 6.0 3.4 4.0 2.5 #chk fill=#15803d color=#ffffff align=center valign=center |
  **Check All Repairs**

  Do all valid timelines agree?
r 11.0 3.4 4.0 1.1 #yes fill=#f0fdf4 stroke=#bbf7d0 strokeWidth=0.02 align=center valign=center | **Yes →** Return answer
r 11.0 4.8 4.0 1.1 #no fill=#fef3c7 stroke=#fcd34d strokeWidth=0.02 align=center valign=center | **No →** Say "uncertain" + why

a @v1.right @chk.left stroke=#64748b strokeWidth=0.03
a @chk.right @yes.left stroke=#15803d strokeWidth=0.03
a @chk.right @no.left stroke=#d97706 strokeWidth=0.03

r 1 8.1 14 0.5 text=caption color=#64748b align=left | Cuts wrong answers sharply on conflicting memories while reading far fewer tokens than full chat history.
~~~

~~~slide
@extends closing
#lead: Good memory isn't always picking an answer — it's knowing when the facts don't agree.
#contact: Read the paper: https://arxiv.org/abs/2612.24625 · More on https://mlnews.fyi
~~~

[← Back to ML News (mlnews.fyi)](https://mlnews.fyi) · [Read the original paper (arXiv:2612.24625)](https://arxiv.org/abs/2612.24625)
