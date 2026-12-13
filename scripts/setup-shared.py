"""Connect a local resource directory to Claude/Codex via Skillshare (Windows).

Requires Python, PyYAML and Skillshare. Preview is the default; --apply writes.
Native plugin caches, authentication, hook trust and project memory stay local.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime

import yaml

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
CONFIG = Path(os.environ.get('APPDATA', HOME / '.config')) / 'skillshare/config.yaml'


def digest(directory):
    return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*') if p.is_file() and '__pycache__' not in p.parts}


def junction(destination, source):
    quote = lambda p: "'" + str(p).replace("'", "''") + "'"
    command = f"New-Item -ItemType Junction -Path {quote(destination)} -Target {quote(source)} | Out-Null"
    encoded = base64.b64encode(command.encode('utf-16-le')).decode('ascii')
    subprocess.run(['powershell', '-NoProfile', '-EncodedCommand', encoded], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--source', type=Path, required=True,
                        help='Local resource root containing skills/ and optional storage.json and agents/codex/.')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('This bootstrap currently supports Windows only.')
    if not shutil.which('skillshare'):
        parser.error('Install Skillshare first.')
    resource_root = args.source.expanduser().resolve()
    if resource_root == ROOT or ROOT in resource_root.parents:
        parser.error('Keep personal resources outside this public repository.')
    policy_file = resource_root / 'storage.json'
    policy = json.loads(policy_file.read_text()) if policy_file.exists() else {'codex_only': []}
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8-sig')) if CONFIG.exists() else {}
    source = resource_root / 'skills'
    if not source.is_dir():
        parser.error(f'Skills directory does not exist: {source}')
    destinations = [(HOME / '.claude/skills', policy['codex_only']),
                    (HOME / '.agents/skills', [])]
    replacements = []
    for target, excluded in destinations:
        for item in source.iterdir():
            if not item.is_dir() or item.name in excluded:
                continue
            current = target / item.name
            if current.exists() and current.resolve() != item.resolve():
                if digest(current) != digest(item):
                    raise SystemExit(f'Conflict: {current}. Merge changes into {item} first.')
                replacements.append(current)
    agent_source = resource_root / 'agents/codex'
    agent_target = HOME / '.codex/agents'
    if agent_source.is_dir() and agent_target.exists() and agent_target.resolve() != agent_source.resolve():
        if digest(agent_target) != digest(agent_source):
            raise SystemExit(f'Conflict: merge {agent_target} into {agent_source} first.')
        replacements.append(agent_target)
    # Validate everything before changing any destination.
    backup = HOME / '.codex/backups' / ('llmskills-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    print(f'Source: {source}\nConfig: {CONFIG}\nBackup: {backup}')
    print(f'{len(replacements)} matching existing folders will be backed up and linked.')
    config.setdefault('sources', {})['skills'] = str(source)
    config['mode'] = 'merge'
    targets = config.setdefault('targets', {})
    for name, path, excluded in [('claude', HOME / '.claude/skills', policy['codex_only']),
                                  ('universal', HOME / '.agents/skills', [])]:
        settings = targets.setdefault(name, {}).setdefault('skills', {})
        settings['path'] = str(path)
        settings['mode'] = 'merge'
        if excluded:
            settings['exclude'] = sorted(set(settings.get('exclude', []) + excluded))
    # Herdr owns these registrations and rewrites them during its updates.
    external = config.setdefault('hooks', {}).setdefault('external', [])
    rule = {'command': '*herdr-agent-state.ps1*'}
    if rule not in external:
        external.append(rule)
    if not args.apply:
        print('Preview only. Run again with --apply to connect this checkout.')
        return
    backup.mkdir(parents=True)
    if CONFIG.exists():
        shutil.copy2(CONFIG, backup / 'config.yaml')
    journal = []
    for current in replacements:
        relative = current.relative_to(HOME)
        saved = backup / relative
        saved.parent.mkdir(parents=True, exist_ok=True)
        current.rename(saved)
        journal.append({'target': str(current), 'backup': str(saved)})
    (backup / 'journal.json').write_text(json.dumps(journal, indent=2))
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding='utf-8')
    subprocess.run(['skillshare', 'sync', '-g'], check=True)
    # Supporting files are intentionally outside the SKILL.md inventory.
    for target, _ in destinations:
        support = target / 'shared'
        if (source / 'shared').is_dir() and not support.exists():
            junction(support, source / 'shared')
    if agent_source.is_dir() and not agent_target.exists():
        junction(agent_target, agent_source)
    print(f'Connected. Recovery journal: {backup / "journal.json"}')


if __name__ == '__main__':
    main()
