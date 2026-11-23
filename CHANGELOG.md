# Changelog

What changed in each release, newest first. Every release is tagged (`v0.5.7`); update by checking out or pulling
the release, then rebuilding (see [Updating](docs/install.md#updating)). **Action needed** lists what you must do
yourself when you update; it says "None." when there is nothing.

## Unreleased

- The model presets follow what is connected. *Default vendor* in Settings has a new choice, *Automatic* (the default): with only OpenAI connected the presets use OpenAI, with Claude connected (alone or with OpenAI) they use Claude, and with nothing connected they stay as they are. Presets that mix vendors are left alone, and choosing a vendor yourself keeps the presets on it. Conversations that already started keep their model.

### Action needed

None.

## 0.8.1 (2026-11-13)

- Every push and pull request on GitHub runs the checks: the backend tests (in parallel) with the migration check, the frontend typecheck, unit tests and build, and whether the generated API types are up to date. The README shows their state.
- Each release tag gets its GitHub Release, with the changelog section as its notes, published by a workflow; the release scripts wait for it and print its address.
- The update notice reads the repository's GitHub Releases instead of its tags, so it offers a version only once its images are published. Drafts and pre-releases are not offered.
- Each release now publishes YAAP's four images (`yaap`, `yaap-searxng`, `yaap-sandbox-helper` and the runner's `yaap-sandbox`) to `ghcr.io/jelvodev`, for Intel/AMD and ARM computers (Apple silicon, Linux on ARM), with build attestations. The workflow builds them first and publishes the GitHub Release only when they are there, so a version is never announced without its images.
- Installing and updating download the images (`docker compose pull`) instead of building them, which takes minutes instead of tens of minutes. `scripts/setup.sh --build` (`scripts\setup.ps1 -Build`) builds from the folder as before, through the new `docker-compose.build.yml` that it names in `.env`; the update script follows that choice. The images of the version you leave stay until the next update, so going back needs no download. A fork sets `YAAP_IMAGE_PREFIX` to use its own images.
- The `sandbox-image` service is gone. The helper downloads the runner's image (about 2.8 GB, once) when the first command needs it; until it is there the command says *Preparing the runner* and can be tried again. It pulls only the configured image, and only uses one that carries YAAP's sandbox label.
- Extra packages for the runner build on the published image (`docker/sandbox/Dockerfile.extra`); the example in `docker-compose.override.example.yml` and in the configuration guide shows how.
- The images pick up the fixed `zlib1g` (Debian security update) and a newer Node base, and the app and helper images no longer carry pip. The remaining findings in a vulnerability scan are Debian packages without a fix yet and the copies bundled inside npm, for which no npm release has a fix.
- The app image carries npm 12.2.2, pinned, instead of the npm that ships with Node: its bundled `undici` and `brace-expansion` are fixed versions. `tools/package.json` allows the install script of Claude Code, which npm 12 no longer runs by default.
- Security: a project folder that is swapped for another folder or a link while a run works on it is now caught on the folder YAAP actually opens, not only by a check just before it.
- Security: restoring a checkpoint removes files added since only inside the project folder: a folder link planted in the project no longer lets the restore delete files elsewhere.
- Security: learning proposals, eval cases saved from a conversation and the skill install review read and write a project's Blueprint files only through the same link-safe file access as the agent's file tools.
- Security: the agent's `web_fetch` now runs where its commands run (the environment's runner, the project's sandbox or its computer over SSH) with the same public-address and redirect checks there, so it can no longer reach services that only YAAP's own container can reach. When the runner has no network access, fetching a page is refused. Outside a project, and with `YAAP_RUNNER=off`, it still fetches from YAAP's process.
- A computer over SSH needs Python 3 for `web_fetch`; without it the fetch is refused with a clear message.
- The API description now lists every event of the reply stream, so clients can generate types for it.
- Goal and message statuses are checked when they are stored; the database adds a check on them during the upgrade when its existing rows allow it, and logs any value it could not place.
- Message blocks are checked by their kind when a reply is stored; older conversations still load, with a tool call that lacks an id given a placeholder.
- Fixed: a tool call with a whole-number decimal argument (such as `timeout_seconds: 5.0`) now shows its live output, checkpoint and reason in the chat; the server now gives each tool call its key.
- A conversation title no longer repeats its first words when the model's answer was cut off and started again; the report of a delegated task no longer repeats such text either.
- A queued /compact sent with *Send now* while a reply runs now makes the summary instead of staying marked as pending until YAAP restarts.
- *Send now* hands the queued message over reliably when the running reply stops before the server answers the request.
- Security: YAAP now reads only a bounded amount of output from a git command or web fetch in the runner or on a target computer, so a misbehaving runner cannot fill YAAP's memory.
- SECURITY.md describes how project files, web fetches, remotes and the GitHub token are protected, and what remains open (code in an online runner, a narrow race on project files).
- The repository has a gitleaks configuration, so a secret scan of the code and its history starts clean.

### Action needed

- If you build YAAP's images yourself (you changed YAAP, or `docker-compose.override.yml` sets `EXTRA_APT_PACKAGES` for the service `sandbox-image`), add these two lines to `.env` before you update, and name `docker-compose.override.yml` in the list when you have one: `COMPOSE_PATH_SEPARATOR=,` and `COMPOSE_FILE=docker-compose.yml,docker-compose.build.yml`. Without them the update downloads the ready-made images, and an override that only has build arguments for `sandbox-image` stops Compose. For extra packages without building everything, see "Extra packages for the runner" in docs/configuration.md.
- Otherwise nothing: the update downloads the new images. The first start of a runner then downloads its image (about 2.8 GB).

## 0.8.0 (2026-11-13)

- `/plan <what>` in a project conversation makes a plan without changing anything: the reply is read only, and the agent hands over its plan as a card with numbered steps, the files each touches, the checks that prove it and the risks. The card can be edited in place or discarded; a new `/plan` replaces the earlier draft. Exports show the plan as a checklist.
- Work that a read-only reply delegates is read only too: a sub-run never gets more access than the reply that started it.
- Each project's memory now has a short **Current state** block: where the work stands, what is open and the next step. Every conversation of the project reads it on every turn, so new work picks up where the last stopped.
- The agent keeps it up to date with the new `update_current_state` tool, at the end of a goal or a build and when you stop long work. When it does not, a background task (*Current state of projects*, switchable under Background tasks) rewrites it after a goal ends or a long conversation goes quiet; your own edits always win.
- Edit the block in the project's Memory tab (with a character counter, Save and Revert). A new conversation in a project shows it, with *Continue from here* and *Edit*.
- New API: `GET` and `PUT /api/v1/projects/{id}/current-state`.

- A board per project, kept as Markdown files on the project's own `yaap-board` branch. YAAP writes that branch without touching your work tree, your index or the branch you have checked out. Changes made close together go into one commit ("Board: 3 cards added, 1 moved").
- Cards move from Inbox through Idea, Design, Plan, Build and Review to Done under fixed rules. A move that is not allowed is refused with a sentence that says why, for example "Use Approve and build on the plan." Every card shows what is needed next and who does it.
- Versions with a budget show their progress and what their cards have cost so far, from the usage of the cards' conversations. From 80 % of the budget a version is shown as nearly spent.
- Cards you edit by hand on the branch are picked up. A card file that cannot be read is listed as broken, with its error, and YAAP never rewrites it.
- New settings: *Project board* (global, environment and project level; on by default) and *Push the board* (project level; off by default).
  - With the board switched off, the board's files are kept but not used.
  - Pushing sends only the `yaap-board` branch. YAAP asks for confirmation when the remote is public, or when it cannot tell whether it is.

- *Approve and build* on a plan card: YAAP builds the plan step by step in a copy of the project (`.yaap/builds/<plan>`) with its own repository, so your files and checked-out branch stay as they are. Each step goes to the worker model with its checks; YAAP runs the checks itself, sends a failing step back to the worker once and then to the main model, and commits each passing step in the copy.
- The plan card shows a live checklist while it builds: each step's state, its commit, who took its attempts ("worker ×2 → main"), the worker's note, the cost so far and approvals the build waits for, with *Stop* and *Continue*.
- When the build ends, or is stopped or fails, its branch (`yaap/plan-<n>-<title>`) is brought into the project; only that branch comes back. Every check runs once more on the finished work and is kept with the plan.
- Approving a plan approves exactly its check commands for that build, shown on the card before you click; everything else asks as in a chat.
- A build cut off by a restart is marked interrupted; *Continue* goes on from the last finished step.
- Setting *Build steps* (global, environment, project): whether the worker or the main model takes a step first.
- Copies of finished builds are cleaned up: failed and discarded ones after a week, done ones once merged or after two weeks.
- The agent's file tools, search and the repository map skip `.yaap/` folders.
- A built-in `specification` skill writes a specification with you from one of four templates (feature, bug, refactor, chore), each with a goal, context, acceptance criteria, what is out of scope and open questions. The skill and each template can be replaced in your Blueprint.
- Acceptance criteria can carry a check YAAP runs itself: `run: <command>`, `file: <path> exists` or `file: <path> contains <text>`; a criterion without a check is judged by the reviewer.

- `/card <request>` in a project conversation, and *Make a card* in a message's menu, turn a request into a card on the project board. The card starts in Design, keeps the request as its description and is linked to the conversation.
- A card shows in the chat with its stage, cost and the one step that is needed next: *Plan*, *Approve and build*, *Continue*, *Stop*, *Review* or *Mark done*. A conversation that belongs to a card shows a card chip in its heading.
- *Plan* starts a planning conversation for the card. When the plan is submitted, the card moves to Plan and the plan is written into the card. *Approve and build* builds it on its own branch, and the card moves to Build.
- When the build is done, the card moves to Review with its cost and commits, and a review of the build branch starts by itself. The review shows the diff, the checks that ran and the reviewer's findings.
- After a restart, a card whose build was cut off shows *Continue the build* with the step it will go on from. A review that was cut off can be run again.
- In a conversation that belongs to a card, the agent can read the card and set its specification or ask the user a question on it. It cannot change anything else on the card.
- Added: the project board page. Clicking a project in the chat sidebar opens its board in the main area: seven columns (Inbox to Done) with each card's state, next step and cost, a version filter with progress and budget, a list view (also on a narrow window), dragging cards between columns (a refused move says why), a card's detail beside the board, and *Push board* with a confirmation naming the remote.
- Added: a project without cards shows the board's empty columns with a slim bar above them to start a conversation or note a first idea. Where the board is kept is asked when the first card is added, or from *Where the board is kept* in the header.
- Added: the board can be switched on or off per project in its settings; switched off, a project click behaves as before.

- The agent can put a card in a project board's Inbox for something it noticed outside its task (`add_card`). It searches the board for similar cards first and can add a note to one of them instead (`add_to_card`, under "Noticed again"). Each card names the conversation it came from. At most 5 cards per reply, 20 per conversation and 200 open cards in Inbox. Not in read-only conversations such as `/plan`.
- Import GitHub issues into a board's Inbox, by number or by label (*Import issues*). One way: nothing is written to GitHub, and an issue imported before is skipped. Issue text is shown as plain text.
- *Make a card* on a review finding the change did not fix: a card in Inbox that points back at the review.

- **A review with evidence.** When a card's build is done, YAAP checks the card's acceptance criteria itself on the build's copy: `run:` criteria as commands, `file:` criteria as file checks. The reviewer judges the other criteria and names the file and line it relied on. The card's review shows each criterion as met, failed or not checked, with a link to its source, plus the checks that ran, the size of the diff and a link to the build's conversation. A short summary goes into the card as its *Evidence* section.
- Approving a card's plan also approves the card's acceptance-criteria commands, which the plan card lists. A criterion command added after the approval is not run.
- *Send back with the finding* returns a card to Design with a review finding or an unmet criterion in its description, so the next plan fixes it.
- Screenshots before and after are not taken yet. The evidence says "No preview for this project".

- A project's board can be kept in a separate private repository instead of the project's own `yaap-board` branch, so a public project does not publish its ideas and plans. Choose it when the board starts, check access to the repository first, and use *Pull* and *Push board* in the board's header. YAAP pulls the board's repository at most once a minute in the background, so the board keeps working offline; a pull only fast-forwards and leaves the board as it is when both sides changed.
- New project settings `board_storage` and `board_repository_url`. The board's repository must be an https URL without credentials and cannot be the project's own remote.
- Backups include the boards kept in separate repositories.
- YAAP now checks the configuration of a bare repository it uses (such as the git transport) the same way as any other repository before running git in it.

- **Board triggers.** A project's board settings have *Triggers*: things YAAP checks on a schedule that put a card in Inbox, without a model call. A trigger watches failing CI on the default branch, open issues with a label (`yaap` by default), dependency updates from Dependabot or Renovate, or a command that runs on a schedule in the runner (such as the tests) and fails. Each card links to the run, issue or pull request, the same link never makes a second card, and a trigger makes at most its number of cards a day (3 by default). A check that fails makes no card, and no trigger makes cards while the board is off. A command trigger runs only in the runner and only a command allowed for the task.

- Each column of the project board now has its own buttons in the card detail: *Specify* in Idea opens a conversation that writes the specification with you, and the card moves to Design once it is saved; *Plan* and *Move back to Idea* in Design; *Approve and build*, *Edit plan* and *Ask a change* in Plan; *Stop* while a build runs, and *Continue* or *Send back* when it failed or was interrupted; *Review*, *Review again* and *Mark done* in Review, with the evidence; the result and branch in Done.
- A card whose build failed or was interrupted can be sent back to Design with the reason in its description, to be planned again.
- A second click on *Review* while the card's review is starting is refused instead of starting a second review.

- **Waiting for me.** A new entry at the top of the chat's sidebar shows how many things wait for you, and opens one overview across the projects of the environment: tool approvals, plans to approve, reviews to judge, questions to answer, cards new in Inbox since you last looked, and interrupted builds. Each row names the card, its project and the model, with one action that opens the place where it is done. Below, a card per project with the board on shows the progress of its current version, what is building, what is blocked, what was escalated and the cost this month. When you last looked is remembered by your browser.

- Several cards of a project can build at the same time: *Builds at a time* in the project's board settings (1 to 4, default 2). Plans that name the same files never build together, a card that waits for other cards waits, and a provider's rate limit holds new builds for ten minutes. A plan that must wait is queued, shows why ("Queued: waits for #12's files") and starts by itself when a build ends; a queued build can be stopped.
- *Merge into the version* on a reviewed card with a version: the card's branch is merged into the version's branch `yaap/v<version>` (made from the default branch when the first card of the version is merged) in a copy of the project, and the version's checks and those of every card merged into it run there. Only when everything passes does the version branch move; a conflict or a failing check leaves it as it was and sends the card back to Build with the output. One merge at a time per version. The default branch is never touched and nothing is pushed: merging the version into the default branch stays yours.

- A card's review no longer gets stuck when only one vendor is set up: without an allowed model of another vendor it is done by the same vendor's strongest other model (the same rule as *Second opinion*), and the card says "Review by the same vendor (no other vendor available)". Reviews after a goal and of the uncommitted changes still need another vendor and are skipped with the reason.
- After each step of a build, YAAP checks which files the step's commit changed. When a step changed files that the plan does not name for it or an earlier step, the plan shows a note naming them, and other builds of the project wait for this one as if it touched the whole project.

### Action needed

- The project board is on by default: clicking a project opens its board. Switch it off per project in the project's settings (*Board*), or for an environment or everything under Settings (*Project board*); switched off, a project click behaves as before and the board's files are kept.
- The board lives on a local branch `yaap-board` in the project's repository. YAAP pushes it only with *Push board* (and only when the project allows it), or keep the board in a separate private repository instead.
- `git push --all` and `git push --mirror` also push the `yaap-board` branch, and with it every card, specification and plan. On a public repository, push your branches one by one.

## 0.7.0 (2026-11-12)

- Fetch, push, pull and clone use the GitHub token only in a transport repository that YAAP alone writes, in the data folder; a process in the runner can no longer change how a token-carrying git command connects. Commits move between that repository and the project as git bundles, whose branch names and commits YAAP checks.
- The git panel keeps its connection to the runner for a few minutes instead of making a new one (and a new vault use entry) on every request.
- A queued `/eval` starts at most one eval run, also when it is sent twice or YAAP restarts in between; the run records the queue item it came from.
- A queued `/compact` keeps the conversation reserved while it summarises, so a reply cannot start in the middle of it.
- *Where it goes* in the model setup's Context now breaks the context down as a bar and a table by category (system prompt, Blueprint, tools, messages, the room until YAAP summarises, free space). The total is exact from the last reply; the split is estimated and scaled to it. A category opens to its largest items, with *Show in trace* for tool results. With Claude Code and Codex the CLI's own prompt and history show as one remainder.
- The trace has two more tabs: *Context* (the same breakdown) and *Tokens*: per reply the cache read, cache write, uncached input and output with the cost, workers and background calls as rows of their own, the ten largest tool results, the cache hit rate, and hints where tokens were lost (a file read more than once, a cold cache after a pause, tool results over half of the context, one outside MCP server with a large share of the tool definitions).
- `GET /conversations/{id}/token-usage`: where a conversation's tokens went over the session.
- `GET /conversations/{id}/context` returns categories with their largest items instead of a flat list of parts.
- The token footprint script and the screen count with the same division.
- A setting `context_savings` (off by default) to send less of what the model already has: a repeated read of unchanged lines in the same reply becomes one line; long output of a known test runner (pytest, vitest, jest, go test, cargo test, dotnet test) keeps the failures and the summary, with the whole output readable through `read_output`; when old tool output is shortened, reads of files that changed since are left out with a note to read them again; and a conversation keeps its repository map until it is shortened or summarised. What is left out always says how to get it back.
- The token footprint measures a longer project reply with these savings off and on.
- Small labels under each reply show what happened behind it: the model the route chose, the project memory that went along, helpers, approvals, the injection check, secret values replaced in tool output, output the outgoing check blocked, older output shortened or summarised, and the prompt cache with its hit rate. Each label opens to its reason and cost. Replies made before this version show no labels.
- A "why" popover shows the rule and the setting behind a decision: on the approval card, on a tool call that was refused or asked, on the labels under a reply and on the token hints.
- The trace keeps step notes (memory recalled, cache lifetime, trim and summary, masked secrets by name only, blocked output, the injection check's verdict); they do not count as steps in eval budgets or the OpenTelemetry export.
- New endpoint `GET /api/v1/conversations/{id}/messages/{message_id}/behind`; the `approval_request` stream event and token hints carry a `why`.
- YAAP's own helpers (explorer, worker, reviewer, router, guard, summariser, memory keeper, learner) show in the Blueprint as a read-only Built-in layer, with their instructions, model and cost this month.
- An item of the same name in Global or an environment replaces a helper's instructions (the worker and the explorer also in a project); *Change in my layer* copies one to Global. The guard that checks outside content cannot be replaced.
- Settings › Models › Background tasks lists every task YAAP runs by itself with its model, runs and cost this month and its last runs, and the work it starts on a schedule.
- Background tasks can be switched off one by one (setting `utility_tasks_off`): titles, memory suggestions, memory tidying, reply routing, learning and code reviews. The check of outside content and the tasks you start yourself cannot be switched off.
- The context savings switch is on the Context tab in Settings.
- Coming back to a long conversation after its prompt cache has expired shows, before the next send, what continuing costs (estimated; tokens on a subscription), with *Summarise first* (YAAP's own loop), *New conversation from a summary* (every connection) and *Just send*. Nothing happens by itself.
- A conversation started from a summary links to the earlier one in its heading, and the earlier one links to it.
- An eval case can approve calls up front with `approve` (`tools` and plain `commands`): in that case's own play they pass the injection guard after the run has read outside content, such as an MCP server's output. Only file edits, renames, local commits and listed commands can be approved; ordinary conversations keep the guard as before, and the play's trace shows each call the case approved.
- The baseline case tracker-csv-export approves its edits and the unit test command, so it can pass after reading its issue from the tracker.
- Presets can delegate by brief (Settings › Models › Presets, *Delegation*; off by default): the agent hands checkable work to the cheaper worker with the files, known facts, when it is done and a check command.
- With delegation by brief YAAP runs the worker's check itself, with the conversation's permissions, and gives the agent the worker's report, the check's result and the diff of the changed files.
- A failed check goes back to the worker once; a second failure hands the task to the main model. The trace notes each step back or up, and each attempt shows with its cost.
- With delegation by brief, up to three exploring workers run at the same time.
- Every answer can be seen as a route: message, routing, context, each model call, the tool calls with their checks, helpers and the work done afterwards. While a reply runs, a strip above it grows stop by stop and pulses where it waits for you, such as an approval.
- When a reply is done, a *Route* chip among the labels under it shows its time and cost and opens the trace on the new *Route* tab, where each stop opens a drawer with what happened, why, its time and its cost. Repeated calls of one tool are stacked into one stop.
- The trace dialog's tabs are now Timeline, Route, Context and Tokens.
- The context breakdown shows again how many tokens shortening old tool output saved.
- The trace shows when an eval case's approval let a call through ("approved by the eval case") instead of an empty approval field.
- The summary that starts a continued conversation no longer shows try again, second opinion or versions.
- A click on the context ring opens the model setup with the context breakdown already shown.
- Without a reply language set, replies and conversation titles follow the language of your message; before, a reply or title could come back in another language.
- A browser screenshot the agent saves under a file name now also comes back as an image, so the agent sees it and the chat shows it.

### Action needed

None.

## 0.6.2 (2026-11-12)

- Import can read the setup of Claude Code, Codex, Cursor and GitHub Copilot (a zipped home folder or a project): instructions, rules, commands, agents and skills are mapped, settings, hooks and credentials are never opened, scripts are only written when ticked, and values that look like keys are refused.
- A reply has a second opinion: another model checks the reply's changes, or its answer, and shows the result under the reply after you have seen who reviews and what it can cost.
- API tokens can no longer change or revoke other API tokens through the vault; use a signed-in browser.
- Web fetch checks public destinations on every redirect and connects to the checked address.
- Adding a web page as knowledge and installing a skill from GitHub use the same check: they refuse addresses on this computer or the local network, also after a redirect, and a GitHub token is only sent to the address it was meant for.
- Retrying or regenerating a built-in `/check` keeps the run read only, including for existing messages.
- Resetting a settings list now reports a failed request instead of showing a success message.
- A failed reply start now closes the model connection and revokes the run's tool-server token.
- Git on project folders (status, diff, commits, branches, merges, reviews and the like) now runs in the environment's runner instead of in YAAP; fetch and push stay in YAAP because they use your GitHub token.
- A queued `/compact` or `/eval` is now accepted from the queue and run in turn, instead of waiting as a message.
- A replay without changes now rebuilds its instructions from each Blueprint layer at the version the original run used, and its header says which version each layer came from.
- Eval comparisons count the pass rate and the median cost over plays that passed or failed only, and show errors and stopped plays apart.
- With Anthropic, a conversation that keeps its prompt cache for an hour (goals, scheduled tasks, a reply after a pause) now keeps the conversation history cached for an hour too, not only the instructions.
- New documentation: `docs/behind-the-scenes.md` lists every task YAAP runs by itself, when it runs, what it costs and how to switch it off; `docs/comparison.md` compares YAAP with other tools, and the README names the features that set YAAP apart.
- The changes panel reads the git state again when it opens, so changes made outside YAAP show too; an import on the first-start page now says what it wrote.

### Action needed

None.

## 0.6.1 (2026-11-10)

- The search model (2.3 GB) is no longer in the image: YAAP downloads it into the data folder in the background
  after the first start, and an updated installation fetches it at its next start. The image and the build are that
  much smaller. Until the model is there, search finds words only and says *Search by meaning is not ready yet*;
  conversations and documents are indexed by meaning when it arrives. Settings › System › Models shows the progress
  and has *Download* and *Remove*, and a switch to turn the automatic download off (also on the last screen of the
  first start). The speech model and the search model share one downloader that checks every file by its SHA-256.
- Claude Code and Codex are no longer in the image either: YAAP installs both into `data/tools` with `npm ci` the first
  time you press a sign-in button, or at start when you used them before (about 700 MB, a few minutes; the card shows *Installing Claude Code…*), then starts
  the sign-in. The versions and checksums are pinned per release in `tools/package-lock.json`, so a release that pins
  newer versions installs them again at its next start, and Claude Code is downloaded by your own YAAP, never shipped
  in an image of ours. Before the install, a reply or a worker that needs one of them says it is not installed yet
  and points to Settings › Connections › Providers. The monthly refresh is gone: the update script no longer sets
  `CLI_REFRESH`. `data/tools` is not in backups.

### Action needed

If you use Claude Code or Codex: nothing. At its first start after the update, YAAP sees your sign-in and installs
both programs again from npm (about 700 MB, a few minutes); the sign-in is kept. Until that has finished they show
*not installed yet*. On a computer without access to `registry.npmjs.org` they cannot be installed.

Otherwise nothing. After updating, search finds words only until the model has downloaded (2.3 GB, from Hugging
Face); on a computer without internet access, place the files by hand
([install.md](docs/install.md#the-search-model)).

## 0.6.0 (2026-11-10)

- Claude Code and Codex sign in from the browser: Settings › Connections › Providers and the first start have a
  button *Sign in with your Claude subscription* (open the link, sign in, paste the code back) and *Sign in with your
  ChatGPT plan* (open the link, enter the code shown). The terminal command still works. YAAP only shows links on the
  vendors' own sites, and the pasted code goes straight to the CLI.
- Any OpenAI-compatible endpoint (a keyless server such as LM Studio or vLLM) connects as a provider of its own: add
  its base URL in Settings › Connections, and its models show in the model picker as `<name>/<model>`. Agents run on
  them with YAAP's tools. Keys are not part of this yet.
- YAAP tells you when a newer version exists: Settings › System › Updates shows the newest release with its notes and
  the update commands, a dot shows on Settings, and a page that stays open across an update offers a reload. YAAP
  asks GitHub a few seconds after it starts and once a day; the schedule can be changed or switched off.
- One command updates YAAP: `scripts/update.ps1` on Windows, `scripts/update.sh` on macOS and Linux. It shows
  what changed with *Action needed* first, makes a backup, builds and starts the new version, checks that it
  answers and offers to go back when it does not; `-Rollback` undoes an update that turned out bad. Claude
  Code is now installed afresh once a month, in the first update of the month.
- A conversation can move to another project of its environment, or out of its project. Its agent runs, search
  entries, reviews and suggestions go with it, its processes and shell sessions are stopped first, and a note in
  the conversation tells the next reply that the folder changed.
- Text from outside is checked for hidden characters: skills from GitHub, Blueprint packages, imported documents and
  sessions. Tag characters and text direction controls are refused; invisible characters, stray variation
  selectors and words that mix Latin letters with Cyrillic or Greek ones are shown as warnings in the review, with
  the characters made visible.

### Action needed

The first update to 0.6.0 is by hand: `git pull` and `docker compose up -d --build`; after
that, `scripts/update`.

Skills and packages that contain tag characters or text direction controls are now refused. If one you use is
refused, open the file and remove those characters; the review shows where they are.

## 0.5.7 (2026-11-09)

- A new installation opens a short guide after the password: a model connection, the environment and a first
  project, where backups go, and YAAP's starter Blueprint. Every step can be skipped or left for later; Settings ›
  System › First start runs it again.
- YAAP's starter is a ready set of standards, skills, commands and agents in six packs (Core, Web, Python, Data,
  DevOps, Writing), installed through the usual package review and pinned to this version. It is also under
  Blueprint › Add from a package › YAAP starter. Where its ideas come from is on the credits page,
  [docs/credits.md](docs/credits.md).
- An agent that lists `open_browser` among its tools now gets the browser.
- A link to a private repository without a GitHub token says that the token is needed.

### Action needed

None. An existing installation does not see the first start; install the starter from the Blueprint when you want
it. While the repository is private, reading the starter needs a GitHub token in Settings › Git and GitHub.

## 0.5.6 (2026-11-09)

- Background work stops cleanly: summaries, learning after a reply, memory tidying, the telemetry export, replays,
  eval runs and the stop button wait for their worker threads instead of leaving them running.
- Shutdown stops eval runs and replays before their replies. This finishes 0.5.

### Action needed

None.

## 0.5.5 (2026-11-08)

- Every model list marks the models the model policy does not allow, with the reason.
- When the policy skips a utility task (a title, a commit message, a summary and others), YAAP says so where it
  happened, and the audit log can show only those skips.

### Action needed

None.

## 0.5.4 (2026-11-08)

- A reply that fails on a provider error now records the usage of the model calls that returned before it.
- Python packages are installed from a lock file with hashes, and the base images are pinned by digest.
- `scripts/audit` checks the frontend, the Python packages and the image's npm tools against known
  vulnerabilities.

### Action needed

None.

## 0.5.3 (2026-11-08)

- Documentation in line with the code: wrong names, paths and a broken link fixed, missing settings and parts
  described.
- The update notes say correctly when Claude Code and Codex are updated.
- Linting and the baseline measurement moved to the wish list on the roadmap.

### Action needed

None.

## 0.5.2 (2026-11-08)

- A public roadmap ([docs/roadmap.md](docs/roadmap.md)): what comes in 0.5.x, 0.6.0 and 0.7.0, later, and a wish
  list.

### Action needed

None.

## 0.5.1 (2026-11-08)

- YAAP's own confirm dialog instead of the browser's.
- The page no longer grows taller than the window on short screens.

### Action needed

None.

## 0.5.0 (2026-11-08)

- The calmer chat interface, and the work of versions 1 to 5.
- Fixes: discarding uncommitted changes, the usage of a stopped reply, and background work stopped cleanly at
  shutdown.

### Action needed

None.
