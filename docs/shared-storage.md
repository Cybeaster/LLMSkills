# Shared local storage for Claude and Codex

LLMSkills is a public marketplace and setup repository. It is not a backup of your
personal agent configuration. Keep personal resources in a separate local directory
or a private repository. Do not export your installed configuration into this checkout.

The reusable Windows bootstrap connects a separate local resource directory to both
tools using Skillshare directory junctions:

```text
<local-resource-root>/
  skills/
    <skill-name>/SKILL.md
    shared/                    # optional reference files
  agents/codex/                # optional Codex agent definitions
  storage.json                 # optional routing policy
```

An optional `storage.json` selects skills that only Codex should receive:

```json
{"codex_only": ["example-codex-skill"]}
```

Install Python, PyYAML and Skillshare. From this checkout, preview first:

```powershell
python scripts/setup-shared.py --source "$env:APPDATA\llm-shared"
python scripts/setup-shared.py --source "$env:APPDATA\llm-shared" --apply
```

Create `skills/` beneath the chosen source first. The script refuses a source inside
this public checkout. It checks existing folders for conflicts, backs up matching
folders and the local Skillshare config, then connects the resources. The local
Skillshare config receives the source path and routing policy. Unrelated settings
are preserved. Each apply records moved folders in a recovery journal beneath
`~/.codex/backups/llmskills-<timestamp>/`.

Common skills appear in `~/.claude/skills` and `~/.agents/skills`. Codex-only skills
appear in the latter. Optional Codex agent definitions use `~/.codex/agents`; an
existing agent directory must match before it is replaced by a junction. Restart
agent sessions to refresh discovery. Edit files in the local resource root and run
`skillshare sync -g` after adding or removing skill directories.

Native hooks, plugin caches, credentials, authentication and trust stay under each
tool's control. Publish deliberately authored plugins and native hook adapters in
`plugins/`, with each tool's manifests. Never synchronize whole native configuration
or cache directories between Claude and Codex. Herdr-owned hooks stay external.

For recovery, stop agent sessions, consult the backup's `journal.json`, remove only
the new junctions without deleting their destinations, restore the saved original
folders, and restore the saved Skillshare `config.yaml`. Keep backups and local
resource directories outside public repositories. Moving the resource root requires
reconnecting its junctions.
